#!/usr/bin/env python3
"""Prepare exact release candidates; never publish, push or modify an instance."""
import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import secrets
import os
import tempfile
import tarfile
from versioning import read_identity, git
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))
from release_metadata import regular_file, read_manifest
from image_transport import validate_bundle

SERVICES=('api','web','tools')
REFERENCE_SERVICES=('postgres','caddy')
SOURCE_SCOPES={'api':{'os','dotnet','nuget','runtime'},'web':{'os','node','npm','native','runtime'},'tools':{'os','dotnet','nuget','postgres','runtime'}}

def new_output(path):path.mkdir(parents=True,exist_ok=False)

def safe_source(name):
    path=PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name:return False
    private={'.git','.local','.aws','.codex','.agents','node_modules','obj','bin','TestResults','secrets','uploads','exports','keys'}
    if any(part in private for part in path.parts):return False
    leaf=path.name.lower()
    if ('.env' in leaf and not leaf.endswith('.example')) or leaf in {'secrets.json','appsettings.local.json','appsettings.development.json'}:return False
    return not any(leaf.endswith(suffix) for suffix in ('.dump','.bak','.pem','.key','.pfx','.log','.trx','.pid'))

def export_context(repository,revision,context):
    if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('Build context requires one full immutable source revision.')
    context.mkdir(parents=True,exist_ok=False)
    with tempfile.TemporaryFile() as raw:
        subprocess.run(['git','-C',str(repository),'archive','--format=tar',revision],stdout=raw,check=True)
        raw.seek(0)
        with tarfile.open(fileobj=raw) as archive:
            for member in archive.getmembers():
                if not(member.isfile() or member.isdir()) or not safe_source(member.name.rstrip('/')):
                    raise ValueError('Unsafe tracked build input.')
            archive.extractall(context,filter='data')


def source_archive(repository,output):
    entries=subprocess.check_output(['git','-C',str(repository),'ls-tree','-rz','HEAD']).split(b'\0')
    for entry in entries:
        if not entry:continue
        metadata,name=entry.split(b'\t',1);mode=metadata.split()[0]
        if mode not in (b'100644',b'100755') or not safe_source(name.decode()):raise ValueError('Unsafe tracked source file; inspect before distribution.')
    # Repack committed bytes and one explicit generated provenance file; no local data.
    revision=git(repository,'rev-parse','HEAD')
    with tempfile.TemporaryFile() as raw:
        subprocess.run(['git','-C',str(repository),'archive','--format=tar','HEAD'],stdout=raw,check=True);raw.seek(0)
        with output.open('xb') as target:
            with gzip.GzipFile(filename='',mode='wb',fileobj=target,mtime=0) as zipped:
                with tarfile.open(fileobj=zipped,mode='w|') as archive,tarfile.open(fileobj=raw) as original:
                    for member in original:
                        if member.name=='SOURCE_REVISION':raise ValueError('Generated source revision must not be tracked.')
                        archive.addfile(member,original.extractfile(member) if member.isfile() else None)
                    data=(revision+'\n').encode();member=tarfile.TarInfo('SOURCE_REVISION');member.size=len(data);member.mode=0o644
                    archive.addfile(member,io.BytesIO(data))


def validate_notes(path,version):
    if path.is_symlink() or path.stat().st_size>256*1024:raise ValueError('Unsafe release notes.')
    text=path.read_text()
    if version not in text or any(not re.search(r'^## '+heading+r'\b',text,re.M|re.I) for heading in ('Changes','Upgrade','Migrations','Recovery','Known issues')) or 'TBD' in text or 'TODO' in text:
        raise ValueError('Release notes require version, changes, upgrade, migrations, recovery and known issues.')

def source_evidence(directory,images,output,inventory=None,reference_inventory=None):
    """Validate image-bound reviewed source coverage; never infer legal clearance."""
    from source_inventory import validate_coverage,validate_native
    if inventory is None:raise ValueError('Actual shipped component inventory is required.')
    coverage=read_manifest(directory/'coverage.json')
    validate_coverage(coverage,inventory)
    if coverage.get('format')!=1 or set(coverage.get('images',{}))!=set(SERVICES):raise ValueError('Incomplete image source coverage.')
    copied={}
    for name,image_id in images.items():
        entry=coverage['images'][name]
        if entry.get('image_id')!=image_id or set(entry.get('scopes',[]))!=SOURCE_SCOPES[name] or not entry.get('review_record') or not entry.get('files') or entry['review_record'] not in entry['files']:
            raise ValueError('Missing image-bound source-delivery review.')
        for filename,expected in entry['files'].items():
            source=regular_file(directory,filename)
            with source.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
            if not re.fullmatch('[a-f0-9]{64}',str(expected)) or digest!=expected:raise ValueError('Source material checksum mismatch.')
            if filename=='coverage.json':raise ValueError('Reserved source artifact name.')
            if filename in copied and copied[filename]!=digest:raise ValueError('Conflicting source material.')
            copied[filename]=digest
    output.mkdir(exist_ok=False)
    for filename in sorted(copied):shutil.copyfile(directory/filename,output/filename)
    shutil.copyfile(directory/'coverage.json',output/'coverage.json')
    if reference_inventory is not None:
        from reference_sources import copy_evidence
        copy_evidence(directory,reference_inventory,output)
    # Native sidecars, when present, must also validate their internal inventory.
    from_path=Path(__file__).resolve().parents[1]/'compliance'
    sys.path.insert(0,str(from_path))
    from source_bundle import verify
    native=coverage['images']['web'].get('native_sidecar')
    if native not in coverage['images']['web']['files']:
        raise ValueError('Missing image-bound web native source sidecar.')
    manifest=verify(output/native)
    validate_native(manifest,inventory)
    return coverage

def run(command,cwd=None,output=None):
    if output is None:return subprocess.check_output(command,cwd=cwd,text=True).strip()
    with output.open('wb') as stream:subprocess.run(command,cwd=cwd,stdout=stream,check=True)

def file_entry(path):
    with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'sha256':digest,'bytes':path.stat().st_size}

def save_image(image,path):
    with path.open('xb') as target:
        with gzip.GzipFile(filename='',fileobj=target,mode='wb',mtime=0) as zipped:
            process=subprocess.Popen(['docker','image','save',image],stdout=subprocess.PIPE)
            try:
                shutil.copyfileobj(process.stdout,zipped)
                if process.wait()!=0:raise ValueError('Image archive failed.')
            finally:process.stdout.close()


def freeze_directory(output,name):
    directory=output/name
    def portable(member):
        if not(member.isfile() or member.isdir()):raise ValueError('Evidence archives cannot contain links or special files.')
        member.uid=member.gid=0;member.uname=member.gname='';member.mtime=0;member.pax_headers={}
        member.mode=0o755 if member.isdir() else 0o644
        return member
    with tarfile.open(output/(name+'.tar.gz'),'w:gz') as archive:archive.add(directory,arcname=name,filter=portable)
    shutil.rmtree(directory)

def inventory(output):
    return {path.name:file_entry(path) for path in sorted(output.iterdir()) if path.is_file() and path.name not in {'candidate-manifest.json','release-manifest.json'}}


def copy_snapshot(source,destination):
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink() or not destination.is_file() or source.read_bytes()!=destination.read_bytes():
            raise ValueError('Conflicting reserved source inventory snapshot: '+destination.name)
    else:shutil.copyfile(source,destination)


def require_unused_image_tag(image):
    existing=subprocess.run(['docker','image','ls','--no-trunc','--quiet','--filter','reference='+image],text=True,capture_output=True)
    if existing.returncode!=0:
        raise ValueError('Unable to verify unused candidate image tag; Docker image listing failed: '+image)
    if existing.stdout.strip():
        raise ValueError('Refusing to replace an existing immutable candidate image tag; explicitly preserve and retire the prior unpublished local candidate first: '+image)


def build_command(context,name,image,identity,builder=None):
    command=['docker','buildx','build','--load','--platform','linux/amd64','--pull','--no-cache']
    if builder is not None:command.extend(['--builder',builder])
    return [*command,'--build-arg','RATEFREAK_VERSION='+identity['version'],'--build-arg','RATEFREAK_REVISION='+identity['revision'],'--build-arg','RATEFREAK_OFFICIAL=true','-f',str(context/'deploy/self-host'/f'{name}.Dockerfile'),'-t',image,str(context)]


def prepare(repository,tag,output,*,capacity=None,builder=None,scratch=None):
    if os.environ.get('GITHUB_ACTIONS')=='true' and capacity is None:
        raise ValueError('Hosted releases require a measured capacity profile.')
    if os.environ.get('GITHUB_ACTIONS')=='true' and builder is None:
        raise ValueError('Hosted builds require a disposable builder.')
    if capacity is not None:capacity.check('build',output.parent)
    identity=read_identity(repository,tag)
    if output.exists() or output.is_symlink():raise FileExistsError('Candidate output already exists; never replace retained artifacts.')
    for name in (*SERVICES,*REFERENCE_SERVICES):
        require_unused_image_tag('ratefreak-'+name+':'+identity['version'].replace('+','_'))
    new_output(output)
    notes=repository/'docs/releases'/f'{identity["version"]}.md';validate_notes(notes,identity['version'])
    reports=output/'reports'
    with tempfile.TemporaryDirectory(prefix='ratefreak-private-verification-',dir=scratch) as temporary:
        verifier=Path(__file__).resolve().with_name('verify.py')
        run([sys.executable,str(verifier),'--repository',str(repository),'--report-directory',str(Path(temporary)/'raw'),'--public-report-directory',str(reports),'--tag',tag],repository)
    images={};reference_images={}
    manifest={'format':2,**identity,'stage':'review','platform':'linux/amd64','images':{},'reference_images':{},'files':{}}
    migrations=sorted((repository/'src/RateFreak.Infrastructure/Persistence/Migrations').glob('[0-9]*.cs'))
    manifest['migration']=next(p.stem for p in reversed(migrations) if not p.name.endswith('.Designer.cs'))
    with tempfile.TemporaryDirectory(prefix='ratefreak-tagged-build-',dir=scratch) as temporary:
        context=Path(temporary)/'source';export_context(repository,identity['revision'],context)
        (context/'.build-identity.json').write_text(json.dumps(identity)+'\n')
        for name in (*SERVICES,*REFERENCE_SERVICES):
            image='ratefreak-'+name+':'+identity['version'].replace('+','_')
            require_unused_image_tag(image)
            command=build_command(context,name,image,identity,builder)
            run(command,context);metadata=json.loads(run(['docker','image','inspect',image]))[0]
            selected=images if name in SERVICES else reference_images
            selected[name]=metadata['Id']
            manifest['images' if name in SERVICES else 'reference_images'][name]={'tag':image,'id':metadata['Id'],'file':name+'.tar.gz'}
            save_image(image,output/(name+'.tar.gz'))
            if name in REFERENCE_SERVICES:
                continue
            container=run(['docker','create',image])
            try:
                location='/app/public/notices' if name=='web' else '/app/notices'
                run(['docker','cp',container+':'+location,str(output/(name+'-notices'))])
            finally:run(['docker','rm',container])
            freeze_directory(output,name+'-notices')
    from source_inventory import collect
    profile=json.loads((repository/'deploy/compliance/native/source-bundle.lock.json').read_text())
    (output/'source-inventory.json').write_text(json.dumps(collect(output,images,profile),sort_keys=True,indent=2)+'\n')
    (output/'built-images.json').write_text(json.dumps(images,indent=2)+'\n')
    from reference_inventory import collect as collect_references
    (output/'reference-inventory.json').write_text(json.dumps(collect_references(output,reference_images),sort_keys=True,indent=2)+'\n')
    (output/'built-reference-images.json').write_text(json.dumps(reference_images,sort_keys=True,indent=2)+'\n')
    source_archive(repository,output/'installation.tar.gz');shutil.copyfile(notes,output/'RELEASE-NOTES.md')
    freeze_directory(output,'reports')
    manifest['files']=inventory(output)
    (output/'candidate-manifest.json').write_text(json.dumps(manifest,sort_keys=True,indent=2)+'\n')
    validate_bundle(output,'candidate-manifest.json')
    return manifest

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--tag',required=True);parser.add_argument('--output',required=True,type=Path);parser.add_argument('--storage-profile',type=Path);parser.add_argument('--storage-receipt',type=Path);args=parser.parse_args()
    try:
        from runner_storage import CapacityPolicy,disposable_builder
        from contextlib import nullcontext
        if bool(args.storage_profile)!=bool(args.storage_receipt):raise ValueError('Both storage profile and receipt are required.')
        capacity=CapacityPolicy(args.storage_profile,args.storage_receipt) if args.storage_profile else None
        if os.environ.get('GITHUB_ACTIONS')=='true' and capacity is None:raise ValueError('Hosted releases require a measured capacity profile.')
        if capacity is not None:capacity.check('build',args.output.resolve().parent)
        with disposable_builder() if capacity is not None else nullcontext((None,None)) as (builder,scratch):
            prepare(Path(__file__).resolve().parents[2],args.tag,args.output.resolve(),capacity=capacity,builder=builder,scratch=scratch)
    except (ValueError,OSError,subprocess.CalledProcessError) as error:parser.exit(1,str(error)+'\n')
