"""Read-only identity binding between frozen image archives and registry images.

Adapters supply remote descriptor/config bytes in ``blobs`` (keyed by digest),
plus an actual Docker ``inspection`` of the pulled digest reference. Neither
registry digests nor image config digests are treated as Docker local IDs.
"""
import gzip
import hashlib
import json
from pathlib import Path
import re
import sys
import tarfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'self-host'))
from release_bundle import archive_members, unique_object

DIGEST = re.compile(r'sha256:[a-f0-9]{64}')
MANIFEST_TYPES = {
    'application/vnd.oci.image.manifest.v1+json',
    'application/vnd.docker.distribution.manifest.v2+json',
}
INDEX_TYPES = {
    'application/vnd.oci.image.index.v1+json',
    'application/vnd.docker.distribution.manifest.list.v2+json',
}
LAYER_TYPES = {
    'application/vnd.oci.image.layer.v1.tar': False,
    'application/vnd.oci.image.layer.v1.tar+gzip': True,
    'application/vnd.docker.image.rootfs.diff.tar.gzip': True,
}
ROLES = {'api', 'web', 'tools', 'postgres', 'caddy'}
MAX_METADATA = 4 * 1024 * 1024
MAX_DESCRIPTOR = 1024 * 1024
MAX_DEPTH = 8


def _digest(value):
    if not isinstance(value, str) or not DIGEST.fullmatch(value):
        raise ValueError('Invalid image digest.')
    return value


def _hash(raw):
    return 'sha256:' + hashlib.sha256(raw).hexdigest()


def _object(raw):
    try:
        value = json.loads(raw, object_pairs_hook=unique_object)
    except (UnicodeError, json.JSONDecodeError) as error:
        raise ValueError('Invalid image JSON.') from error
    if not isinstance(value, dict):
        raise ValueError('Expected image metadata object.')
    return value


def _config_identity(raw, release):
    config = _object(raw)
    runtime = config.get('config')
    labels = runtime.get('Labels') if isinstance(runtime, dict) else None
    rootfs = config.get('rootfs')
    if (release.get('platform') != 'linux/amd64' or config.get('os') != 'linux'
            or config.get('architecture') != 'amd64' or not isinstance(labels, dict)
            or labels.get('org.opencontainers.image.version') != release.get('version')
            or labels.get('org.opencontainers.image.revision') != release.get('revision')):
        raise ValueError('Image platform/labels do not match qualified release.')
    if (not isinstance(rootfs, dict) or rootfs.get('type') != 'layers'
            or not isinstance(rootfs.get('diff_ids'), list)):
        raise ValueError('Missing ordered image diff IDs.')
    return {'config_digest': _hash(raw),
        'diff_ids': [_digest(value) for value in rootfs['diff_ids']],
        'runtime_config': runtime, 'platform': 'linux/amd64',
        'version': release['version'], 'revision': release['revision']}


def _descriptor_bytes(descriptor, read, maximum):
    if not isinstance(descriptor, dict):
        raise ValueError('Invalid image descriptor.')
    identity = _digest(descriptor.get('digest'))
    size = descriptor.get('size')
    if type(size) is not int or size < 0 or size > maximum:
        raise ValueError('Missing or oversized descriptor size.')
    raw = read(identity, maximum)
    if not isinstance(raw, bytes) or len(raw) != size or _hash(raw) != identity:
        raise ValueError('Image descriptor checksum/size mismatch.')
    return raw


def _resolve(descriptor, read, depth=0):
    if depth > MAX_DEPTH:
        raise ValueError('Image descriptor resolution exceeded depth bound.')
    node = _object(_descriptor_bytes(descriptor, read, MAX_DESCRIPTOR))
    media = descriptor.get('mediaType')
    if (node.get('schemaVersion') != 2 or type(node.get('schemaVersion')) is not int
            or node.get('mediaType', media) != media):
        raise ValueError('Unsupported registry manifest format.')
    if media in INDEX_TYPES:
        children = node.get('manifests')
        if not isinstance(children, list) or not children or not all(isinstance(c, dict) for c in children):
            raise ValueError('Invalid image index.')
        # Older Docker OCI exports omit platform on their single descriptor.
        candidates = [child for child in children if child.get('platform') == {
            'architecture': 'amd64', 'os': 'linux'} or (
                len(children) == 1 and 'platform' not in child)]
        if len(candidates) != 1:
            raise ValueError('Index must resolve one linux/amd64 manifest.')
        return _resolve(candidates[0], read, depth + 1)
    if media not in MANIFEST_TYPES:
        raise ValueError('Unsupported image manifest media type.')
    if not isinstance(node.get('config'), dict) or not isinstance(node.get('layers'), list):
        raise ValueError('Incomplete image manifest.')
    for layer in node['layers']:
        if (not isinstance(layer, dict) or layer.get('mediaType') not in LAYER_TYPES
                or type(layer.get('size')) is not int or layer['size'] < 0):
            raise ValueError('Unsupported image layer descriptor.')
        _digest(layer.get('digest'))
    return descriptor, node


def qualified_identity(archive: Path, image: dict, release: dict) -> dict:
    """Reject malformed/unsafe archive metadata through one validation boundary."""
    try:
        return _qualified_identity(archive,image,release)
    except (KeyError,TypeError,AttributeError,UnicodeError,tarfile.TarError) as error:
        raise ValueError('Malformed qualified image archive.') from error


def _qualified_identity(archive: Path, image: dict, release: dict) -> dict:
    """Extract and verify a frozen Docker/OCI archive without loading it."""
    archive_members(archive, image['tag'])
    _digest(image.get('id'))
    role = image['tag'].partition(':')[0].removeprefix('ratefreak-')
    if role not in ROLES or image['tag'] != 'ratefreak-' + role + ':' + release['version'].replace('+', '_'):
        raise ValueError('Invalid qualified image tag.')
    with tarfile.open(archive, 'r:*') as saved:
        def payload(name, maximum=MAX_METADATA):
            if not isinstance(name, str):
                raise ValueError('Invalid archived image path.')
            try:
                member = saved.getmember(name)
            except KeyError:
                raise ValueError('Missing archived image identity.') from None
            if not member.isfile() or member.size > maximum:
                raise ValueError('Invalid or oversized archived image metadata.')
            with saved.extractfile(member) as stream:
                return stream.read(maximum + 1)

        def read_blob(identity, maximum):
            return payload('blobs/sha256/' + identity[7:], maximum)

        entry = json.loads(payload('manifest.json'), object_pairs_hook=unique_object)[0]
        raw = payload(entry.get('Config'))
        identity = _config_identity(raw, release)
        config_digest = identity['config_digest']
        if entry['Config'] not in (config_digest[7:] + '.json', 'blobs/sha256/' + config_digest[7:]):
            raise ValueError('Archived config checksum does not match its name.')
        layers = entry.get('Layers')
        if not isinstance(layers, list) or len(layers) != len(identity['diff_ids']):
            raise ValueError('Archived layers differ from qualified diff IDs.')
        descriptors = None
        if 'index.json' in saved.getnames():
            index = _object(payload('index.json', MAX_DESCRIPTOR))
            descriptor = index['manifests'][0]
            if image['id'] not in (config_digest, descriptor.get('digest')):
                raise ValueError('Archived OCI identity does not match offline image ID.')
            _, node = _resolve(descriptor, read_blob)
            if _descriptor_bytes(node['config'], read_blob, MAX_METADATA) != raw:
                raise ValueError('OCI manifest config differs from saved config.')
            descriptors = node['layers']
            if len(descriptors) != len(layers):
                raise ValueError('OCI manifest layers differ from saved layers.')
        elif image['id'] != config_digest:
            raise ValueError('Archived Docker identity does not match offline image ID.')
        for number, name in enumerate(layers):
            if not isinstance(name, str):
                raise ValueError('Invalid archived layer path.')
            try:
                member = saved.getmember(name)
            except KeyError:
                raise ValueError('Missing archived layer.') from None
            if not member.isfile():
                raise ValueError('Linked or invalid archived layer.')
            compressed = False
            if descriptors is not None:
                descriptor = descriptors[number]
                if (name != 'blobs/sha256/' + descriptor['digest'][7:]
                        or member.size != descriptor['size']):
                    raise ValueError('OCI layer descriptor does not match archive.')
                with saved.extractfile(member) as stream:
                    if 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest() != descriptor['digest']:
                        raise ValueError('Archived layer checksum mismatch.')
                compressed = LAYER_TYPES[descriptor['mediaType']]
            with saved.extractfile(member) as stream:
                try:
                    if compressed:
                        with gzip.GzipFile(fileobj=stream) as uncompressed:
                            actual = hashlib.file_digest(uncompressed, 'sha256').hexdigest()
                    else:
                        actual = hashlib.file_digest(stream, 'sha256').hexdigest()
                except (OSError, EOFError) as error:
                    raise ValueError('Invalid compressed image layer.') from error
            if 'sha256:' + actual != identity['diff_ids'][number]:
                raise ValueError('Archived ordered layer diff IDs do not match config.')
    return {**identity, 'qualified_archive_id': image['id'], 'tag': image['tag'],
        'repository': 'ghcr.io/rogelioromo/ratefreak-' + role}


def validate_registry_identity(qualified: dict, remote: dict) -> dict:
    """Validate descriptor bytes and actual pull inspection; return online fields.

    ``remote`` contains ``repository``, ``descriptor``, a ``blobs`` digest-to-bytes
    mapping for manifest/index/config documents, and Docker ``inspection``.
    Image layers are validated through the pulled image's ordered RootFS IDs;
    callers must inspect the digest they pulled, never an unrelated local tag.
    """
    if remote.get('repository') != qualified['repository']:
        raise ValueError('Registry repository does not match qualified role.')

    def read(identity, maximum):
        blobs = remote.get('blobs')
        if not isinstance(blobs, dict):
            raise ValueError('Invalid registry metadata blob inventory.')
        raw = blobs.get(identity)
        if not isinstance(raw, bytes) or len(raw) > maximum:
            raise ValueError('Missing or oversized registry identity bytes.')
        return raw

    descriptor, node = _resolve(remote.get('descriptor'), read)
    raw = _descriptor_bytes(node['config'], read, MAX_METADATA)
    identity = _config_identity(raw, qualified)
    if any(identity[key] != qualified[key] for key in identity):
        raise ValueError('Registry config/layer identity differs from qualified content.')
    if len(node['layers']) != len(qualified['diff_ids']):
        raise ValueError('Registry layer count differs from qualified content.')
    inspected = remote.get('inspection')
    validate_inspected_identity(qualified, inspected)
    return {'repository': qualified['repository'], 'manifest_digest': descriptor['digest'],
        'config_digest': qualified['config_digest'], 'diff_ids': list(qualified['diff_ids']),
        'qualified_archive_id': qualified['qualified_archive_id'], 'local_id': inspected['Id'],
        'tag': qualified['tag']}


def validate_inspected_identity(qualified: dict, inspected: dict) -> None:
    """Require Docker's actual local identity/config/layers to match qualification."""
    if not isinstance(inspected, dict) or inspected.get('Id') != qualified['qualified_archive_id']:
        raise ValueError('Registry backend local identity differs from offline qualified ID.')
    if (inspected.get('Architecture') != 'amd64' or inspected.get('Os') != 'linux'
            or inspected.get('Config') != qualified['runtime_config']
            or inspected.get('RootFS') != {'Type': 'layers', 'Layers': qualified['diff_ids']}):
        raise ValueError('Pulled image platform/config/ordered layers differ from qualification.')


def publish_candidate(directory: Path, expected_inventory_sha256: str, registry_client,
                      *, downloads_directory: Path | None = None, approval: dict | None = None) -> dict:
    """Push only reviewed archives; the trusted caller authenticates dispatch/run provenance.

    ``record`` persists a portable receipt outside the frozen directory after each
    verified role. Existing version refs are never overwritten on a retry.
    """
    from distribution import validate_publication, file_entry
    from source_delivery import validate_release
    if not isinstance(expected_inventory_sha256,str) or not re.fullmatch('[a-f0-9]{64}',expected_inventory_sha256):
        raise ValueError('An explicitly approved inventory hash is required.')
    if not isinstance(approval,dict) or approval.get('actor')!='RogelioRomo' or approval.get('triggering_actor')!='RogelioRomo' or approval.get('repository')!='RogelioRomo/ratefreak' or approval.get('approved_inventory_sha256')!=expected_inventory_sha256:
        raise ValueError('Owner dispatch and approved inventory must match.')
    for name in ('actor_id','repository_id','run_id','run_attempt'):
        if not isinstance(approval.get(name),str) or not re.fullmatch('[1-9][0-9]*',approval[name]):raise ValueError('Missing approval provenance.')
    _digest(approval.get('candidate_digest'))
    if not isinstance(approval.get('workflow_revision'),str) or not re.fullmatch('[a-f0-9]{40}',approval['workflow_revision']):raise ValueError('Missing trusted workflow revision.')
    downloads=downloads_directory or directory.parent/'downloads'
    if file_entry(downloads/'publication-files.json')['sha256']!=expected_inventory_sha256:
        raise ValueError('Downloaded inventory differs from owner approval.')
    validate_publication(directory,downloads)
    release=validate_release(directory)
    if release['format']!=2 or any(approval.get(k)!=release[k] for k in ('version','revision')):
        raise ValueError('Approved release identity differs from frozen candidate.')
    identities={}
    for group in ('images','reference_images'):
        for role,image in release[group].items():identities[role]=qualified_identity(directory/image['file'],image,release)
    order=('api','web','tools','postgres','caddy')
    tag=release['version'].replace('+','_')
    receipt={'format':1,'version':release['version'],'revision':release['revision'],'inventory_sha256':expected_inventory_sha256,
             'approval':dict(approval),'images':{},'reference_images':{},'complete':False}
    existing={}
    # A conflict in the fifth role must stop before any image is loaded/pushed.
    for role in order:
        remote=registry_client.inspect(role,tag)
        existing[role]=validate_registry_identity(identities[role],remote) if remote is not None else None
    registry_client.record(receipt)
    if any(value is None for value in existing.values()):registry_client.load(directory)
    for role in order:
        qualified=identities[role]
        mapping=existing[role]
        if mapping is None:
            # Recheck mutable version refs immediately before a write.
            remote=registry_client.inspect(role,tag)
            if remote is None:
                registry_client.push(role,qualified['tag'],qualified['repository']+':'+tag)
                remote=registry_client.inspect(role,tag)
            if remote is None:raise ValueError('Pushed version reference is missing.')
            mapping=validate_registry_identity(qualified,remote)
        receipt['images' if role in {'api','web','tools'} else 'reference_images'][role]=mapping
        registry_client.record(receipt)
    receipt['complete']=True
    registry_client.record(receipt)
    return receipt
