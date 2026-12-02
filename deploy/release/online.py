"""Deterministic online installers and read-only, network-free local validation."""
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile

from image_identity import DIGEST, config_identity as _config_identity, MAX_METADATA
from image_identity import validate_proof
from release_metadata import VERSION, read_manifest, unique_object

ROLES = {'images': {'api', 'web', 'tools'}, 'reference_images': {'postgres', 'caddy'}}
IMAGE_KEYS = {'repository', 'manifest_digest', 'config_digest', 'diff_ids',
    'qualified_archive_id', 'local_id', 'tag'}
ONLINE_TARGET = 25 * 1024 * 1024


def archive_name(manifest):
    return 'ratefreak-' + manifest['version'] + '-linux-amd64-online.tar.gz'


def _path(root, name):
    if not isinstance(name, str) or len(name) > 240:
        raise ValueError('Invalid online file path.')
    path = PurePosixPath(name)
    if (not name or path.is_absolute() or str(path) != name
            or any(not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', p) for p in path.parts)):
        raise ValueError('Unsafe online file path.')
    result = root / name
    if any(p.is_symlink() for p in [result, *result.parents]):
        raise ValueError('Linked online file path.')
    if not result.is_file():
        raise ValueError('Missing online file: ' + name)
    return result


def file_entry(path):
    with path.open('rb') as stream:
        return {'sha256': hashlib.file_digest(stream, 'sha256').hexdigest(), 'bytes': path.stat().st_size}


def write_json(path, value):
    with path.open('x') as stream:
        json.dump(value, stream, sort_keys=True, indent=2)
        stream.write('\n')


def validate_online(directory: Path) -> dict:
    """Validate online-native metadata without image archives, network or Docker."""
    try:
        return _validate_native(Path(directory))
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError('Malformed online release metadata.') from error


def _validate_native(root):
    from delivery_tools import ONLINE_FILES, validate_online_export
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Missing or linked online directory.')
    document = read_manifest(_path(root, 'online-release.json'))
    keys = {'format', 'kind', 'version', 'revision', 'platform', 'migration',
            'images', 'reference_images', 'operator', 'sources', 'notices', 'acceptance', 'files'}
    if (set(document) != keys or type(document.get('format')) is not int
            or document['format'] != 2 or document.get('kind') != 'online-release'):
        raise ValueError('Unsupported online release schema; offline installation formats are retired.')
    if (not isinstance(document['version'], str) or len(document['version']) > 128
            or not VERSION.fullmatch(document['version'])
            or not isinstance(document['revision'], str) or not re.fullmatch('[a-f0-9]{40}', document['revision'])
            or document['platform'] != 'linux/amd64' or not isinstance(document['migration'], str)
            or not document['migration']):
        raise ValueError('Invalid online release identity.')
    inventory = read_manifest(_path(root, 'online-files.json'))
    files = document['files']
    if not isinstance(files, dict) or {'online-release.json', 'online-files.json'} & files.keys():
        raise ValueError('Invalid online release file inventory.')
    if (set(inventory) != {'format', 'files'} or type(inventory.get('format')) is not int
            or inventory['format'] != 1 or inventory['files'] != {
                **files, 'online-release.json': file_entry(root / 'online-release.json')}):
        raise ValueError('Online file inventory differs from release document.')
    required = ONLINE_FILES | {'delivery-tools.json', 'source-reference.json', 'sources-manifest.json'} | {
        folder+'/'+role+'.json' for roles in ROLES.values() for role in roles
        for folder in ('image-configs', 'image-archives')}
    if not required <= files.keys():
        raise ValueError('Incomplete online metadata/operator inventory.')
    forbidden = {'release-manifest.json', 'installation.tar.gz', 'sources.tar.gz', 'delivery-tools.tar.gz',
                 'deploy/self-host/release_bundle.py', 'deploy/self-host/release_manifest.py'}
    if forbidden & files.keys() or any(name.startswith('dependency-sources-') or
            re.fullmatch(r'(api|web|tools|postgres|caddy)\.tar(?:\.gz)?', name) for name in files):
        raise ValueError('Online installer contains retired installation payloads.')
    expected = {*files, 'online-release.json', 'online-files.json'}
    dirs = {str(p) for name in expected for p in PurePosixPath(name).parents if str(p) != '.'}
    actual = set()
    for path in root.rglob('*'):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or not (path.is_file() or path.is_dir() and name in dirs):
            raise ValueError('Linked, special or unexpected online member.')
        if path.is_file(): actual.add(name)
    if actual != expected:
        raise ValueError('Missing or extra online package files.')
    for name, row in files.items():
        path = _path(root, name)
        if (not isinstance(row, dict) or set(row) != {'sha256', 'bytes'}
                or type(row.get('bytes')) is not int or row['bytes'] < 0 or file_entry(path) != row):
            raise ValueError('Online file checksum/size mismatch: ' + name)
    candidate = {k: document[k] for k in ('version', 'revision', 'platform')}
    for group, roles in ROLES.items():
        images = document[group]
        if not isinstance(images, dict) or set(images) != roles:
            raise ValueError('Online release requires exactly five roles.')
        candidate[group] = {}
        for role, image in images.items():
            if (not isinstance(image, dict) or set(image) != IMAGE_KEYS
                    or image['repository'] != 'ghcr.io/rogelioromo/ratefreak-'+role
                    or image['tag'] != 'ratefreak-'+role+':'+document['version'].replace('+', '_')
                    or not isinstance(image['diff_ids'], list)
                    or image['local_id'] != image['qualified_archive_id']
                    or any(not isinstance(v, str) or not DIGEST.fullmatch(v) for v in [
                        image['manifest_digest'], image['config_digest'], image['local_id'], *image['diff_ids']])):
                raise ValueError('Invalid online image identity mapping.')
            config_path = _path(root, 'image-configs/'+role+'.json')
            if config_path.stat().st_size > MAX_METADATA:
                raise ValueError('Oversized online image config.')
            identity = _config_identity(config_path.read_bytes(), document)
            proof = validate_proof(read_manifest(_path(root, 'image-archives/'+role+'.json')),
                                   document, image['qualified_archive_id'])
            if any(identity[k] != image[k] or proof[k] != identity[k] for k in ('config_digest', 'diff_ids')):
                raise ValueError('Online config/descriptor proof differs from image mapping.')
            candidate[group][role] = {'id': image['qualified_archive_id']}
    for field, name in [('operator', 'delivery-tools.json'), ('sources', 'source-reference.json')]:
        if document[field] != {'name': name, **files[name]}:
            raise ValueError('Online '+field+' binding differs.')
    validate_online_export(read_manifest(root/'delivery-tools.json'), root, candidate)
    source = read_manifest(root/'source-reference.json')
    from delivery_tools import identity as producer_identity
    if (set(source) != {'format', 'kind', 'candidate', 'dependency_index', 'packs', 'tooling'}
            or type(source.get('format')) is not int or source['format'] != 1
            or source['kind'] != 'online-sources' or source['candidate'] != producer_identity(candidate)):
        raise ValueError('Invalid online source reference.')
    index = read_manifest(root/'sources-manifest.json')
    from source_delivery import validate_source_index
    validate_source_index(index, candidate)
    def asset(row, name, expected):
        from urllib.parse import urlsplit
        if not isinstance(row, dict) or set(row) != {'name', 'sha256', 'bytes', 'url'}:
            raise ValueError('Invalid online source asset.')
        url = urlsplit(row['url'])
        if (row != {'name': name, **expected, 'url': row['url']} or url.scheme != 'https'
                or url.netloc != 'github.com' or url.query or url.fragment
                or url.path != '/RogelioRomo/ratefreak/releases/download/v'+document['version']+'/'+name):
            raise ValueError('Source asset identity or permanent release URL differs.')
    asset(source['dependency_index'], 'sources-manifest.json', files['sources-manifest.json'])
    if not isinstance(source['packs'], dict) or set(source['packs']) != set(index['files']):
        raise ValueError('Source pack inventory differs from retained index.')
    for name, row in index['files'].items(): asset(source['packs'][name], name, row)
    tooling = source['tooling']
    if not isinstance(tooling, dict) or set(tooling) != {'metadata', 'source'}:
        raise ValueError('Missing matching first-party operator source.')
    asset(tooling['metadata'], 'delivery-tools.json', files['delivery-tools.json'])
    asset(tooling['source'], 'delivery-tools-source.tar.gz', {
        'sha256': tooling['source'].get('sha256'), 'bytes': tooling['source'].get('bytes')})
    if (not isinstance(tooling['source']['sha256'], str)
            or not re.fullmatch('[a-f0-9]{64}', tooling['source']['sha256'])
            or type(tooling['source']['bytes']) is not int or tooling['source']['bytes'] <= 0):
        raise ValueError('Invalid operator source hash/size.')
    if not isinstance(document['notices'], list) or not document['notices']:
        raise ValueError('Missing online notices.')
    acceptance = document['acceptance']
    if not isinstance(acceptance, dict) or set(acceptance) != {'provenance', 'packaging'}:
        raise ValueError('Missing online acceptance references.')
    for names in [document['notices'], *acceptance.values()]:
        if (not isinstance(names, list) or any(not isinstance(n, str) for n in names)
                or names != sorted(set(names)) or not set(names) <= files.keys()):
            raise ValueError('Invalid online evidence/notice references.')
    return document


def package_online(directory: Path, output: Path) -> dict:
    """Archive a prepared native installer, reading only its bounded file closure.

    Source preparation and historical-image adoption are explicit earlier steps.
    This operation neither creates tooling source nor reads dependency payloads.
    """
    from distribution import add_file, check_asset
    directory = Path(directory)
    document = validate_online(directory)
    output = Path(output)
    archive_path = output / archive_name(document)
    if archive_path.exists() or archive_path.is_symlink():
        raise FileExistsError('Online archive already exists.')
    inventory = read_manifest(directory / 'online-files.json')['files']
    output.mkdir(parents=True, exist_ok=True)
    prefix = archive_path.name.removesuffix('.tar.gz')
    with archive_path.open('xb') as stream, gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w|', format=tarfile.PAX_FORMAT) as archive:
            member = tarfile.TarInfo(prefix)
            member.type = tarfile.DIRTYPE
            member.mode = 0o755
            archive.addfile(member)
            for name in sorted({*inventory, 'online-files.json'}):
                add_file(archive, directory / name, prefix + '/' + name)
    check_asset(archive_path)
    row = file_entry(archive_path)
    return {'name': archive_path.name, **row, 'target_bytes': ONLINE_TARGET,
        'within_target': row['bytes'] <= ONLINE_TARGET}


def validate_online_archive(directory, archive_path):
    """Match a staged gzip archive to its locally verified extracted closure."""
    document = validate_online(directory)
    prefix = archive_name(document).removesuffix('.tar.gz')
    files = read_manifest(directory / 'online-files.json')['files']
    files['online-files.json'] = file_entry(directory / 'online-files.json')
    seen = set()
    with tarfile.open(archive_path, 'r:gz') as archive:
        for member in archive:
            if member.name in seen:
                raise ValueError('Duplicate online archive member.')
            seen.add(member.name)
            if member.name == prefix:
                if not member.isdir(): raise ValueError('Invalid online archive root.')
                continue
            name = member.name.removeprefix(prefix + '/')
            if (member.name != prefix + '/' + name or name not in files or not member.isfile()
                    or member.size != files[name]['bytes']):
                raise ValueError('Unsafe or unexpected online archive member.')
            with archive.extractfile(member) as stream:
                if hashlib.file_digest(stream, 'sha256').hexdigest() != files[name]['sha256']:
                    raise ValueError('Online archive member differs from closure.')
    if seen != {prefix} | {prefix + '/' + name for name in files}:
        raise ValueError('Incomplete online archive.')
