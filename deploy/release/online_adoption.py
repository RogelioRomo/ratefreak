"""Explicit one-time adoption of frozen qualification; never shipped to operators."""
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
from image_identity import DIGEST, validate_proof
from release_metadata import VERSION, read_manifest
from online import ROLES, IMAGE_KEYS, _path, file_entry, write_json, validate_online, package_online, archive_name

DOCUMENT_KEYS = {'format', 'version', 'revision', 'platform', 'migration',
    'offline_manifest_sha256', 'images', 'reference_images'}
from delivery_tools import LEGACY_FILES as TOOL_FILES, TOOL_FILES as SUPPLEMENT_FILES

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


def adopt_qualified_online(directory: Path, registry_receipt: dict, output: Path, *, archive_proofs, operator_directory: Path, tooling_source: Path) -> dict:
    """Explicitly adopt retained qualified inputs into a new native installer.

    Output is a new extracted directory; its deterministic archive is written
    beside it using the canonical release filename. Existing paths are immutable.
    """
    from distribution import add_file, check_asset
    from release_manifest import validate_online_evidence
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
            proof=archive_proofs[role]
            qualified={**validate_proof(proof,manifest,image['id']),'archive_proof':proof,
                'tag':image['tag'],'repository':'ghcr.io/rogelioromo/ratefreak-'+role}
            proofs[role]=qualified['archive_proof']
            mapping = document[key][role]
            if any(mapping[k] != qualified[k] for k in ('config_digest', 'diff_ids', 'qualified_archive_id', 'tag', 'repository')):
                raise ValueError('Registry receipt differs from frozen candidate identity.')
            configs[role]=proofs[role]['config'].encode()
    from delivery_tools import ONLINE_FILES, validate_online_export
    operator_directory=Path(operator_directory)
    operator=read_manifest(_path(operator_directory,'delivery-tools.json'))
    validate_online_export(operator,operator_directory,manifest)
    tools={name:_path(operator_directory,name).read_bytes() for name in ONLINE_FILES}
    from delivery_tools import deterministic_source
    tooling_source=Path(tooling_source)
    if (tooling_source.is_symlink() or not tooling_source.is_file()
            or tooling_source.read_bytes()!=deterministic_source(tools)):
        raise ValueError('Prepared tooling source differs from exact operator export.')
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
    source_path = output.parent/'delivery-tools-source.tar.gz'
    shutil.copyfile(tooling_source, source_path)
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
    return package_online(output, output.parent)



def qualified_inputs(directory):
    """Recheck selected qualification bytes and their five archived identities."""
    from online import _path
    from release_manifest import validate_online_evidence
    from image_identity import verify_execution_record,validate_proof
    manifest=read_manifest(directory/'release-manifest.json')
    for name in _metadata_files(manifest):
        if file_entry(_path(directory,name))!=manifest['files'][name]:raise ValueError('Qualified metadata changed: '+name)
    validate_online_evidence(manifest,directory,read_manifest)
    record=verify_execution_record(read_manifest(directory/'execution-identities.json')['candidate'],manifest)
    proofs={role:binding['archive'] for role,binding in record['identity_bindings'].items()}
    for group in ('images','reference_images'):
        for role,image in manifest[group].items():validate_proof(proofs[role],manifest,image['id'])
    return manifest,proofs


