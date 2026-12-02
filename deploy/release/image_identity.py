"""Hash-bound image identity across Docker's classic and containerd stores.

Producer IDs remain release evidence. Only config/descriptor IDs proved by the
acquired archive or immutable registry object may become execution selections.
"""
import hashlib
import json
import re
import tarfile

DIGEST = re.compile(r'sha256:[a-f0-9]{64}')
MAX_METADATA = 4 * 1024 * 1024
INDEX_TYPES = {'application/vnd.oci.image.index.v1+json', 'application/vnd.docker.distribution.manifest.list.v2+json'}
MANIFEST_TYPES = {'application/vnd.oci.image.manifest.v1+json', 'application/vnd.docker.distribution.manifest.v2+json'}


def digest(raw):
    return 'sha256:' + hashlib.sha256(raw).hexdigest()


def object_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result: raise ValueError('Duplicate image metadata property.')
            result[key] = value
        return result
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict): raise ValueError('Expected image metadata object.')
    return value


def checked_digest(value):
    if not isinstance(value, str) or not DIGEST.fullmatch(value): raise ValueError('Invalid image identity digest.')
    return value


def runtime_config(value):
    if not isinstance(value, dict): raise ValueError('Missing image runtime configuration.')
    result = value.copy()
    # These Docker API defaults have identical execution semantics when omitted.
    defaults = {'User': '', 'WorkingDir': '', 'Hostname': '', 'Domainname': '', 'Image': '',
                'AttachStdin': False, 'AttachStdout': False, 'AttachStderr': False,
                'OpenStdin': False, 'StdinOnce': False, 'Tty': False,
                'ArgsEscaped': False, 'NetworkDisabled': False}
    for key, default in defaults.items():
        if key in result and (result[key] is None or (type(default) is bool and result[key] is default)
                              or (type(default) is str and type(result[key]) is str and result[key] == default)):
            result.pop(key)
    # Docker API v29 omits these nil/empty fields; older negotiated APIs retain them.
    for key,kind in {'Cmd':list,'Entrypoint':list,'Env':list,'OnBuild':list,'Labels':dict,'Volumes':dict}.items():
        if key in result and (result[key] is None or type(result[key]) is kind and len(result[key])==0):result.pop(key)
    return result


def config_identity(raw, release):
    config = object_json(raw)
    runtime = config.get('config'); rootfs = config.get('rootfs')
    labels = runtime.get('Labels') if isinstance(runtime, dict) else None
    if (release.get('platform') != 'linux/amd64' or config.get('os') != 'linux'
            or config.get('architecture') != 'amd64' or not isinstance(labels, dict)
            or labels.get('org.opencontainers.image.version') != release.get('version')
            or labels.get('org.opencontainers.image.revision') != release.get('revision')):
        raise ValueError('Image platform/labels do not match qualified release.')
    if not isinstance(rootfs, dict) or rootfs.get('type') != 'layers' or not isinstance(rootfs.get('diff_ids'), list):
        raise ValueError('Missing ordered image diff IDs.')
    return {'config_digest': digest(raw), 'diff_ids': [checked_digest(x) for x in rootfs['diff_ids']],
            'runtime_config': runtime, 'platform': 'linux/amd64',
            'version': release['version'], 'revision': release['revision']}


def validate_proof(proof, release, producer_id):
    try:
        return _validate_proof(proof, release, producer_id)
    except (KeyError, TypeError, AttributeError) as error:
        raise ValueError('Malformed archived image proof.') from error


def _validate_proof(proof, release, producer_id):
    if (not isinstance(proof, dict) or set(proof) != {'format', 'producer_id', 'config', 'root', 'nodes'}
            or type(proof.get('format')) is not int or proof['format'] != 1
            or proof['producer_id'] != checked_digest(producer_id) or not isinstance(proof['config'], str)
            or not isinstance(proof['nodes'], dict) or len(proof['nodes']) > 32):
        raise ValueError('Invalid archived image proof.')
    raw_config = proof['config'].encode()
    if len(raw_config) > MAX_METADATA: raise ValueError('Oversized archived config.')
    identity = config_identity(raw_config, release)
    ids = {identity['config_digest']}; visited = set()
    if sum(len(value.encode()) for value in proof['nodes'].values() if isinstance(value, str)) + len(raw_config) > MAX_METADATA:
        raise ValueError('Oversized archived descriptor proof.')

    def resolve(descriptor, depth=0):
        if depth > 8 or not isinstance(descriptor, dict): raise ValueError('Invalid archived descriptor chain.')
        key = checked_digest(descriptor.get('digest'))
        text = proof['nodes'].get(key)
        if not isinstance(text, str): raise ValueError('Missing archived descriptor.')
        raw = text.encode()
        if len(raw) > MAX_METADATA or digest(raw) != key: raise ValueError('Archived descriptor checksum mismatch.')
        if 'size' in descriptor and (type(descriptor['size']) is not int or descriptor['size'] != len(raw)):
            raise ValueError('Archived descriptor size mismatch.')
        node = object_json(raw); visited.add(key)
        if type(node.get('schemaVersion')) is not int or node['schemaVersion'] != 2:
            raise ValueError('Invalid archived manifest version.')
        media = descriptor.get('mediaType', node.get('mediaType'))
        if 'manifests' in node:
            if media is not None and media not in INDEX_TYPES: raise ValueError('Invalid archived index media type.')
            children = node['manifests']
            if not isinstance(children, list) or not children or not all(isinstance(c, dict) for c in children):
                raise ValueError('Invalid archived index.')
            chosen = [c for c in children if c.get('platform') == {'architecture': 'amd64', 'os': 'linux'}
                      or len(children) == 1 and 'platform' not in c]
            if len(chosen) != 1: raise ValueError('Archived index must select one linux/amd64 image.')
            resolve(chosen[0], depth + 1)
        else:
            if media is not None and media not in MANIFEST_TYPES: raise ValueError('Invalid archived manifest media type.')
            if node.get('config', {}).get('digest') != identity['config_digest']:
                raise ValueError('Archived descriptor config differs from qualified config.')
        ids.add(key)
    if proof['root'] is not None: resolve(proof['root'])
    if visited != set(proof['nodes']): raise ValueError('Unreferenced archived proof nodes.')
    if producer_id not in ids: raise ValueError('Producer ID is not proved by the archived config/descriptor chain.')
    return {**identity, 'qualified_archive_id': producer_id, 'archive_ids': sorted(ids)}


def archive_proof(path, image, release):
    try:
        return _archive_proof(path,image,release)
    except (KeyError,TypeError,AttributeError,tarfile.TarError) as error:
        raise ValueError('Malformed archived image proof.') from error


def _archive_proof(path, image, release):
    # Import lazily to share the existing path/tag/duplicate-member boundary.
    import sys
    from pathlib import Path
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))
    from release_bundle import archive_members
    archive_members(path, image['tag'])
    with tarfile.open(path, 'r:*') as archive:
        def payload(name):
            member = archive.getmember(name)
            if not member.isfile() or member.size > MAX_METADATA: raise ValueError('Invalid archived identity metadata.')
            return archive.extractfile(member).read()
        saved = json.loads(payload('manifest.json'))[0]
        config = payload(saved['Config']); config_digest = digest(config)
        if saved['Config'] not in (config_digest[7:] + '.json', 'blobs/sha256/' + config_digest[7:]):
            raise ValueError('Archived config checksum does not match its name.')
        identity = config_identity(config, release)
        if not isinstance(saved.get('Layers'), list) or len(saved['Layers']) != len(identity['diff_ids']):
            raise ValueError('Archived layers differ from config.')
        proof = {'format': 1, 'producer_id': image['id'], 'config': config.decode(), 'root': None, 'nodes': {}}
        if 'index.json' in archive.getnames():
            index = object_json(payload('index.json')); roots = index.get('manifests')
            if not isinstance(roots, list) or len(roots) != 1: raise ValueError('Archived index must select one image.')
            proof['root'] = roots[0]
            def collect(descriptor, depth=0):
                if depth > 8 or not isinstance(descriptor, dict): raise ValueError('Invalid archived descriptor chain.')
                key = checked_digest(descriptor.get('digest')); raw = payload('blobs/sha256/' + key[7:])
                if digest(raw) != key: raise ValueError('Archived descriptor checksum mismatch.')
                proof['nodes'][key] = raw.decode(); node = object_json(raw)
                if 'manifests' in node:
                    children = node['manifests']
                    if not isinstance(children, list) or not children or not all(isinstance(c, dict) for c in children):
                        raise ValueError('Invalid archived index.')
                    chosen = [c for c in children if c.get('platform') == {'architecture': 'amd64', 'os': 'linux'}
                              or len(children) == 1 and 'platform' not in c]
                    if len(chosen) != 1: raise ValueError('Archived index must select one linux/amd64 image.')
                    collect(chosen[0], depth + 1)
            collect(proof['root'])
        validate_proof(proof, release, image['id'])
        return proof


def resolve_local(identity, inspected, *, additional_ids=()):
    allowed = {identity['config_digest'], *identity.get('archive_ids', [identity['qualified_archive_id']])}
    allowed.update(checked_digest(value) for value in additional_ids)
    if not isinstance(inspected, dict) or not isinstance(inspected.get('Id'),str) or inspected['Id'] not in allowed:
        raise ValueError('Unproved Docker local image identity.')
    if (inspected.get('Architecture') != 'amd64' or inspected.get('Os') != 'linux'
            or runtime_config(inspected.get('Config')) != runtime_config(identity['runtime_config'])
            or inspected.get('RootFS') != {'Type': 'layers', 'Layers': identity['diff_ids']}):
        raise ValueError('Loaded image platform/config/ordered layers differ from qualification.')
    return inspected['Id']


def execution_selection(manifest, proofs, inspections, *, mode='bundle', additional_ids=None):
    import copy
    result=copy.deepcopy(manifest);result['mode']=mode
    result['identity_bindings']={}
    for group,producer_group in [('images','producer_images'),('reference_images','producer_reference_images')]:
        if group not in manifest:continue
        result[producer_group]={role:image['id'] for role,image in manifest[group].items()}
        for role,image in manifest[group].items():
            identity=validate_proof(proofs[role],manifest,image['id'])
            extra=list((additional_ids or {}).get(role,[]))
            observed=resolve_local(identity,inspections[role],additional_ids=extra)
            result[group][role]['id']=observed
            result['identity_bindings'][role]={'archive':copy.deepcopy(proofs[role]),'additional_ids':extra,'observed_id':observed}
    return result


def previous_extra_ids(selection, manifest, proofs):
    """Carry only compatible bindings from the protected current instance state."""
    if not isinstance(selection,dict) or not selection.get('identity_bindings'):
        return {}
    if any(selection.get(k)!=manifest.get(k) for k in ('version','revision','platform')):
        return {}
    result={}
    for group,producer_group in [('images','producer_images'),('reference_images','producer_reference_images')]:
        for role,image in manifest.get(group,{}).items():
            if selection.get(producer_group,{}).get(role)!=image['id']:
                raise ValueError('Current selection producer binding differs from this release.')
            binding=selection['identity_bindings'].get(role)
            if not isinstance(binding,dict) or set(binding)!={'archive','additional_ids','observed_id'} or not isinstance(binding['additional_ids'],list):
                raise ValueError('Invalid current image binding.')
            prior=validate_proof(binding['archive'],manifest,image['id'])
            incoming=validate_proof(proofs[role],manifest,image['id'])
            if prior['config_digest']!=incoming['config_digest']:
                raise ValueError('Current selection config differs from incoming release.')
            extra=[checked_digest(x) for x in binding['additional_ids']]
            selected=selection.get(group,{}).get(role,{})
            if (selected.get('id')!=binding['observed_id']
                    or binding['observed_id'] not in set(prior['archive_ids'])|set(extra)):
                raise ValueError('Current execution ID is not proved by its stored binding.')
            result[role]=sorted(set(extra)|set(prior['archive_ids']))
    return result


def verified_producer_images(selection, inspect_image):
    """Stable backup protocol identities from the proved execution selection."""
    if not isinstance(selection,dict) or not selection.get('identity_bindings'):
        raise ValueError('Selection lacks verified producer bindings.')
    result={}
    for group,producer_group in [('images','producer_images'),('reference_images','producer_reference_images')]:
        for role,image in selection.get(group,{}).items():
            producer=selection.get(producer_group,{}).get(role)
            binding=selection['identity_bindings'].get(role)
            if not isinstance(binding,dict) or image.get('id')!=binding.get('observed_id'):
                raise ValueError('Selected execution ID differs from its binding.')
            identity=validate_proof(binding['archive'],selection,producer)
            observed=resolve_local(identity,inspect_image(image['id']),additional_ids=binding.get('additional_ids',[]))
            if observed!=image['id']:raise ValueError('Selected image identity changed.')
            if group=='images':result[role]=producer
    if set(result)!={'api','web','tools'}:raise ValueError('Incomplete stable backup image set.')
    return result


def verify_execution_record(record, expected=None, *, registry_digests=None):
    """Verify a static offline qualification record without requiring Docker."""
    if registry_digests is not None and (not isinstance(registry_digests,dict) or set(registry_digests)!={'api','web','tools','postgres','caddy'}):
        raise ValueError('Incomplete verified registry identity map.')
    if not isinstance(record,dict) or set(record.get('images',{}))!={'api','web','tools'} or set(record.get('reference_images',{}))!={'postgres','caddy'}:
        raise ValueError('Incomplete five-image execution record.')
    if expected is not None and any(record.get(k)!=expected.get(k) for k in ('version','revision','platform')):
        raise ValueError('Execution record belongs to another release.')
    for group,producer_group in [('images','producer_images'),('reference_images','producer_reference_images')]:
        producers=record.get(producer_group)
        if not isinstance(producers,dict) or set(producers)!=set(record[group]):raise ValueError('Incomplete producer map.')
        for role,image in record[group].items():
            producer=producers[role]
            if expected is not None and producer!=expected[group][role]['id']:
                raise ValueError('Execution record differs from frozen producer identity.')
            binding=record.get('identity_bindings',{}).get(role)
            if not isinstance(binding,dict) or set(binding)!={'archive','additional_ids','observed_id'} or not isinstance(binding['additional_ids'],list):
                raise ValueError('Qualification requires exact archived descriptor/config proofs.')
            identity=validate_proof(binding['archive'],record,producer)
            extra=[checked_digest(x) for x in binding['additional_ids']]
            permitted=set(identity['archive_ids'])
            if registry_digests is not None:permitted.add(checked_digest(registry_digests[role]))
            if (registry_digests is None and extra) or not set(extra)<=permitted:
                raise ValueError('Execution record has an unproved registry identity.')
            if binding['observed_id']!=image.get('id') or image.get('id') not in permitted:
                raise ValueError('Execution record contains an unproved observed image ID.')
    return record


def refresh_execution_selection(record, inspections, *, registry_digests=None):
    """Recheck actual Docker objects before using a saved qualification binding."""
    import copy
    verify_execution_record(record,registry_digests=registry_digests)
    frozen=copy.deepcopy(record);proofs={}
    for group,producer_group in [('images','producer_images'),('reference_images','producer_reference_images')]:
        for role,image in frozen[group].items():
            image['id']=record[producer_group][role]
            proofs[role]=record['identity_bindings'][role]['archive']
    return execution_selection(frozen,proofs,inspections,mode=record.get('mode','bundle'),additional_ids={r:[registry_digests[r]] for r in proofs} if registry_digests else None)
