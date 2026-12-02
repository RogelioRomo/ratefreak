"""Deterministic online installers and read-only, network-free local validation."""
import gzip
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile

from distribution import add_file, check_asset, file_entry, write_json
from registry import DIGEST, qualified_identity, _config_identity, MAX_METADATA
from image_identity import validate_proof
from release_bundle import VERSION, read_manifest, unique_object
from source_delivery import validate_release
from release_manifest import validate_online_evidence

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
            if name in TOOL_FILES:
                if not member.isfile() or member.size > 4 * 1024 * 1024:
                    raise ValueError('Missing or oversized frozen online tool.')
                tools[name] = archive.extractfile(member).read()
    if set(tools) != TOOL_FILES:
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


def validate_online(directory: Path) -> dict:
    """Validate the complete online closure without subprocesses or network access."""
    root = Path(directory)
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Missing or linked online directory.')
    document = read_manifest(_path(root, 'online-release.json'))
    offline_path = _path(root, 'release-manifest.json')
    offline = read_manifest(offline_path)
    _validate_documents(document, offline)
    if document['offline_manifest_sha256'] != file_entry(offline_path)['sha256']:
        raise ValueError('Offline manifest checksum differs from online binding.')
    inventory = read_manifest(_path(root, 'online-files.json'))
    if (set(inventory) != {'format', 'files'} or type(inventory.get('format')) is not int
            or inventory['format'] != 1 or not isinstance(inventory.get('files'), dict)):
        raise ValueError('Unsupported online file inventory.')
    metadata = _metadata_files(offline)
    tool_names=SUPPLEMENT_FILES if 'delivery-tools.json' in offline['files'] else TOOL_FILES
    expected = metadata | tool_names | {'release-manifest.json', 'online-release.json'} | {
        folder + '/' + role + '.json' for folder in ('image-configs','image-archives') for roles in ROLES.values() for role in roles}
    if set(inventory['files']) != expected:
        raise ValueError('Incomplete or unexpected online file inventory.')
    actual = set()
    directories = {str(p) for name in expected for p in PurePosixPath(name).parents if str(p) != '.'}
    for path in root.rglob('*'):
        name = path.relative_to(root).as_posix()
        if path.is_symlink() or not (path.is_file() or path.is_dir() and name in directories):
            raise ValueError('Linked, special or unexpected online member.')
        if path.is_file(): actual.add(name)
    if actual != expected | {'online-files.json'}:
        raise ValueError('Missing or extra online package files.')
    for name, row in inventory['files'].items():
        path = _path(root, name)
        if (not isinstance(row, dict) or set(row) != {'sha256', 'bytes'}
                or type(row.get('bytes')) is not int or row['bytes'] < 0 or file_entry(path) != row):
            raise ValueError('Online file checksum/size mismatch: ' + name)
        if name in metadata and row != offline['files'][name]:
            raise ValueError('Online evidence differs from frozen offline evidence.')
    tools = _delivery_tools(root,offline)
    for name, raw in tools.items():
        if (root / name).read_bytes() != raw:
            raise ValueError('Online tool differs from frozen candidate: ' + name)
    if ((root / 'VERSION').read_text().strip() != document['version']
            or (root / 'SOURCE_REVISION').read_text().strip() != document['revision']):
        raise ValueError('Online tooling belongs to another release.')
    for key, roles in ROLES.items():
        for role in roles:
            config_path=_path(root, 'image-configs/' + role + '.json')
            if config_path.stat().st_size>MAX_METADATA:raise ValueError('Oversized online image config.')
            raw = config_path.read_bytes()
            identity = _config_identity(raw, document)
            image = document[key][role]
            if any(identity[k] != image[k] for k in ('config_digest', 'diff_ids')):
                raise ValueError('Qualified config differs from online mapping.')
            proof=read_manifest(_path(root,'image-archives/'+role+'.json'))
            if 'execution-identities.json' in offline['files']:
                frozen=read_manifest(root/'execution-identities.json')['candidate']['identity_bindings'][role]['archive']
                if proof!=frozen:raise ValueError('Online descriptor proof differs from the frozen archive.')
            archived=validate_proof(proof,offline,offline[key][role]['id'])
            if archived['config_digest']!=identity['config_digest']:
                raise ValueError('Online archive proof differs from qualified config.')
    try:
        validate_online_evidence(offline, root, read_manifest)
    except (KeyError, TypeError, AttributeError, tarfile.TarError) as error:
        raise ValueError('Malformed online qualification evidence.') from error
    return document


def package_online(directory: Path, registry_receipt: dict, output: Path, *, archive_proofs=None) -> dict:
    """Package a fully verified offline/source release and verified role mappings.

    Output is a new extracted directory; its deterministic archive is written
    beside it using the canonical release filename. Existing paths are immutable.
    """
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
    output = Path(output)
    archive_path = output.parent / archive_name(manifest)
    if output.exists() or output.is_symlink() or archive_path.exists() or archive_path.is_symlink():
        raise FileExistsError('Online output already exists.')
    output.mkdir(parents=True, exist_ok=False)
    for name in sorted(_metadata_files(manifest) | {'release-manifest.json'}):
        shutil.copyfile(directory / name, output / name)
    for name, raw in {**tools, **{'image-configs/' + role + '.json': raw for role, raw in configs.items()}}.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream: stream.write(raw)
    for role,proof in proofs.items():
        (output/'image-archives').mkdir(exist_ok=True)
        write_json(output/'image-archives'/(role+'.json'),proof)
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
