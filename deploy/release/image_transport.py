"""Private image transport and retained qualification readers; no operator loader.

Candidate review uses local image tar files. Historical qualification validation
is retained solely for immutable evidence/source adoption, never installation.
"""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import tarfile
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))

from release_metadata import VERSION, unique_object, read_manifest, regular_file
from image_identity import MAX_METADATA, digest, config_identity, object_json, checked_digest, validate_proof

def archive_members(path,tag):
    with tarfile.open(path,'r:*') as archive:
        names=set()
        for member in archive:
            normalized=member.name.rstrip('/')
            name=PurePosixPath(normalized)
            if not normalized or name.is_absolute() or '..' in name.parts or '\\' in normalized or str(name)!=normalized or normalized in names or not(member.isfile() or member.isdir()):
                raise ValueError('Unsafe or duplicate archive member.')
            names.add(normalized)
        if not names or 'manifest.json' not in names:raise ValueError('Missing Docker image manifest.')
        entry=archive.getmember('manifest.json')
        if entry.size>1024*1024:raise ValueError('Oversized Docker image manifest.')
        payload=json.load(archive.extractfile(entry),object_pairs_hook=unique_object)
        if not isinstance(payload,list) or len(payload)!=1 or not isinstance(payload[0],dict) or payload[0].get('RepoTags')!=[tag]:
            raise ValueError('Image archive must contain only the selected release tag.')
        if 'index.json' in names:
            index_entry=archive.getmember('index.json')
            if index_entry.size>1024*1024:raise ValueError('Oversized OCI index.')
            index=json.load(archive.extractfile(index_entry),object_pairs_hook=unique_object)
            manifests=index.get('manifests',[]) if isinstance(index,dict) else []
            if len(manifests)!=1 or not isinstance(manifests[0],dict):raise ValueError('OCI index must select one image.')
            annotations=manifests[0].get('annotations',{})
            if annotations.get('io.containerd.image.name') not in (tag,'docker.io/library/'+tag) or annotations.get('org.opencontainers.image.ref.name')!=tag.split(':')[1]:
                raise ValueError('OCI index contains unrelated image tags.')

def bundled_images(manifest):
    """Keep application and reference schemas separate while loading one set."""
    references=manifest.get('reference_images',{})
    if 'reference_images' in manifest and (not isinstance(references,dict) or set(references)!={'postgres','caddy'}):
        raise ValueError('Incomplete release reference images.')
    if any(not isinstance(image,dict) or set(image)!={'id','tag','file'} for image in references.values()):
        raise ValueError('Invalid release reference image metadata.')
    return {**manifest['images'],**references}

def archive_identity(path,image,manifest):
    """Return the hash-bound proof; a producer ID need not be this daemon's ID."""
    import sys
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'release'))
    return archive_proof(path,image,manifest)

def validate_bundle(directory: Path, manifest_name="release-manifest.json") -> dict:
    if directory.is_symlink():raise ValueError('Linked bundle directory.')
    root=directory.resolve();manifest=read_manifest(root/manifest_name)
    version=manifest.get('version','');revision=manifest.get('revision','')
    if not isinstance(version,str) or len(version)>128 or not VERSION.fullmatch(version) or any(p.isdigit() and len(p)>1 and p[0]=='0' for p in version.partition('-')[2].partition('+')[0].split('.')):
        raise ValueError('Invalid release version.')
    if (type(manifest.get('format')) is not int or manifest['format'] not in (1,2)) or manifest.get('platform')!='linux/amd64' or (not isinstance(revision,str) or not re.fullmatch('[a-f0-9]{40}',revision)) or not manifest.get('migration'):
        raise ValueError('Unsupported release identity/platform.')
    if manifest['format']==2 and (not isinstance(manifest.get('reference_images'),dict) or set(manifest['reference_images'])!={'postgres','caddy'}):raise ValueError('Format 2 requires all five images.')
    files=manifest.get('files');images=manifest.get('images')
    if not isinstance(files,dict) or not files or not isinstance(images,dict) or set(images)!={'api','web','tools'}:raise ValueError('Incomplete release inventory.')
    for name,entry in files.items():
        path=regular_file(root,name)
        if not isinstance(entry,dict) or not re.fullmatch('[a-f0-9]{64}',entry.get('sha256','')) or entry.get('bytes')!=path.stat().st_size:raise ValueError('Invalid artifact size/hash.')
        with path.open('rb') as stream:actual=hashlib.file_digest(stream,'sha256').hexdigest()
        if actual!=entry['sha256']:raise ValueError('Artifact checksum mismatch.')
    archives=set();proofs={}
    for name,image in bundled_images(manifest).items():
        if not isinstance(image,dict) or not all(isinstance(image.get(key),str) for key in ('file','tag','id')) or image.get('file') not in files or image['file'] in archives or image.get('tag')!='ratefreak-'+name+':'+version.replace('+','_') or not re.fullmatch('sha256:[a-f0-9]{64}',image.get('id','')):
            raise ValueError('Mixed or invalid release images.')
        archives.add(image['file']);archive_members(regular_file(root,image['file']),image['tag'])
        if 'reference_images' in manifest:proofs[name]=archive_identity(regular_file(root,image['file']),image,manifest)
    if 'execution-identities.json' in files:
        records=read_manifest(root/'execution-identities.json')
        if any(records.get('candidate',{}).get('identity_bindings',{}).get(role,{}).get('archive')!=proof for role,proof in proofs.items()):
            raise ValueError('Execution proof differs from the frozen archive.')
    from release_manifest import validate
    try:validate(manifest,root,manifest_name,read_manifest)
    except (KeyError,TypeError,tarfile.TarError,AttributeError) as error:raise ValueError('Malformed or incomplete release evidence.') from error
    return manifest


def archive_proof(path, image, release):
    try:
        return _archive_proof(path,image,release)
    except (KeyError,TypeError,AttributeError,tarfile.TarError) as error:
        raise ValueError('Malformed archived image proof.') from error


def _archive_proof(path, image, release):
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


