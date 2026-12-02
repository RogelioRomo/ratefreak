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
DOCUMENT_KEYS = {'format', 'version', 'revision', 'platform', 'migration',
    'offline_manifest_sha256', 'images', 'reference_images'}
from delivery_tools import LEGACY_FILES as TOOL_FILES, TOOL_FILES as SUPPLEMENT_FILES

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


def _metadata_files(manifest):
    return set(manifest['files']) - {
        image['file'] for key in ROLES for image in manifest[key].values()}


def _frozen_tools(path):
    """Read only the allowlisted tools; retain the original archive for hash proof."""
    from delivery_tools import ONLINE_FILES
    tools = {}
    seen = set()
    with tarfile.open(path, 'r:gz') as archive:
        for member in archive:
            name = member.name.rstrip('/')
            part = PurePosixPath(name)
            if (not name or part.is_absolute() or '..' in part.parts or '\\' in name
                    or str(part) != name or name in seen or not (member.isfile() or member.isdir())):
                raise ValueError('Unsafe frozen installation tooling archive.')
            seen.add(name)
            if name in TOOL_FILES | ONLINE_FILES:
                if not member.isfile() or member.size > 4 * 1024 * 1024:
                    raise ValueError('Missing or oversized frozen online tool.')
                tools[name] = archive.extractfile(member).read()
    if not TOOL_FILES <= tools.keys():
        raise ValueError('Frozen installation is missing required online tooling.')
    return tools


def _delivery_tools(directory,manifest):
    if 'delivery-tools.json' in manifest['files']:
        from delivery_tools import validate
        return validate(directory,manifest)
    return _frozen_tools(directory/'installation.tar.gz')


def _validate_documents(document, offline):
    if (set(document) != DOCUMENT_KEYS or type(document.get('format')) is not int
            or document['format'] != 1):
        raise ValueError('Unsupported online release schema.')
    version = offline.get('version')
    if (type(offline.get('format')) is not int or offline['format'] != 2
            or not isinstance(version, str) or not VERSION.fullmatch(version) or len(version) > 128
            or not isinstance(offline.get('revision'), str) or not re.fullmatch('[a-f0-9]{40}', offline['revision'])
            or offline.get('platform') != 'linux/amd64' or not offline.get('migration')
            or not isinstance(offline.get('files'), dict)):
        raise ValueError('Online delivery requires a qualified format-2 offline manifest.')
    if any(document.get(key) != offline.get(key) for key in ('version', 'revision', 'platform', 'migration')):
        raise ValueError('Online/offline release identities differ.')
    archives = set()
    for key, roles in ROLES.items():
        if (not isinstance(document.get(key), dict) or set(document[key]) != roles
                or not isinstance(offline.get(key), dict) or set(offline[key]) != roles):
            raise ValueError('Online release requires exactly five roles.')
        for role in roles:
            image = document[key][role]
            frozen = offline[key][role]
            tag = 'ratefreak-' + role + ':' + version.replace('+', '_')
            if (not isinstance(frozen, dict) or set(frozen) != {'id', 'tag', 'file'}
                    or not isinstance(image, dict) or set(image) != IMAGE_KEYS
                    or image.get('repository') != 'ghcr.io/rogelioromo/ratefreak-' + role
                    or image.get('tag') != tag or frozen['tag'] != tag
                    or image.get('local_id') != frozen['id']
                    or image.get('qualified_archive_id') != frozen['id']
                    or not isinstance(image.get('diff_ids'), list)
                    or any(not isinstance(v, str) or not DIGEST.fullmatch(v)
                        for v in [image.get('manifest_digest'), image.get('config_digest'),
                            image.get('local_id'), *image['diff_ids']])):
                raise ValueError('Invalid online image identity mapping.')
            if (not isinstance(frozen['file'], str) or frozen['file'] in archives
                    or frozen['file'] not in offline['files']):
                raise ValueError('Incomplete offline archive identities.')
            archives.add(frozen['file'])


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
    forbidden = {'release-manifest.json', 'installation.tar.gz', 'delivery-tools.tar.gz',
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


def package_online(directory: Path, registry_receipt: dict, output: Path, *, archive_proofs=None) -> dict:
    """Package a fully verified offline/source release and verified role mappings.

    Output is a new extracted directory; its deterministic archive is written
    beside it using the canonical release filename. Existing paths are immutable.
    """
    from distribution import add_file, check_asset
    from registry import qualified_identity
    from source_delivery import validate_release
    from release_manifest import validate_online_evidence
    if archive_proofs is None:
        manifest = validate_release(directory)
    else:
        manifest=read_manifest(directory/'release-manifest.json')
        if set(archive_proofs)!={r for roles in ROLES.values() for r in roles}:raise ValueError('Incomplete qualified archive proofs.')
        for name in _metadata_files(manifest):
            if file_entry(_path(directory,name))!=manifest['files'][name]:raise ValueError('Qualified metadata checksum differs: '+name)
        validate_online_evidence(manifest,directory,read_manifest)
    if manifest['format'] != 2:
        raise ValueError('Online packaging requires format 2.')
    document = {'format': 1, **{k: manifest[k] for k in ('version', 'revision', 'platform', 'migration')},
        'offline_manifest_sha256': file_entry(directory / 'release-manifest.json')['sha256'],
        **{key: registry_receipt.get(key) for key in ROLES}}
    _validate_documents(document, manifest)
    configs = {};proofs = {}
    for key, roles in ROLES.items():
        for role in roles:
            image = manifest[key][role]
            if archive_proofs is None:
                qualified = qualified_identity(directory / image['file'], image, manifest)
            else:
                proof=archive_proofs[role]
                qualified={**validate_proof(proof,manifest,image['id']),'archive_proof':proof,
                    'tag':image['tag'],'repository':'ghcr.io/rogelioromo/ratefreak-'+role}
            proofs[role]=qualified['archive_proof']
            mapping = document[key][role]
            if any(mapping[k] != qualified[k] for k in ('config_digest', 'diff_ids', 'qualified_archive_id', 'tag', 'repository')):
                raise ValueError('Registry receipt differs from frozen candidate identity.')
            configs[role]=proofs[role]['config'].encode()
    tools = _delivery_tools(directory,manifest)
    from delivery_tools import online_export
    maintainer = tools.get('MAINTAINER_REVISION', tools['SOURCE_REVISION']).decode().strip()
    operator, tools = online_export(tools, manifest, maintainer)
    output = Path(output)
    archive_path = output.parent / archive_name(manifest)
    if output.exists() or output.is_symlink() or archive_path.exists() or archive_path.is_symlink():
        raise FileExistsError('Online output already exists.')
    output.mkdir(parents=True, exist_ok=False)
    retired = {'installation.tar.gz', 'delivery-tools.json', 'delivery-tools.tar.gz'}
    for name in sorted(_metadata_files(manifest) - retired):
        shutil.copyfile(directory / name, output / name)
    for name, raw in {**tools, **{'image-configs/' + role + '.json': raw for role, raw in configs.items()}}.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream: stream.write(raw)
    for role,proof in proofs.items():
        (output/'image-archives').mkdir(exist_ok=True)
        write_json(output/'image-archives'/(role+'.json'),proof)
    write_json(output/'delivery-tools.json', operator)
    index = read_manifest(directory/'sources-manifest.json')
    # Deterministic tooling bytes are small and separate from immutable dependency packs.
    import io
    source_buffer = io.BytesIO()
    with gzip.GzipFile(filename='', fileobj=source_buffer, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w|', format=tarfile.PAX_FORMAT) as archive:
            for name, raw in sorted(tools.items()):
                member = tarfile.TarInfo(name); member.size = len(raw); member.mode = 0o644
                archive.addfile(member, io.BytesIO(raw))
    raw_source = source_buffer.getvalue()
    source_path = output.parent/'delivery-tools-source.tar.gz'
    with source_path.open('xb') as stream: stream.write(raw_source)
    from delivery_tools import identity as producer_identity
    def asset(name, row):
        return {'name': name, **row, 'url': 'https://github.com/RogelioRomo/ratefreak/releases/download/v'+manifest['version']+'/'+name}
    reference = {'format': 1, 'kind': 'online-sources', 'candidate': producer_identity(manifest),
        'dependency_index': asset('sources-manifest.json', file_entry(output/'sources-manifest.json')),
        'packs': {name: asset(name, row) for name, row in index['files'].items()},
        'tooling': {'metadata': asset('delivery-tools.json', file_entry(output/'delivery-tools.json')),
                    'source': asset(source_path.name, file_entry(source_path))}}
    write_json(output/'source-reference.json', reference)
    files = {p.relative_to(output).as_posix(): file_entry(p) for p in sorted(output.rglob('*')) if p.is_file()}
    document = {'format': 2, 'kind': 'online-release',
        **{k: manifest[k] for k in ('version', 'revision', 'platform', 'migration')},
        **{key: registry_receipt[key] for key in ROLES},
        'operator': {'name': 'delivery-tools.json', **files['delivery-tools.json']},
        'sources': {'name': 'source-reference.json', **files['source-reference.json']},
        'notices': sorted(name for name in files if 'notices' in name),
        'acceptance': {'provenance': sorted(name for name in files if 'acceptance' in name), 'packaging': []},
        'files': files}
    write_json(output / 'online-release.json', document)
    inventory = {p.relative_to(output).as_posix(): file_entry(p) for p in sorted(output.rglob('*')) if p.is_file()}
    write_json(output / 'online-files.json', {'format': 1, 'files': inventory})
    validate_online(output)
    prefix = archive_path.name.removesuffix('.tar.gz')
    with archive_path.open('xb') as stream, gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w|', format=tarfile.PAX_FORMAT) as archive:
            member = tarfile.TarInfo(prefix)
            member.type = tarfile.DIRTYPE
            member.mode = 0o755
            archive.addfile(member)
            for name in sorted({*inventory, 'online-files.json'}):
                add_file(archive, output / name, prefix + '/' + name)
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
