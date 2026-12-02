"""Bound first-party operator supplement exported from an exact trusted Git commit."""
import gzip
import hashlib
import io
import json
from pathlib import Path,PurePosixPath
import re
import subprocess
import tarfile

LEGACY_FILES={
    'LICENSE','VERSION','SOURCE_REVISION',
    *{'deploy/self-host/'+name for name in ['ratefreak.py','release_bundle.py','release_manifest.py','online_release.py','entrypoint.py','maintenance.py','compose.yaml','compose.caddy.yaml','compose.host-proxy.yaml','Caddyfile','database.sql','edge-entrypoint.sh']},
    *{'deploy/release/'+name for name in ['bundle.py','online.py','distribution.py','registry.py','delivery_tools.py','image_identity.py','source_delivery.py','source_inventory.py','reference_sources.py']}}
RUNTIME_FILES={'deploy/self-host/'+name for name in ['entrypoint.py','maintenance.py','compose.yaml','compose.caddy.yaml','compose.host-proxy.yaml','Caddyfile','database.sql','edge-entrypoint.sh']}
GENERATED={'VERSION','SOURCE_REVISION','MAINTAINER_REVISION'}
TOOL_FILES=LEGACY_FILES|{'MAINTAINER_REVISION','deploy/release/delivery_tools.py','deploy/compliance/source_bundle.py'}
GIT_FILES=TOOL_FILES-GENERATED
ARTIFACTS={'delivery-tools.tar.gz','delivery-tools.json'}
SOURCE_FILES={'delivery-tools-source.tar.gz','delivery-tools.json'}
LIMIT=4*1024*1024


def modern(manifest):
    return tuple(map(int,manifest['version'].split('+',1)[0].split('-',1)[0].split('.'))) >= (0,1,2)


def entry(raw):return {'sha256':hashlib.sha256(raw).hexdigest(),'bytes':len(raw)}
def blob(raw):return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()

def unique(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate tooling metadata field.')
        result[key]=value
    return result

def read_json(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>LIMIT:raise ValueError('Invalid tooling metadata.')
    return json.loads(path.read_bytes(),object_pairs_hook=unique)

def archive_files(path,allowed,*,exact=True):
    result={};seen=set()
    with tarfile.open(path,'r:gz') as archive:
        for member in archive:
            name=member.name.rstrip('/');part=PurePosixPath(name)
            if (not name or str(part)!=name or part.is_absolute() or '..' in part.parts or '\\' in name or name in seen
                    or not(member.isfile() or member.isdir())):raise ValueError('Unsafe tooling archive.')
            seen.add(name)
            if name in allowed:
                if not member.isfile() or member.size>LIMIT:raise ValueError('Invalid tooling member.')
                result[name]=archive.extractfile(member).read()
            elif exact and member.isfile():raise ValueError('Unindexed tooling member.')
            elif exact and not any(n.startswith(name+'/') for n in allowed):raise ValueError('Unexpected tooling directory.')
    if set(result)!=allowed:raise ValueError('Missing tooling member.')
    return result


def identity(manifest):
    return {**{k:manifest[k] for k in ('version','revision','platform')},
        **{group:{role:image['id'] for role,image in manifest[group].items()} for group in ('images','reference_images')}}


def generated(manifest,revision):
    return {'VERSION':(manifest['version']+'\n').encode(),'SOURCE_REVISION':(manifest['revision']+'\n').encode(),'MAINTAINER_REVISION':(revision+'\n').encode()}


def git_files(repository,revision,*,names=None):
    if not isinstance(revision,str) or not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('Exact tooling commit required.')
    result={}
    for name in sorted(GIT_FILES if names is None else names):
        row=subprocess.check_output(['git','-C',str(repository),'ls-tree',revision,'--',name],text=True).strip().split()
        if len(row)!=4 or row[0] not in ('100644','100755') or row[1]!='blob' or row[3]!=name:raise ValueError('Missing regular Git tooling source: '+name)
        raw=subprocess.check_output(['git','-C',str(repository),'cat-file','blob',row[2]])
        if len(raw)>LIMIT or blob(raw)!=row[2]:raise ValueError('Invalid Git tooling bytes.')
        result[name]=raw
    return result


def build(repository,revision,manifest,directory):
    payload={**git_files(repository,revision),**generated(manifest,revision)}
    frozen=archive_files(directory/'installation.tar.gz',RUNTIME_FILES,exact=False)
    if any(payload[name]!=raw for name,raw in frozen.items()):raise ValueError('Tool supplement changes a frozen runtime mount.')
    metadata={'format':1,'kind':'delivery-tools','maintainer_revision':revision,'candidate':identity(manifest),
        'installation':manifest['files']['installation.tar.gz'],'files':{name:{**entry(raw),**({'git_blob':blob(raw)} if name in GIT_FILES else {})} for name,raw in sorted(payload.items())}}
    with (directory/'delivery-tools.tar.gz').open('xb') as stream,gzip.GzipFile(filename='',fileobj=stream,mode='wb',mtime=0) as zipped:
        with tarfile.open(fileobj=zipped,mode='w|',format=tarfile.PAX_FORMAT) as archive:
            for name,raw in sorted(payload.items()):
                member=tarfile.TarInfo(name);member.size=len(raw);member.mode=0o644;archive.addfile(member,io.BytesIO(raw))
    (directory/'delivery-tools.json').write_text(json.dumps(metadata,sort_keys=True,indent=2)+'\n')
    (directory/'delivery-tools-source.tar.gz').write_bytes((directory/'delivery-tools.tar.gz').read_bytes())
    validate(directory,manifest)
    return metadata


def validate_payload(metadata,path,manifest=None):
    if (not isinstance(metadata,dict) or set(metadata)!={'format','kind','maintainer_revision','candidate','installation','files'}
            or type(metadata['format']) is not int or metadata['format']!=1 or metadata['kind']!='delivery-tools'
            or not isinstance(metadata['maintainer_revision'],str) or not re.fullmatch('[a-f0-9]{40}',metadata['maintainer_revision'])
            or not isinstance(metadata['files'],dict) or set(metadata['files'])!=TOOL_FILES):raise ValueError('Invalid bound operator metadata.')
    candidate=metadata['candidate']
    if not isinstance(candidate,dict) or set(candidate)!={'version','revision','platform','images','reference_images'}:raise ValueError('Invalid tooling candidate identity.')
    if manifest is not None and (candidate!=identity(manifest) or metadata['installation']!=manifest['files']['installation.tar.gz']):raise ValueError('Tooling belongs to another frozen candidate.')
    if path.is_symlink() or not path.is_file():raise ValueError('Missing or linked tooling archive.')
    payload=archive_files(path,TOOL_FILES)
    expected=generated(candidate,metadata['maintainer_revision'])
    for name,raw in payload.items():
        row={**entry(raw),**({'git_blob':blob(raw)} if name in GIT_FILES else {})}
        if metadata['files'][name]!=row or name in expected and raw!=expected[name]:raise ValueError('Tooling source/hash identity differs: '+name)
    return payload


def validate(directory,manifest):
    metadata=read_json(directory/'delivery-tools.json')
    payload=validate_payload(metadata,directory/'delivery-tools.tar.gz',manifest)
    original=directory/'installation.tar.gz'
    if original.is_symlink() or entry(original.read_bytes())!=metadata['installation']:raise ValueError('Original installation archive changed.')
    frozen=archive_files(original,RUNTIME_FILES,exact=False)
    if any(payload[name]!=raw for name,raw in frozen.items()):raise ValueError('Tooling changed frozen runtime-mounted bytes.')
    return payload


def verify_trusted_export(repository,revision,directory,manifest):
    payload=validate(directory,manifest)
    if read_json(directory/'delivery-tools.json')['maintainer_revision']!=revision or payload!={**git_files(repository,revision),**generated(manifest,revision)}:
        raise ValueError('Packaged operator differs from trusted finalizer commit.')
    return payload


def extract_trusted(repository,revision,directory,manifest,target):
    payload=verify_trusted_export(repository,revision,directory,manifest)
    target.mkdir(parents=True,exist_ok=False)
    for name,raw in payload.items():
        path=target/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    return target


def acquisition_record(directory):
    """Expected public proof; kept outside the manifest to avoid a hash cycle."""
    from release_metadata import read_manifest
    from image_identity import verify_execution_record
    manifest=read_manifest(directory/'release-manifest.json')
    records=read_manifest(directory/'execution-identities.json')
    selected=verify_execution_record(records['candidate'],manifest)
    return {'format':1,'kind':'offline-operator-acquisition',**{k:manifest[k] for k in ('version','revision','platform')},
        'release_manifest_sha256':entry((directory/'release-manifest.json').read_bytes())['sha256'],
        'tool_metadata_sha256':entry((directory/'delivery-tools.json').read_bytes())['sha256'],
        'execution_identities_sha256':entry((directory/'execution-identities.json').read_bytes())['sha256'],
        'producer_images':selected['producer_images'],'producer_reference_images':selected['producer_reference_images'],
        'observed_images':{r:v['id'] for r,v in selected['images'].items()},
        'observed_reference_images':{r:v['id'] for r,v in selected['reference_images'].items()},
        'packaged_verify':True,'packaged_load_release':True}


def validate_acquisition(directory,path):
    if read_json(path)!=acquisition_record(directory):raise ValueError('Missing or mismatched packaged installer acquisition proof.')


def qualify_acquisition(repository,revision,directory,output):
    """Exercise the actual delivered CLI on a disposable, stopped instance."""
    import os
    import sys
    import tempfile
    from release_metadata import read_manifest
    from image_identity import verify_execution_record
    manifest=read_manifest(directory/'release-manifest.json')
    with tempfile.TemporaryDirectory(prefix='ratefreak-packaged-operator-') as temporary:
        root=Path(temporary)
        package=extract_trusted(repository,revision,directory,manifest,root/'tools')
        env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','PYTHONHOME'}}
        subprocess.run([sys.executable,'-E','-s',str(package/'deploy/release/bundle.py'),'verify',str(directory)],env=env,cwd=root,check=True)
        command=[sys.executable,'-E','-s',str(package/'deploy/self-host/ratefreak.py'),'--instance-dir',str(root/'instance')]
        subprocess.run([*command,'init','--origin','https://localhost','--local-tls'],env=env,cwd=root,check=True)
        subprocess.run([*command,'load-release','--bundle',str(directory)],env=env,cwd=root,check=True)
        selected=read_manifest(root/'instance/release-selection.json')
        verify_execution_record(selected,manifest)
        record=acquisition_record(directory)
        if (selected['producer_images']!=record['producer_images'] or selected['producer_reference_images']!=record['producer_reference_images']
                or {r:v['id'] for r,v in selected['images'].items()}!=record['observed_images']
                or {r:v['id'] for r,v in selected['reference_images'].items()}!=record['observed_reference_images']):
            raise ValueError('Packaged load-release selected different execution identities.')
    with output.open('x') as stream:json.dump(record,stream,sort_keys=True,indent=2);stream.write('\n')
    validate_acquisition(directory,output)


def qualify_online_acquisition(repository,directory):
    """Run the distributed online CLI with a fresh credential-free Docker config."""
    import os
    import sys
    import tempfile
    from online import validate_online
    from release_metadata import read_manifest
    from image_identity import verify_execution_record
    document=validate_online(directory)
    manifest=read_manifest(directory/'release-manifest.json')
    revision=read_json(directory/'delivery-tools.json')['maintainer_revision']
    payload=verify_trusted_export(repository,revision,directory,manifest)
    if any((directory/name).read_bytes()!=raw for name,raw in payload.items()):raise ValueError('Distributed online operator differs from trusted export.')
    registry={r:image['manifest_digest'] for group in ('images','reference_images') for r,image in document[group].items()}
    with tempfile.TemporaryDirectory(prefix='ratefreak-online-operator-') as temporary:
        root=Path(temporary);config=root/'docker';config.mkdir()
        env={k:v for k,v in os.environ.items() if k not in {'PYTHONPATH','PYTHONHOME','DOCKER_CONFIG','DOCKER_AUTH_CONFIG','REGISTRY_AUTH_FILE'}}
        env['DOCKER_CONFIG']=str(config)
        subprocess.run([sys.executable,'-E','-s',str(directory/'deploy/release/bundle.py'),'verify-online',str(directory)],env=env,cwd=root,check=True)
        command=[sys.executable,'-E','-s',str(directory/'deploy/self-host/ratefreak.py'),'--instance-dir',str(root/'instance')]
        subprocess.run([*command,'init','--origin','https://localhost','--local-tls'],env=env,cwd=root,check=True)
        subprocess.run([*command,'pull-release','--bundle',str(directory)],env=env,cwd=root,check=True)
        selection=read_manifest(root/'instance/release-selection.json');verify_execution_record(selection,manifest,registry_digests=registry)
    return {'format':1,'kind':'online-operator-acquisition','version':manifest['version'],'revision':manifest['revision'],
        'release_manifest_sha256':entry((directory/'release-manifest.json').read_bytes())['sha256'],
        'tool_metadata_sha256':entry((directory/'delivery-tools.json').read_bytes())['sha256'],
        'anonymous':True,'packaged_verify_online':True,'packaged_pull_release':True,
        'producer_images':selection['producer_images'],'producer_reference_images':selection['producer_reference_images'],
        'observed_images':{r:v['id'] for r,v in selection['images'].items()},
        'observed_reference_images':{r:v['id'] for r,v in selection['reference_images'].items()},'registry_digests':registry}

# Online-native exports contain no installation archive loader or manifest verifier.
ONLINE_FILES = TOOL_FILES - {
    'deploy/self-host/release_bundle.py', 'deploy/self-host/release_manifest.py',
    'deploy/release/distribution.py', 'deploy/release/registry.py',
} | {'deploy/self-host/release_metadata.py'}


def online_export(payload, candidate, maintainer_revision):
    """Bind an already authenticated source export without requiring an image tar."""
    files = {name: payload[name] for name in ONLINE_FILES if name in payload}
    files.update(generated(candidate, maintainer_revision))
    if set(files) != ONLINE_FILES:
        raise ValueError('Incomplete online operator export.')
    metadata = {'format': 2, 'kind': 'delivery-tools',
        'maintainer_revision': maintainer_revision, 'candidate': identity(candidate),
        'files': {name: {**entry(raw), **({'git_blob': blob(raw)} if name not in GENERATED else {})}
                  for name, raw in sorted(files.items())},
        'runtime_files': {name: entry(files[name]) for name in sorted(RUNTIME_FILES)}}
    return metadata, files


def validate_online_export(metadata, directory, candidate):
    if (not isinstance(metadata, dict)
            or set(metadata) != {'format', 'kind', 'maintainer_revision', 'candidate', 'files', 'runtime_files'}
            or type(metadata.get('format')) is not int or metadata['format'] != 2
            or metadata.get('kind') != 'delivery-tools'
            or not isinstance(metadata.get('maintainer_revision'), str)
            or not re.fullmatch('[a-f0-9]{40}', metadata['maintainer_revision'])
            or metadata.get('candidate') != identity(candidate)
            or not isinstance(metadata.get('files'), dict)
            or set(metadata['files']) != ONLINE_FILES
            or not isinstance(metadata.get('runtime_files'), dict)
            or set(metadata['runtime_files']) != RUNTIME_FILES):
        raise ValueError('Invalid online operator identity.')
    expected = generated(candidate, metadata['maintainer_revision'])
    for name, row in metadata['files'].items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
            raise ValueError('Missing or oversized online tool.')
        raw = path.read_bytes()
        if row != {**entry(raw), **({'git_blob': blob(raw)} if name not in GENERATED else {})}:
            raise ValueError('Online operator source/hash differs: ' + name)
        if name in expected and raw != expected[name]:
            raise ValueError('Online operator release identity differs.')
        if name in RUNTIME_FILES and metadata['runtime_files'][name] != entry(raw):
            raise ValueError('Online runtime mount changed.')
    return metadata


def deterministic_source(payload):
    stream=io.BytesIO()
    with gzip.GzipFile(filename='', fileobj=stream, mode='wb', mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode='w|', format=tarfile.PAX_FORMAT) as archive:
            for name,raw in sorted(payload.items()):
                member=tarfile.TarInfo(name);member.size=len(raw);member.mode=0o644
                archive.addfile(member,io.BytesIO(raw))
    return stream.getvalue()


def build_online_tools(repository, revision, candidate, frozen_runtime_files, output):
    """Explicit source preparation from exact Git bytes and qualified runtime hashes.

    frozen_runtime_files must come from authenticated original qualification.
    No image archive, source pack or Docker process is used.
    """
    payload=git_files(repository,revision,names=ONLINE_FILES-GENERATED)
    payload.update(generated(candidate,revision))
    if (not isinstance(frozen_runtime_files,dict) or set(frozen_runtime_files)!=RUNTIME_FILES
            or any(entry(payload[name])!=row for name,row in frozen_runtime_files.items())):
        raise ValueError('Online operator changes frozen runtime bytes; new image qualification is required.')
    metadata,payload=online_export(payload,candidate,revision)
    output=Path(output);source=output.parent/'delivery-tools-source.tar.gz'
    if output.exists() or output.is_symlink() or source.exists() or source.is_symlink():
        raise FileExistsError('Online source/operator output already exists.')
    output.mkdir(parents=True,exist_ok=False)
    for name,raw in payload.items():
        path=output/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    (output/'delivery-tools.json').write_text(json.dumps(metadata,sort_keys=True,indent=2)+'\n')
    with source.open('xb') as stream:stream.write(deterministic_source(payload))
    validate_online_export(metadata,output,candidate)
    return metadata
