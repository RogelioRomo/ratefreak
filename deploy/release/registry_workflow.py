#!/usr/bin/env python3
"""Trusted-main orchestration for owner-approved, zero-overage GHCR delivery."""
import sys
sys.dont_write_bytecode=True
import argparse
from contextlib import contextmanager
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import tarfile
import tempfile
import time
import urllib.request
import zipfile
from distribution import file_entry, installation_name, prepare_online_downloads, validate_online_publication, validate_publication
from ghcr import GhcrStore, CredentialSafeRedirect, remote_image, open_request
from online import package_online,validate_online
from prepare import prepare,resume_candidate,safe_source
from registry import publish_candidate,validate_inspected_identity,_config_identity,_object
from release_metadata import read_manifest
from release_bundle import load_bundle, validate_bundle
from runner_storage import CapacityPolicy,disposable_builder,cleanup_owned_resources,OWNER_PATTERN
from staging import stage_directory,restore_directory
from versioning import git,validate_version
from workflow_checks import validate_registry_dispatch,validate_staged_run

REVIEW_REPOSITORY='ghcr.io/rogelioromo/ratefreak-review'


class GitHub:
    def __init__(self,token):
        self.token=token;self.opener=urllib.request.build_opener(CredentialSafeRedirect())
    def request(self,path,accept='application/vnd.github+json'):
        if path not in {'/repos/RogelioRomo/ratefreak','/users/RogelioRomo'} and not path.startswith('/repos/RogelioRomo/ratefreak/'):raise ValueError('Unexpected GitHub API path.')
        return open_request(self.opener,urllib.request.Request('https://api.github.com'+path,headers={'Accept':accept,'Authorization':'Bearer '+self.token,'User-Agent':'RateFreak-release-delivery'}),timeout=120)
    def get(self,path):
        with self.request(path) as response:raw=response.read(4*1024*1024+1)
        if len(raw)>4*1024*1024:raise ValueError('Oversized GitHub API response.')
        value=json.loads(raw)
        if not isinstance(value,dict):raise ValueError('Unexpected GitHub API response.')
        return value
    def draft_release(self,version):
        validate_version(version)
        for page in range(1,11):
            with self.request('/repos/RogelioRomo/ratefreak/releases?per_page=100&page='+str(page)) as response:
                raw=response.read(4*1024*1024+1)
            if len(raw)>4*1024*1024:raise ValueError('Oversized GitHub release listing.')
            rows=json.loads(raw)
            if not isinstance(rows,list) or len(rows)>100 or any(not isinstance(row,dict) for row in rows):
                raise ValueError('Invalid GitHub release listing.')
            matches=[row for row in rows if row.get('tag_name')=='v'+version and row.get('draft') is True]
            if len(matches)>1:raise ValueError('Ambiguous version draft.')
            if matches:return matches[0]
            if len(rows)<100:break
        raise ValueError('Matching unpublished version draft was not found.')

    def producer_receipt(self,proof):
        name='delivery-receipt-'+proof['run_id']+'-'+proof['run_attempt']
        listing=self.get('/repos/RogelioRomo/ratefreak/actions/artifacts?name='+name+'&per_page=2')
        artifacts=listing.get('artifacts')
        if listing.get('total_count')!=1 or not isinstance(artifacts,list) or len(artifacts)!=1:raise ValueError('A unique unexpired producer receipt is required.')
        artifact=artifacts[0];run=artifact.get('workflow_run',{})
        if (artifact.get('name')!=name or artifact.get('expired') is not False
                or type(artifact.get('id')) is not int or artifact['id']<=0
                or type(artifact.get('size_in_bytes')) is not int or not 0<artifact['size_in_bytes']<=65536
                or str(run.get('id'))!=proof['run_id'] or run.get('head_sha')!=proof['workflow_revision']
                or str(run.get('repository_id'))!=proof['repository_id'] or str(run.get('head_repository_id'))!=proof['repository_id']
                or run.get('head_branch')!='main'):
            raise ValueError('Producer receipt artifact does not match the authenticated run.')
        with self.request('/repos/RogelioRomo/ratefreak/actions/artifacts/'+str(artifact['id'])+'/zip') as response:raw=response.read(65537)
        if len(raw)>65536 or artifact.get('digest') is not None and artifact['digest']!='sha256:'+hashlib.sha256(raw).hexdigest():raise ValueError('Producer receipt archive checksum or size mismatch.')
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as archive:
                members=archive.infolist()
                if len(members)!=1 or members[0].filename!='producer-receipt.json' or members[0].file_size>4096:raise ValueError('Invalid producer receipt archive closure.')
                with archive.open(members[0]) as source:data=source.read(4097)
                if len(data)>4096:raise ValueError('Oversized producer receipt.')
        except (zipfile.BadZipFile,RuntimeError) as error:raise ValueError('Invalid producer receipt archive.') from error
        return _object(data)

    def download(self,asset,path,maximum):
        size=asset.get('size')
        if type(size) is not int or not 0<size<=maximum or type(asset.get('id')) is not int:raise ValueError('Asset exceeds measured capacity.')
        count=0
        with self.request('/repos/RogelioRomo/ratefreak/releases/assets/'+str(asset['id']),'application/octet-stream') as response,path.open('xb') as target:
            while True:
                data=response.read(min(1024*1024,size-count+1))
                if not data:break
                count+=len(data)
                if count>size:raise ValueError('Asset exceeds declared size.')
                target.write(data)
        if count!=size:raise ValueError('Incomplete release asset.')


def extract_materials(archive,output,maximum,*,root_name=None):
    """Extract only bounded regular data, never scripts for execution or links."""
    if output.exists() or output.is_symlink():raise FileExistsError('Source destination already exists.')
    with tarfile.open(archive,'r:*') as saved:
        members=[]
        for member in saved:
            members.append(member)
            if len(members)>10000:raise ValueError('Invalid source asset member count.')
        if not members:raise ValueError('Invalid source asset member count.')
        seen=set();total=0;rows=[]
        for member in members:
            name=member.name.rstrip('/')
            if name in seen or not safe_source(name) or str(PurePosixPath(name))!=name or any(p in {'.',''} for p in name.split('/')) or not(member.isfile() or member.isdir()):raise ValueError('Unsafe or duplicate source asset member.')
            seen.add(name)
            if root_name is not None:
                parts=PurePosixPath(name).parts
                if not parts or parts[0]!=root_name:raise ValueError('Unexpected installation archive root.')
                name='/'.join(parts[1:])
                if not name:
                    if not member.isdir():raise ValueError('Invalid installation root.')
                    continue
            total+=member.size
            if total>maximum:raise ValueError('Expanded source asset exceeds measured capacity.')
            rows.append((member,name))
        output.mkdir()
        try:
            for member,name in rows:
                target=output/name
                if member.isdir():target.mkdir(parents=True,exist_ok=True)
                else:
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with saved.extractfile(member) as source,target.open('xb') as destination:shutil.copyfileobj(source,destination)
        except BaseException:
            shutil.rmtree(output);raise


def validate_source_asset(asset,identity,version,owner,maximum,*,part=None):
    if (not re.fullmatch('[1-9][0-9]*',identity) or str(asset.get('id'))!=identity
            or asset.get('name')!='reviewed-source-materials-'+version+'.tar.gz'+('' if part is None else f'.part{part:03d}')
            or asset.get('uploader',{}).get('id')!=owner.get('id') or asset.get('state')!='uploaded'
            or type(asset.get('size')) is not int or not 0<asset['size']<=maximum):
        raise ValueError('Source input must be the exact bounded owner-uploaded reviewed asset.')


def source_asset_inputs(identities,checksums):
    """Bind each ordered owner-selected asset to an explicit SHA-256."""
    ids=identities.split(',');hashes=checksums.split(',')
    if (not 1<=len(ids)<=32 or len(ids)!=len(hashes) or len(ids)!=len(set(ids))
            or any(not re.fullmatch('[1-9][0-9]*',value) for value in ids)
            or any(not re.fullmatch('[a-f0-9]{64}',value) for value in hashes)):
        raise ValueError('Ordered unique source asset IDs and matching SHA-256 values are required (at most 32).')
    return list(zip(ids,hashes))


def import_source_assets(github,identities,checksums,version,owner,maximum,work):
    from source_delivery import ASSET_CAP
    selected=None
    if identities=='draft':
        count=len(checksums.split(','))
        source_asset_inputs(','.join(str(i) for i in range(1,count+1)),checksums)
        release=github.draft_release(version)
        if (release.get('draft') is not True or release.get('tag_name')!='v'+version
                or release.get('author',{}).get('id')!=owner.get('id')
                or not isinstance(release.get('assets'),list) or len(release['assets'])>10000):
            raise ValueError('Source discovery requires the exact owner-created unpublished draft for this version.')
        selected={};ids=[]
        for number in range(1,count+1):
            name='reviewed-source-materials-'+version+'.tar.gz'+('' if count==1 else f'.part{number:03d}')
            matches=[asset for asset in release['assets'] if isinstance(asset,dict) and asset.get('name')==name]
            if len(matches)!=1:raise ValueError('A unique exact source part is required in the owner draft: '+name)
            identity=str(matches[0].get('id',''));ids.append(identity);selected[identity]=matches[0]
        identities=','.join(ids)
    inputs=source_asset_inputs(identities,checksums);assets=[]
    for number,(identity,expected) in enumerate(inputs,1):
        asset=selected[identity] if selected is not None else github.get('/repos/RogelioRomo/ratefreak/releases/assets/'+identity)
        validate_source_asset(asset,identity,version,owner,min(maximum,ASSET_CAP-1),part=number if len(inputs)>1 else None)
        assets.append((asset,identity,expected))
    if sum(asset['size'] for asset,_,_ in assets)>maximum:
        raise ValueError('Combined source asset size exceeds measured capacity.')
    archive=work/'materials.tar.gz'
    # Exclusive creation protects any prior retained review input.
    with archive.open('xb') as combined:
        try:
            for number,(asset,identity,expected) in enumerate(assets,1):
                part=work/f'materials-part-{number:03d}'
                if part.exists() or part.is_symlink():raise FileExistsError('Source part already exists.')
                try:
                    github.download(asset,part,min(maximum,ASSET_CAP-1))
                    if file_entry(part)!={'bytes':asset['size'],'sha256':expected}:
                        raise ValueError('Reviewed source asset hash or size mismatch.')
                    with part.open('rb') as source:shutil.copyfileobj(source,combined)
                finally:part.unlink(missing_ok=True)
        except BaseException:
            archive.unlink(missing_ok=True);raise
    extract_materials(archive,work/'sources',maximum)
    if not (work/'sources/coverage.json').is_file() or not (work/'sources/reference-coverage.json').is_file():
        raise ValueError('Reviewed five-image source coverage is missing.')
    return [{'id':identity,'sha256':expected,'bytes':asset['size'],'name':asset['name']} for asset,identity,expected in assets]


def anonymous_acquisition(repository,directory,document,offline):
    # Exercise the delivered pull path before independent pulls populate the store.
    acquisition=None
    if 'delivery-tools.json' in offline['files']:
        from delivery_tools import qualify_online_acquisition
        acquisition=qualify_online_acquisition(repository,directory)
    from image_identity import validate_proof
    for group in ('images','reference_images'):
        for role,image in document[group].items():
            archive=read_manifest(directory/'image-archives'/(role+'.json'))
            identity=validate_proof(archive,offline,image['local_id'])
            validate_inspected_identity(identity,inspect_pull(image['repository']+'@'+image['manifest_digest']),additional_ids=[image['manifest_digest']])
    return acquisition


@contextmanager
def docker_credentials(*,anonymous=False):
    before=os.environ.get('DOCKER_CONFIG')
    with tempfile.TemporaryDirectory(prefix='ratefreak-docker-auth-') as temporary:
        os.environ['DOCKER_CONFIG']=temporary
        try:
            if not anonymous:subprocess.run(['docker','login','ghcr.io','--username',os.environ['GITHUB_ACTOR'],'--password-stdin'],input=os.environ['GITHUB_TOKEN'],text=True,check=True,stdout=subprocess.DEVNULL)
            yield
        finally:
            if before is None:os.environ.pop('DOCKER_CONFIG',None)
            else:os.environ['DOCKER_CONFIG']=before


def build_review_candidate(root,tag,output,capacity,builder,scratch):
    try:prepare(root,tag,output,capacity=capacity,builder=builder,scratch=scratch)
    except ValueError as error:
        if not str(error).startswith('Incomplete candidate: review the retained exact image archives'):raise
    return validate_bundle(output,'candidate-manifest.json')


@contextmanager
def tagged_build_source(root,tag,workflow_revision,scratch):
    """Build a reviewed ancestor tag without checking out or changing main."""
    if not isinstance(tag,str) or not tag.startswith('v') or tag!='v'+validate_version(tag[1:]):
        raise ValueError('An existing canonical version tag is required.')
    if git(root,'rev-parse','HEAD')!=workflow_revision:
        raise ValueError('Build driver is not the trusted workflow revision.')
    revision=git(root,'rev-parse','--verify','refs/tags/'+tag+'^{commit}')
    subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',revision,workflow_revision],check=True)
    changed=git(root,'diff','--name-only','-z',revision,workflow_revision,'--').split('\0')
    # This host-side archive validator is not copied by any image Dockerfile.
    # Keep the exception exact: entrypoints, Dockerfiles and other runtime inputs
    # still must match the tagged source.
    if any(name and name not in {'deploy/self-host/release_bundle.py','deploy/self-host/test_reference_selection.py'} and not name.startswith(('docs/','.github/workflows/','deploy/release/')) for name in changed):
        raise ValueError('Tagged release build inputs differ from current reviewed main; only maintainer docs/workflows/release tooling and the host archive validator/test may differ.')
    source=scratch/'tagged-source'
    if source.exists() or source.is_symlink():raise FileExistsError('Tagged build source already exists.')
    subprocess.run(['git','-C',str(root),'worktree','add','--detach',str(source),revision],check=True,stdout=subprocess.DEVNULL)
    try:
        from versioning import read_identity
        read_identity(source,tag)
        yield source
    finally:
        subprocess.run(['git','-C',str(root),'worktree','remove','--force',str(source)],check=True)


def verify_published_baseline(root,github):
    release=github.get('/repos/RogelioRomo/ratefreak/releases/latest')
    manifest=read_manifest(root/'release/release-manifest.json')
    if release.get('draft') or release.get('prerelease') or release.get('tag_name')!='v'+manifest['version']:raise ValueError('Upgrade baseline is not the preceding published stable release.')
    assets=[a for a in release.get('assets',[]) if a.get('name')=='SHA256SUMS']
    if len(assets)!=1:raise ValueError('Published baseline checksums are missing or ambiguous.')
    with tempfile.TemporaryDirectory(prefix='ratefreak-baseline-checksums-') as temporary:
        path=Path(temporary)/'SHA256SUMS';github.download(assets[0],path,4*1024*1024)
        retained=root/('combined-downloads' if (root/'combined-downloads').is_dir() else 'downloads')/'SHA256SUMS'
        if path.read_bytes()!=retained.read_bytes():raise ValueError('Retained baseline differs from published release checksums.')


def obtain_published_baseline(root,github,maximum):
    """Bootstrap the first GHCR release from existing offline assets, with no build."""
    from distribution import write_json
    release=github.get('/repos/RogelioRomo/ratefreak/releases/latest')
    tag=release.get('tag_name','')
    if release.get('draft') or release.get('prerelease') or not tag.startswith('v'):raise ValueError('Published stable baseline is required.')
    version=validate_version(tag[1:]);name='ratefreak-'+version+'-linux-amd64'
    assets=release.get('assets',[])
    selected={}
    for asset in assets:
        leaf=asset.get('name','')
        if leaf in {name+'.tar','installation.tar.gz','sources-manifest.json','SHA256SUMS','DEPENDENCY-SOURCES.md'} or re.fullmatch(r'dependency-sources-[0-9]{3}\.tar\.gz',leaf):
            if leaf in selected:raise ValueError('Duplicate published baseline asset.')
            selected[leaf]=asset
    if not {name+'.tar','SHA256SUMS','sources-manifest.json'}<=set(selected) or sum(a.get('size',maximum+1) for a in selected.values())>maximum:raise ValueError('Incomplete baseline or measured baseline capacity exceeded.')
    downloads=root/'downloads';downloads.mkdir(parents=True,exist_ok=False)
    for leaf,asset in selected.items():github.download(asset,downloads/leaf,maximum)
    checksums={}
    for line in (downloads/'SHA256SUMS').read_text().splitlines():
        match=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.+-]+)',line)
        if not match or match[2] in checksums:raise ValueError('Invalid published baseline checksums.')
        checksums[match[2]]=match[1]
    if set(checksums)!=set(selected)-{'SHA256SUMS'}:raise ValueError('Published baseline checksum closure differs.')
    for leaf,digest in checksums.items():
        if file_entry(downloads/leaf)['sha256']!=digest:raise ValueError('Published baseline asset checksum differs.')
    target=root/'release';extract_materials(downloads/(name+'.tar'),target,maximum,root_name=name)
    for leaf in ['sources-manifest.json','installation.tar.gz',*[n for n in selected if n.startswith('dependency-sources-')]]:
        source=downloads/leaf;destination=target/leaf
        if destination.exists():
            if file_entry(destination)!=file_entry(source):raise ValueError('Published baseline source/index disagreement.')
        else:shutil.copyfile(source,destination)
    write_json(downloads/'publication-files.json',{'format':1,'files':{leaf:file_entry(downloads/leaf) for leaf in sorted(selected)}})
    validate_publication(target,downloads)
    return target


class DockerPublisher:
    def __init__(self,receipt):self.receipt=receipt
    def inspect(self,role,tag):
        store=GhcrStore('ghcr.io/rogelioromo/ratefreak-'+role,username=os.environ['GITHUB_ACTOR'],password=os.environ['GITHUB_TOKEN'])
        return remote_image(store,tag,inspect_pull)
    def load(self,directory):
        def inspected(reference):
            result=subprocess.run(['docker','image','inspect',reference],text=True,capture_output=True)
            return json.loads(result.stdout)[0] if result.returncode==0 else None
        load_bundle(directory,inspected,lambda path:subprocess.run(['docker','image','load','--input',str(path)],check=True,stdout=subprocess.DEVNULL))
    def push(self,role,image,target):
        subprocess.run(['docker','image','tag',image,target],check=True)
        command=['docker','image','push',target]
        for attempt in range(1,4):
            # Keep push output on disk, retaining only a bounded diagnostic tail.
            with tempfile.TemporaryFile() as log:
                result=subprocess.run(command,stdout=log,stderr=subprocess.STDOUT)
                end=log.tell();log.seek(0)
                while chunk:=log.read(65536):sys.stdout.write(chunk.decode(errors='replace'))
                log.seek(max(0,end-8192));tail=log.read()
            if result.returncode==0:return
            if attempt==3 or tail.strip().splitlines()[-1:]!=[b'unknown blob']:
                raise subprocess.CalledProcessError(result.returncode,command)
            time.sleep(5*attempt)
            store=GhcrStore('ghcr.io/rogelioromo/ratefreak-'+role,username=os.environ['GITHUB_ACTOR'],password=os.environ['GITHUB_TOKEN'])
            # An uncertain push may have committed. Let the caller verify any
            # visible version; never replay a write over an existing manifest.
            if store.manifest(target.rsplit(':',1)[1]) is not None:return
            print(f'Retrying incomplete {role} upload after unknown blob ({attempt}/3).',flush=True)
    def record(self,receipt):
        temporary=self.receipt.with_suffix('.tmp');temporary.write_text(json.dumps(receipt,sort_keys=True,indent=2)+'\n');temporary.replace(self.receipt)
        summary({'inventory_sha256':receipt['inventory_sha256'],'complete':receipt['complete'],
                 **{group:{role:{key:image[key] for key in ('manifest_digest','local_id')} for role,image in receipt[group].items()} for group in ('images','reference_images')}})


def inspect_pull(reference):
    subprocess.run(['docker','pull','--platform','linux/amd64',reference],check=True)
    return json.loads(subprocess.check_output(['docker','image','inspect',reference],text=True))[0]


def context(github, *, workflow_path='.github/workflows/release-registry.yml'):
    names=('actor','triggering_actor','actor_id','repository','repository_id','event_name','ref','sha','workflow_sha','workflow_ref','run_id','run_attempt')
    values={name:os.environ.get('GITHUB_'+name.upper(),'') for name in names};values['billing_verified_until']=os.environ.get('FREE_DELIVERY_VERIFIED_UNTIL','')
    repository=github.get('/repos/RogelioRomo/ratefreak');owner=github.get('/users/RogelioRomo')
    run=github.get('/repos/RogelioRomo/ratefreak/actions/runs/'+values['run_id']+'/attempts/'+values['run_attempt'])
    main=github.get('/repos/RogelioRomo/ratefreak/commits/main')['sha']
    validate_registry_dispatch(values,repository,owner,run,main,workflow_path=workflow_path)
    return values,repository,owner


def origin(proof,github,repository,owner,*,digest,current_run=None,published_baseline=None):
    run=github.get('/repos/RogelioRomo/ratefreak/actions/runs/'+proof['run_id']+'/attempts/'+proof['run_attempt'])
    validate_staged_run(proof,run,repository,owner,current_run=current_run)
    if published_baseline is not None:
        # Released bytes remain independently verifiable after review receipts expire.
        verify_published_baseline(published_baseline,github)
        if (published_baseline/'combined-downloads').is_dir():
            validate_online_publication(published_baseline/'release',published_baseline/'combined-downloads',published_baseline/'online')
        else:validate_publication(published_baseline/'release',published_baseline/'downloads')
    elif github.producer_receipt(proof)!={'format':1,'digest':digest,'provenance':proof}:
        raise ValueError('Staged envelope differs from its independently retrieved producer receipt.')
    return proof


def record_producer_receipt(work,receipt):
    value={'format':1,'digest':receipt['digest'],'provenance':receipt['provenance']}
    raw=json.dumps(value,sort_keys=True,separators=(',',':')).encode()+b'\n'
    if len(raw)>4096:raise ValueError('Oversized producer receipt.')
    (work/'producer-receipt.json').write_bytes(raw)


def summary(value):
    # No private paths, credentials or raw build logs in public receipts.
    raw=json.dumps(value,sort_keys=True,indent=2)
    print(raw)
    if os.environ.get('GITHUB_STEP_SUMMARY'):
        with open(os.environ['GITHUB_STEP_SUMMARY'],'a') as output:output.write('```json\n'+raw+'\n```\n')


def cleanup_job():
    parent=Path(os.environ['RUNNER_TEMP']).resolve(strict=True)
    prefix='ratefreak-release-'+os.environ['GITHUB_RUN_ID']+'-'+os.environ['GITHUB_RUN_ATTEMPT']+'-'
    for path in parent.glob(prefix+'*'):
        if re.fullmatch(OWNER_PATTERN,path.name):cleanup_owned_resources(path.name,path)


def validate_new_release(version):
    validate_version(version)
    base=version.split('+',1)[0].split('-',1)[0]
    if tuple(map(int,base.split('.'))) <= (0,1,1):raise ValueError('Online delivery requires a new release after published 0.1.1.')
    return version


@contextmanager
def timed_phase(name):
    started=time.monotonic();print('Starting '+name,flush=True)
    try:yield
    finally:summary({'phase':name,'elapsed_seconds':round(time.monotonic()-started,3)})


def publish_online_delivery(work,root,store,github,ctx,repository,owner,proof):
    from staging import read_inventory,restore_selected
    from online import _metadata_files
    import online_delivery
    from registry import qualified_identity
    digest=os.environ.get('CANDIDATE_DIGEST','');approved=os.environ.get('APPROVED_INVENTORY_SHA256','')
    if not re.fullmatch('[a-f0-9]{64}',approved):raise ValueError('Exact owner-approved inventory hash is required.')
    with timed_phase('authenticate qualified metadata'):
        envelope=read_inventory(digest,store);frozen=envelope['provenance']
        origin(frozen,github,repository,owner,digest=digest)
        if frozen['kind']!='qualified' or any(frozen[k]!=proof[k] for k in ('version','revision')):raise ValueError('Online delivery requires matching qualified content.')
        bootstrap=work/'qualified-index'
        restore_selected(digest,bootstrap,store,{'release/release-manifest.json','downloads/publication-files.json'})
        if file_entry(bootstrap/'downloads/publication-files.json')['sha256']!=approved:raise ValueError('Downloaded inventory differs from owner approval.')
        manifest=read_manifest(bootstrap/'release/release-manifest.json')
        names={'release/'+name for name in _metadata_files(manifest)}|{'release/release-manifest.json'}
        selected=work/'qualified-metadata';restore_selected(digest,selected,store,names)
        directory=selected/'release';manifest,proofs=online_delivery.qualified_inputs(directory)
        summary({'metadata_transfer_bytes':sum(envelope['files'][name]['size'] for name in names),'offline_source_payloads_restored':False})
    with timed_phase('verify or publish runtime descriptors'):
        tag=manifest['version'].replace('+','_')
        def inspect(role):
            remote_store=GhcrStore('ghcr.io/rogelioromo/ratefreak-'+role,username=ctx['actor'],password=os.environ['GITHUB_TOKEN'])
            return remote_image(remote_store,tag,None)
        def push(role,image):
            with timed_phase('restore and push missing '+role):
                name='release/'+image['file'];row=envelope['files'][name]
                target=work/('missing-'+role);restore_selected(digest,target,store,{name},maximum=max(1,row['size']))
                path=target/name
                if file_entry(path)!=manifest['files'][image['file']]:raise ValueError('Missing image archive differs from qualified manifest.')
                qualified=qualified_identity(path,image,manifest)
                if qualified['archive_proof']!=proofs[role]:raise ValueError('Image archive differs from qualified execution proof.')
                with docker_credentials():
                    subprocess.run(['docker','image','load','--input',str(path)],check=True,stdout=subprocess.DEVNULL)
                    DockerPublisher(work/'unused-receipt.json').push(role,image['tag'],qualified['repository']+':'+tag)
        mappings=online_delivery.publish_images(manifest,proofs,inspect,push)
    with timed_phase('package small online installer'):
        out=work/'online-package';package=package_online(directory,mappings,out,archive_proofs=proofs)
        result=online_delivery.prepare(out,out.parent/package['name'],work/'online-publication',
            qualification={'format':1,'digest':digest,'provenance':frozen},offline_inventory=bootstrap/'downloads/publication-files.json',approved=approved,mappings=mappings)
        summary(result)
    with timed_phase('retain small online publication'):
        proof['kind']='publication';receipt=stage_directory(work/'online-publication',proof,store)
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a') as output:output.write('publication_digest='+receipt['digest']+'\n')
    return receipt


def anonymous_online_delivery(work,root,github,ctx,repository,owner,proof):
    from staging import read_inventory,restore_selected
    import online_delivery
    digest=os.environ.get('PUBLICATION_DIGEST','');store=GhcrStore(REVIEW_REPOSITORY)
    with timed_phase('restore small online publication anonymously'):
        envelope=read_inventory(digest,store)
        origin(envelope['provenance'],github,repository,owner,digest=digest,current_run=ctx)
        frozen=envelope['provenance']
        if frozen['kind']!='publication' or any(frozen[k]!=proof[k] for k in ('version','revision')):raise ValueError('Anonymous online delivery identity differs.')
        target=work/'online-publication';restore_selected(digest,target,store,envelope['files'])
        document=online_delivery.validate(target)
        summary({'publication_transfer_bytes':sum(row['size'] for row in envelope['files'].values())})
    with timed_phase('packaged anonymous five-image acquisition'):
        with docker_credentials(anonymous=True):
            acquisition=anonymous_acquisition(root,target/'online',document,read_manifest(target/'online/release-manifest.json'))
    summary({'packaged_online_acquisition':acquisition,'anonymous_full_digest_pulls':True,
        'publication_digest':digest,'source_offline_delivery':'separate','operational_qualification':'remaining live matrix pending; not GitHub release authorization'})


def main(operation):
    root=Path(__file__).resolve().parents[2]
    if operation=='cleanup':cleanup_job();return
    github=GitHub(os.environ['GITHUB_TOKEN']);ctx,repository,owner=context(github)
    if operation=='guard':return
    profile_raw=os.environ.get('STORAGE_PROFILE','')
    if len(profile_raw)>4096:raise ValueError('Oversized measured storage profile.')
    work=Path(os.environ['RUNNER_TEMP'])/'ratefreak-delivery';work.mkdir(exist_ok=False)
    profile=work/'profile.json';profile.write_text(profile_raw)
    capacity=CapacityPolicy(profile,work/'capacity-receipt.json')
    if operation in {'publish-online','anonymous-online'}:
        from runner_storage import check_capacity
        check_capacity(work,128*1024*1024 if operation=='publish-online' else 2*capacity.record['measurements']['candidate_bytes'])
    else:capacity.check('build' if operation=='stage' else 'finalization',work)
    tag=os.environ.get('CANDIDATE_TAG','')
    if not tag.startswith('v'):raise ValueError('An existing version tag is required.')
    version=validate_version(tag[1:]);revision=git(root,'rev-parse','--verify','refs/tags/'+tag+'^{commit}')
    subprocess.run(['git','-C',str(root),'merge-base','--is-ancestor',revision,ctx['sha']],check=True)
    if git(root,'show',revision+':VERSION')!=version:raise ValueError('Tag and source version disagree.')
    proof={key:ctx[key] for key in ('repository','repository_id','run_id','run_attempt','actor_id')}
    proof.update(workflow_revision=ctx['workflow_sha'],revision=revision,version=version,kind='candidate')
    store=GhcrStore(REVIEW_REPOSITORY,username=ctx['actor'],password=os.environ['GITHUB_TOKEN'])
    if operation=='publish-online':
        receipt=publish_online_delivery(work,root,store,github,ctx,repository,owner,proof)
    elif operation=='anonymous-online':
        anonymous_online_delivery(work,root,github,ctx,repository,owner,proof);return
    elif operation=='stage':
        validate_new_release(version)
        with disposable_builder() as (builder,scratch):
            with tagged_build_source(root,tag,ctx['workflow_sha'],scratch) as source:
                build_review_candidate(source,tag,work/'candidate',capacity,builder,scratch)
        receipt=stage_directory(work/'candidate',proof,store)
    elif operation=='sources':
        source_client=github
        if os.environ.get('SOURCE_ASSET_DOWNLOADS'):
            from source_downloads import SourceDownloads
            source_client=SourceDownloads(os.environ['SOURCE_ASSET_DOWNLOADS'],version,owner)
        assets=import_source_assets(source_client,os.environ.get('SOURCE_ASSET_ID',''),os.environ.get('SOURCE_ASSET_SHA256',''),version,owner,capacity.record['measurements']['source_bytes'],work)
        proof['kind']='sources';receipt=stage_directory(work/'sources',proof,store)
        summary({'reviewed_source_assets':assets})
    elif operation in {'finalize','publish'}:
        candidate_digest=os.environ.get('CANDIDATE_DIGEST','')
        candidate=work/'candidate';frozen=restore_directory(candidate_digest,candidate,store);origin(frozen,github,repository,owner,digest=candidate_digest)
        if frozen['kind']!=('candidate' if operation=='finalize' else 'qualified') or any(frozen[k]!=proof[k] for k in ('version','revision')):raise ValueError('Staged candidate identity does not match owner selection.')
        if operation=='finalize':
            sources=work/'sources';sources_digest=os.environ.get('SOURCES_DIGEST','');material=restore_directory(sources_digest,sources,store);origin(material,github,repository,owner,digest=sources_digest)
            if material['kind']!='sources' or any(material[k]!=proof[k] for k in ('version','revision')):raise ValueError('Source materials belong to another release.')
            capacity.check('baseline',work)
            baseline_digest=os.environ.get('BASELINE_DIGEST','')
            if baseline_digest:
                baseline=work/'baseline';base=restore_directory(baseline_digest,baseline,store)
                if base['kind'] not in {'qualified','publication'}:raise ValueError('Baseline must be a completed release candidate.')
                origin(base,github,repository,owner,digest=baseline_digest,published_baseline=baseline);baseline=baseline/'release'
            else:baseline=obtain_published_baseline(work/'baseline',github,capacity.record['measurements']['baseline_bytes'])
            resume_candidate(candidate,{'version':version,'revision':revision},sources,baseline,capacity=capacity,tooling_repository=root)
            proof['kind']='qualified';receipt=stage_directory(candidate,proof,store)
            receipt['inventory_sha256']=file_entry(candidate/'downloads/publication-files.json')['sha256']
        else:
            approved=os.environ.get('APPROVED_INVENTORY_SHA256','')
            approval={key:ctx[key] for key in ('actor','triggering_actor','actor_id','repository','repository_id','run_id','run_attempt')}
            approval.update(workflow_revision=ctx['workflow_sha'],candidate_digest=candidate_digest,approved_inventory_sha256=approved,version=version,revision=revision)
            with docker_credentials():
                mappings=publish_candidate(candidate/'release',approved,DockerPublisher(work/'registry-receipt.json'),downloads_directory=candidate/'downloads',approval=approval)
            package_online(candidate/'release',mappings,candidate/'online')
            prepare_online_downloads(candidate/'release',candidate/'downloads',candidate/'online',candidate/'combined-downloads')
            validate_online_publication(candidate/'release',candidate/'combined-downloads',candidate/'online')
            shutil.copyfile(work/'registry-receipt.json',candidate/'registry-receipt.json')
            proof['kind']='publication';receipt=stage_directory(candidate,proof,store)
            if os.environ.get('GITHUB_OUTPUT'):
                with open(os.environ['GITHUB_OUTPUT'],'a') as output:output.write('publication_digest='+receipt['digest']+'\n')
    elif operation=='anonymous':
        # Explicitly omit job credentials from the registry client and Docker config.
        public_store=GhcrStore(REVIEW_REPOSITORY)
        candidate=work/'publication';frozen=restore_directory(os.environ.get('PUBLICATION_DIGEST',''),candidate,public_store);origin(frozen,github,repository,owner,digest=os.environ.get('PUBLICATION_DIGEST',''),current_run=ctx)
        if frozen['kind']!='publication' or any(frozen[k]!=proof[k] for k in ('version','revision')):raise ValueError('Anonymous gate received a different publication.')
        validate_online_publication(candidate/'release',candidate/'combined-downloads',candidate/'online')
        document=validate_online(candidate/'online');offline=read_manifest(candidate/'release/release-manifest.json')
        with docker_credentials(anonymous=True):
            acquisition=anonymous_acquisition(root,candidate/'online',document,offline)
        summary({'packaged_online_acquisition':acquisition,'anonymous_full_digest_pulls':True,'roles':['api','web','tools','postgres','caddy'],'publication_digest':os.environ['PUBLICATION_DIGEST'],'operational_qualification':'pending Task 6; not release authorization'})
        return
    else:raise ValueError('Unknown registry delivery operation.')
    record_producer_receipt(work,receipt)
    summary({k:receipt[k] for k in ('reference','digest','provenance','inventory_sha256') if k in receipt})
    summary(capacity.record)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('operation',choices=['guard','stage','sources','finalize','publish','publish-online','anonymous','anonymous-online','cleanup']);args=parser.parse_args()
    try:main(args.operation)
    except (ValueError,OSError,subprocess.CalledProcessError,tarfile.TarError) as error:parser.exit(1,str(error)+'\n')
