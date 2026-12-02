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
from release_bundle import validate_bundle, load_bundle

SERVICES=('api','web','tools')
REFERENCE_SERVICES=('postgres','caddy')
PUBLISHED_010_MANIFEST_SHA256='a111f38944c21395bb3d7fd8303457aa066b276e3f853b9374f9d98ac58a1463'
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

def baseline_selection(repository,identity,bundle=None):
    if bundle is None:
        raise ValueError('Five-image successor acceptance requires the preceding published stable --baseline-bundle.')
    if identity['version'].split('-')[0].split('+')[0]=='0.1.1' and file_entry(regular_file(bundle,'release-manifest.json'))['sha256']!=PUBLISHED_010_MANIFEST_SHA256:
        raise ValueError('The 0.1.1 baseline must match the exact published 0.1.0 manifest and complete sources.')
    manifest=validate_bundle(bundle)
    if identity['version'].split('-')[0].split('+')[0]=='0.1.1' and manifest['version']!='0.1.0':
        raise ValueError('The 0.1.1 upgrade baseline must be the published 0.1.0 release.')
    if set(manifest.get('reference_images',{}))!={'postgres','caddy'}:
        raise ValueError('Published upgrade baseline requires five exact image IDs.')
    def inspect(tag):
        result=subprocess.run(['docker','image','inspect',tag],text=True,capture_output=True)
        return json.loads(result.stdout)[0] if result.returncode==0 else None
    selected=load_bundle(bundle,inspect,lambda path:run(['docker','image','load','--input',str(path)]))
    return {'version':manifest['version'],'revision':manifest['revision'],
        'images':{name:entry['id'] for name,entry in manifest['images'].items()},
        'reference_images':{name:entry['id'] for name,entry in manifest['reference_images'].items()},
        **({'execution_selection':selected} if isinstance(selected,dict) and selected.get('identity_bindings') else {})}


def baseline_images(repository,identity,bundle=None):
    if bundle is not None:
        manifest=validate_bundle(bundle)
        def inspect(tag):
            result=subprocess.run(['docker','image','inspect',tag],text=True,capture_output=True)
            return json.loads(result.stdout)[0] if result.returncode==0 else None
        load_bundle(bundle,inspect,lambda path:run(['docker','image','load','--input',str(path)]))
        return {name:entry['id'] for name,entry in manifest['images'].items()}
    if identity['version'].split('-')[0].split('+')[0]!='0.1.0':
        raise ValueError('Successor releases require the preceding published stable --baseline-bundle.')
    revision=git(repository,'rev-parse','9cc808aa86d6510802d9189d34df5e9bffe2d0b8^{commit}');images={}
    with tempfile.TemporaryDirectory(prefix='ratefreak-upgrade-baseline-') as temporary:
        context=Path(temporary)/'source';export_context(repository,revision,context)
        for name in SERVICES:
            tag='ratefreak-'+name+':baseline-'+revision[:12]
            run(['docker','build','--platform','linux/amd64','-f',str(context/'deploy/self-host'/f'{name}.Dockerfile'),'-t',tag,str(context)],context)
            images[name]=json.loads(run(['docker','image','inspect',tag]))[0]['Id']
    return images



def copy_snapshot(source,destination):
    if destination.exists() or destination.is_symlink():
        if destination.is_symlink() or not destination.is_file() or source.read_bytes()!=destination.read_bytes():
            raise ValueError('Conflicting reserved source inventory snapshot: '+destination.name)
    else:shutil.copyfile(source,destination)


def resume_candidate(output,identity,compliance,baseline_bundle=None,*,capacity=None,tooling_repository=None):
    if capacity is not None:capacity.check("finalization",output.parent)
    candidate=read_manifest(output/'candidate-manifest.json')
    if candidate.get('version')!=identity['version'] or candidate.get('revision')!=identity['revision']:
        raise ValueError('Candidate differs from the selected tagged source.')
    candidate=validate_bundle(output,'candidate-manifest.json')
    from delivery_tools import modern
    if modern(candidate) and tooling_repository is None:raise ValueError('Modern finalization requires the trusted tooling checkout.')
    if (output/'release').exists() or (output/'release').is_symlink():raise FileExistsError('Final release artifacts already exist; never replace accepted bytes.')
    if (output/'downloads').exists() or (output/'downloads').is_symlink():
        # Recover only the completed transaction stranded between the two atomic renames.
        from distribution import validate_publication
        matches=[]
        for path in sorted(output.glob('.finalization-*')):
            if path.is_symlink() or not (path/'release-manifest.json').is_file():continue
            try:
                final=read_manifest(path/'release-manifest.json')
                if final.get('version')!=identity['version'] or final.get('revision')!=identity['revision']:continue
                if any(final.get(key)!=candidate.get(key) for key in ('images','reference_images','migration','format')) or any(final.get('files',{}).get(name)!=row for name,row in candidate['files'].items()):continue
                validate_publication(path,output/'downloads')
            except (ValueError,OSError,tarfile.TarError):continue
            matches.append((path,final))
        if not matches:raise ValueError('No validated interrupted finalization matches retained downloads and candidate.')
        # Every match has byte-identical manifest closure, verified against the same outer tar.
        staging,final=matches[0]
        staging.rename(output/'release')
        return final
    # Load the exact reviewed archives, never rebuild while resolving source evidence.
    def inspect(tag):
        result=subprocess.run(['docker','image','inspect',tag],text=True,capture_output=True)
        return json.loads(result.stdout)[0] if result.returncode==0 else None
    candidate_selection=load_bundle(output,inspect,lambda path:run(['docker','image','load','--input',str(path)]),'candidate-manifest.json')
    staging=output/('.finalization-'+secrets.token_hex(8));staging.mkdir()
    for name in candidate['files']:shutil.copyfile(output/name,staging/name)
    images={name:entry['id'] for name,entry in candidate['images'].items()}
    reference_images={name:entry['id'] for name,entry in candidate.get('reference_images',{}).items()}
    if reference_images:
        source_evidence(compliance,images,staging/'sources',read_manifest(output/'source-inventory.json'),reference_inventory=read_manifest(output/'reference-inventory.json'))
    else:
        source_evidence(compliance,images,staging/'sources',read_manifest(output/'source-inventory.json'))
    tool_args=[]
    if tooling_repository is not None:
        from delivery_tools import build,extract_trusted
        tooling_revision=subprocess.check_output(['git','-C',str(tooling_repository),'rev-parse','HEAD'],text=True).strip()
        build(tooling_repository,tooling_revision,candidate,staging)
        operator_directory=extract_trusted(tooling_repository,tooling_revision,staging,candidate,staging/'qualified-operator')
        tool_args=['--operator-directory',str(operator_directory),'--operator-metadata-json',str(staging/'delivery-tools.json')]
        for name in ('delivery-tools-source.tar.gz','delivery-tools.json'):
            copy_snapshot(staging/name,staging/'sources'/name)
        (staging/'delivery-tools-source.tar.gz').unlink()
    if candidate['format']==2:
        from distribution import package_sources
        for name in ('source-inventory.json','reference-inventory.json'):
            copy_snapshot(staging/name,staging/'sources'/name)
        delivery=staging/'source-delivery'
        index=package_sources(staging/'sources',delivery,candidate,images,reference_images)
        for name in ('sources-manifest.json',*index['files']):shutil.move(delivery/name,staging/name)
        delivery.rmdir();shutil.rmtree(staging/'sources')
        if capacity is not None:capacity.check('baseline',output.parent)
        selected_baseline=baseline_selection(Path(__file__).resolve().parents[2],identity,baseline_bundle)
        baseline=selected_baseline['images']
        (staging/'baseline-reference-images.json').write_text(json.dumps(selected_baseline['reference_images'],sort_keys=True)+'\n')
        (staging/'baseline-identity.json').write_text(json.dumps({k:selected_baseline[k] for k in ('version','revision')},sort_keys=True)+'\n')
    else:
        freeze_directory(staging,'sources')
        if capacity is not None:capacity.check('baseline',output.parent)
        baseline=baseline_images(Path(__file__).resolve().parents[2],identity,baseline_bundle)
    baseline_file=staging/'baseline-images.json';baseline_file.write_text(json.dumps(baseline,sort_keys=True)+'\n')
    images_file=staging/'built-images.json'
    root=Path(__file__).resolve().parents[2]
    execution_args=[]
    if candidate['format']==2 and isinstance(candidate_selection,dict) and candidate_selection.get('identity_bindings') and selected_baseline.get('execution_selection'):
        execution_path=staging/'execution-identities.json'
        execution_path.write_text(json.dumps({'format':1,'candidate':candidate_selection,'baseline':selected_baseline['execution_selection']},sort_keys=True)+'\n')
        execution_args=['--execution-identities-json',str(execution_path)]
    reference_args=['--reference-images-json',str(staging/'built-reference-images.json')] if reference_images else []
    run([sys.executable,str(root/'deploy/release/acceptance.py'),'--confirm-disposable','--report-directory',str(staging/'fresh-acceptance'),'--images-json',str(images_file),*reference_args,*execution_args,*tool_args],root)
    freeze_directory(staging,'fresh-acceptance')
    baseline_args=['--baseline-reference-images-json',str(staging/'baseline-reference-images.json'),'--baseline-identity-json',str(staging/'baseline-identity.json')] if candidate['format']==2 else (['--legacy-three-image-baseline'] if reference_images else [])
    run([sys.executable,str(root/'deploy/release/acceptance.py'),'--confirm-disposable','--report-directory',str(staging/'acceptance'),'--images-json',str(images_file),'--baseline-images-json',str(baseline_file),*reference_args,*baseline_args,*execution_args,*tool_args],root)
    freeze_directory(staging,'acceptance')
    if tooling_repository is not None:shutil.rmtree(staging/'qualified-operator')
    files=inventory(staging)
    if candidate['format']==2:
        files={name:row for name,row in files.items() if name not in index['files']}
    final={**candidate,'stage':'verified','files':files}
    (staging/'release-manifest.json').write_text(json.dumps(final,sort_keys=True,indent=2)+'\n')
    from source_delivery import validate_release
    validate_release(staging)
    acquisition_receipt=None
    if tooling_repository is not None:
        from delivery_tools import qualify_acquisition
        acquisition_receipt=output/('operator-acquisition-'+staging.name.removeprefix('.finalization-')+'.json')
        qualify_acquisition(tooling_repository,tooling_revision,staging,acquisition_receipt)
    if candidate['format']==2:
        from distribution import prepare_downloads
        downloads=output/('.downloads-'+secrets.token_hex(8))
        prepare_downloads(staging,downloads,acquisition_receipt=acquisition_receipt)
        if acquisition_receipt is not None:acquisition_receipt.unlink()
        downloads.rename(output/'downloads')
    staging.rename(output/'release')
    return final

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


def prepare(repository,tag,output,compliance=None,resume=False,baseline_bundle=None,*,capacity=None,builder=None,scratch=None):
    if os.environ.get('GITHUB_ACTIONS')=='true' and capacity is None:
        raise ValueError('Hosted releases require a measured capacity profile.')
    if not resume and os.environ.get('GITHUB_ACTIONS')=='true' and builder is None:
        raise ValueError('Hosted builds require a disposable builder.')
    if capacity is not None:capacity.check('finalization' if resume else 'build',output.parent)
    identity=read_identity(repository,tag)
    if resume:
        if compliance is None:raise ValueError('Finalization requires reviewed image-bound source materials.')
        return resume_candidate(output,identity,compliance,baseline_bundle,capacity=capacity,tooling_repository=Path(__file__).resolve().parents[2])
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
    if compliance is None or not (compliance/'coverage.json').exists():
        raise ValueError('Incomplete candidate: review the retained exact image archives and provide image-bound source materials, then rerun with --resume. No installable release manifest was produced.')
    return resume_candidate(output,identity,compliance,baseline_bundle,capacity=capacity,tooling_repository=Path(__file__).resolve().parents[2])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--tag',required=True);parser.add_argument('--output',required=True,type=Path);parser.add_argument('--compliance',type=Path);parser.add_argument('--resume',action='store_true');parser.add_argument('--storage-profile',type=Path);parser.add_argument('--storage-receipt',type=Path);parser.add_argument('--baseline-bundle',type=Path,default=Path(os.environ['RATEFREAK_BASELINE_BUNDLE']) if os.environ.get('RATEFREAK_BASELINE_BUNDLE') else None);args=parser.parse_args()
    try:
        from runner_storage import CapacityPolicy,disposable_builder
        from contextlib import nullcontext
        if bool(args.storage_profile)!=bool(args.storage_receipt):raise ValueError('Both storage profile and receipt are required.')
        capacity=CapacityPolicy(args.storage_profile,args.storage_receipt) if args.storage_profile else None
        if os.environ.get('GITHUB_ACTIONS')=='true' and capacity is None:raise ValueError('Hosted releases require a measured capacity profile.')
        if capacity is not None:capacity.check('finalization' if args.resume else 'build',args.output.resolve().parent)
        with disposable_builder() if capacity is not None and not args.resume else nullcontext((None,None)) as (builder,scratch):
            prepare(Path(__file__).resolve().parents[2],args.tag,args.output.resolve(),args.compliance,args.resume,args.baseline_bundle,capacity=capacity,builder=builder,scratch=scratch)
    except (ValueError,OSError,subprocess.CalledProcessError) as error:parser.exit(1,str(error)+'\n')
