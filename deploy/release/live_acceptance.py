#!/usr/bin/env python3
"""Read-only frozen delivery inputs; execute synthetic app journeys on hosted runners."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'deploy/release'),str(ROOT/'deploy/self-host')]
from registry_workflow import GitHub,context,origin,extract_materials,REVIEW_REPOSITORY,summary,docker_credentials
from ghcr import GhcrStore
from staging import read_inventory,restore_selected
from distribution import file_entry

PUBLIC_REPORTS=('startup.json','source-download-verification.json','journey.json','fresh.json','upgrade.json')


def public_results(work):
    result={}
    for name in PUBLIC_REPORTS:
        path=work/name
        if path.is_file() and not path.is_symlink():
            if path.stat().st_size>65536:raise ValueError('Oversized public receipt.')
            result[name]=json.loads(path.read_text())
    return result


def acceptance_module():
    spec=importlib.util.spec_from_file_location('release_acceptance',ROOT/'deploy/release/acceptance.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def restore_online(work,github,ctx,repository,owner):
    import online_delivery
    from online import archive_name,validate_online
    from delivery_tools import ONLINE_FILES
    digest=os.environ.get('PUBLICATION_DIGEST','')
    installer=os.environ.get('APPROVED_INSTALLER_SHA256','')
    sources=os.environ.get('APPROVED_SOURCE_RECEIPT_SHA256','')
    if (not re.fullmatch('sha256:[a-f0-9]{64}',digest)
            or not re.fullmatch('[a-f0-9]{64}',installer) or not re.fullmatch('[a-f0-9]{64}',sources)):
        raise ValueError('Exact publication digest, installer hash and source receipt approval are required.')
    store=GhcrStore(REVIEW_REPOSITORY)
    envelope=read_inventory(digest,store)
    origin(envelope['provenance'],github,repository,owner,digest=digest)
    if envelope['provenance']['kind']!='publication':
        raise ValueError('Unexpected frozen publication.')
    target=work/'publication';restore_selected(digest,target,store,set(envelope['files']),maximum=25*1024**2)
    document=online_delivery.validate(target)
    if any(envelope['provenance'][k]!=document[k] for k in ('version','revision')):
        raise ValueError('Publication document differs from authenticated producer identity.')
    archive=target/archive_name(document)
    if (file_entry(archive)['sha256']!=installer
            or file_entry(target/'source-delivery-receipt.json')['sha256']!=sources):
        raise ValueError('Selected publication differs from owner-approved installer/source bytes.')
    # Qualification executes the extracted download, whose full closure was
    # matched to the immutable publication above, rather than checkout tools.
    downloaded=work/'downloaded'
    extract_materials(archive,downloaded,25*1024**2,root_name=archive.name.removesuffix('.tar.gz'))
    validate_online(downloaded)
    operator=work/'operator'
    for name in ONLINE_FILES:
        destination=operator/name;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(downloaded/name,destination)
    a=acceptance_module();a.configure_operator(operator,downloaded/'delivery-tools.json')
    return a,downloaded,document


def verify_source_downloads(work,github,receipt):
    """Download/hash each final draft asset once with owner authentication.

    No unpacking, repacking, recompilation or persistent source cache. Anonymous
    public access remains a separate gate after owner-approved publication.
    """
    if receipt.get('access_mode')!='authenticated-draft' or receipt.get('complete') is not True:
        raise ValueError('Expected completed authenticated draft source receipt.')
    release=github.draft_release(receipt['candidate']['version'])
    if release.get('draft') is not True:raise ValueError('Source testing must leave the release draft.')
    assets={}
    for row in release.get('assets',[]):
        if row.get('name') in assets:raise ValueError('Duplicate source asset name.')
        assets[row.get('name')]=row
    for name,row in receipt['assets'].items():
        if name not in assets or assets[name].get('size')!=row['bytes']:
            raise ValueError('Missing or mismatched final draft source asset: '+name)
    verified={};started=time.monotonic()
    for name,row in sorted(receipt['assets'].items()):
        path=work/name
        if path.exists() or path.is_symlink():raise FileExistsError('Source verification destination exists.')
        try:
            github.download(assets[name],path,row['bytes'])
            actual=file_entry(path)
            if actual!={k:row[k] for k in ('sha256','bytes')}:raise ValueError('Downloaded source hash differs: '+name)
            verified[name]=actual
        finally:path.unlink(missing_ok=True)
    return {'complete':True,'access_mode':'authenticated-draft','assets':verified,
            'bytes':sum(row['bytes'] for row in verified.values()),
            'seconds':round(time.monotonic()-started,3),'anonymous_public_access':'deferred until owner-approved publication'}


def startup_ingress(root,online,selection,port):
    origin='https://localhost:'+str(port)
    return {'services':{'caddy':{'image':selection['reference_images']['caddy']['id'],
        'entrypoint':['/bin/sh','/etc/ratefreak/edge-entrypoint.sh'],'ports':[f'127.0.0.1:{port}:{port}'],
        'environment':{'RATEFREAK_PUBLIC_ORIGIN':origin,'RATEFREAK_CADDY_TLS':'tls internal'},
        'volumes':[str(online/'deploy/self-host/Caddyfile')+':/etc/caddy/Caddyfile:ro',
                   str(online/'deploy/self-host/edge-entrypoint.sh')+':/etc/ratefreak/edge-entrypoint.sh:ro',
                   str(root/'runtime/web/ingress')+':/run/ratefreak/ingress:ro','release_ca:/data'],
        'networks':['ingress'],'depends_on':{'web':{'condition':'service_healthy'}}}},'volumes':{'release_ca':{}}}


def startup(work,online,document,a):
    """Narrow fresh startup through the exact downloaded CLI, without app matrix reruns."""
    import socket
    from image_identity import verify_execution_record
    root=work/'instance'
    (work/'roots.json').write_text(json.dumps([str(root)]))
    with socket.socket() as listener:listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
    origin='https://localhost:'+str(port)
    command=[sys.executable,'-E','-s',str(online/'deploy/self-host/ratefreak.py'),'--instance-dir',str(root)]
    def cli(*args):subprocess.run([*command,*args],check=True,cwd=work)
    cli('init','--origin',origin,'--local-tls')
    cli('pull-release','--bundle',str(online))
    selection=json.loads((root/'release-selection.json').read_text())
    override=startup_ingress(root,online,selection,port)
    a.operator.write_state(root/'compose.override.yaml',override)
    cli('prepare');cli('migrate');cli('start','--ingress','external')
    config=json.loads((root/'instance.json').read_text());compose,environment=a.operator.compose(root,config)
    subprocess.run(compose+['up','-d','--wait','caddy'],env=environment,check=True)
    cli('status')
    ca=root/'ca.crt'
    for attempt in range(40):
        copied=subprocess.run(compose+['cp','caddy:/data/caddy/pki/authorities/local/root.crt',str(ca)],env=environment,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if copied.returncode==0:break
        time.sleep(.5)
    else:raise ValueError('Disposable HTTPS certificate was not ready.')
    for attempt in range(40):
        try:a.Client(origin,ca).call('setup/status');break
        except OSError:time.sleep(.5)
    else:raise ValueError('Fresh HTTPS setup endpoint did not become ready.')
    selection=json.loads((root/'release-selection.json').read_text())
    candidate={**{k:document[k] for k in ('version','revision','platform')},
        **{g:{r:{'id':i['qualified_archive_id']} for r,i in document[g].items()} for g in ('images','reference_images')}}
    registry={r:i['manifest_digest'] for g in ('images','reference_images') for r,i in document[g].items()}
    verify_execution_record(selection,candidate,registry_digests=registry)
    return {'complete':True,'https':True,'exact_downloaded_cli':True,
            'commands':['init','pull-release','prepare','migrate','start','status'],
            'producer_images':selection['producer_images'],'producer_reference_images':selection['producer_reference_images'],
            'observed_images':{r:i['id'] for r,i in selection['images'].items()},
            'observed_reference_images':{r:i['id'] for r,i in selection['reference_images'].items()}}


def cleanup(work):
    # Only instance roots explicitly registered by this job; no shared-daemon prune.
    roots=work/'roots.json'
    if not roots.exists():return
    a=acceptance_module()
    operator=work/'operator'
    if operator.exists():a.configure_operator(operator,work/'publication/online/delivery-tools.json')
    for value in json.loads(roots.read_text()):
        root=Path(value)
        if not root.is_relative_to(work) or root.is_symlink():raise ValueError('Unowned acceptance root.')
        if (root/'instance.json').exists():
            config=json.loads((root/'instance.json').read_text());command,env=a.operator.compose(root,config)
            subprocess.run(command+['down','--volumes','--remove-orphans'],env=env,check=True)


def main(operation):
    work=Path(os.environ['RUNNER_TEMP'])/'ratefreak-live-acceptance'
    if operation=='summary':
        summary(public_results(work));return
    if operation=='cleanup':cleanup(work);return
    github=GitHub(os.environ['GITHUB_TOKEN'])
    ctx,repository,owner=context(github,workflow_path='.github/workflows/release-acceptance.yml')
    if operation=='guard':return
    if operation not in {'run','sources'}:raise ValueError('Unsupported live operation.')
    work.mkdir(mode=0o700);os.environ['TMPDIR']=str(work)
    import tempfile;tempfile.tempdir=str(work)
    from runner_storage import check_capacity
    capacity=check_capacity(work,24*1024**3)
    a,online,document=restore_online(work,github,ctx,repository,owner)
    started=time.monotonic()
    receipt={'version':document['version'],'revision':document['revision'],
        'publication_digest':os.environ['PUBLICATION_DIGEST'],
        'installer_sha256':os.environ['APPROVED_INSTALLER_SHA256'],
        'source_receipt_sha256':os.environ['APPROVED_SOURCE_RECEIPT_SHA256'],
        'online_release_sha256':file_entry(online/'online-release.json')['sha256'],
        'operator_sha256':document['operator']['sha256'],'source_reference_sha256':document['sources']['sha256'],
        'complete':False,'capacity':capacity,
        'retained_app_evidence':'historical receipts retain their original image/operator scope'}
    (work/'journey.json').write_text(json.dumps(receipt,indent=2)+'\n')
    if operation=='sources':
        source_receipt=json.loads((work/'publication/source-delivery-receipt.json').read_text())
        result=verify_source_downloads(work,github,source_receipt)
        result.update({k:receipt[k] for k in ('publication_digest','installer_sha256','source_receipt_sha256','operator_sha256','source_reference_sha256')})
        (work/'source-download-verification.json').write_text(json.dumps(result,indent=2)+'\n')
        receipt['scope']='authenticated draft source downloads only; no application execution'
    else:
        with docker_credentials(anonymous=True):
            result=startup(work,online,document,a)
            if tuple(map(int,document['version'].split('-')[0].split('+')[0].split('.'))) >= (0,1,3):
                from online_upgrade import qualify_upgrade
                qualify_upgrade(work,online,document,a,github)
        (work/'startup.json').write_text(json.dumps(result,indent=2)+'\n')
        receipt['scope']='exact downloaded CLI startup/HTTPS; fresh and online upgrade journeys when recorded'
    receipt.update(complete=True,seconds=round(time.monotonic()-started,3))
    (work/'journey.json').write_text(json.dumps(receipt,indent=2)+'\n')
    summary(public_results(work))


def export_record_script(uid,gid):
    """Journal can be inspected by runner; protected policies retain service UID/GID."""
    if type(uid) is not int or type(gid) is not int or uid<0 or gid<0:raise ValueError('Invalid fixture owner.')
    return ("import shutil,os; pairs=[('/journal/account-erasures.jsonl','current-journal.jsonl'),"
            "('/independent/tmdb-policy.json','current-tmdb-policy.json'),"
            "('/independent-igdb/igdb-policy.json','current-igdb-policy.json')]; "
            "[(shutil.copyfile(src,'/audit/'+dst),"
            f"os.chown('/audit/'+dst,{uid} if dst=='current-journal.jsonl' else 10001,"
            f"{gid} if dst=='current-journal.jsonl' else 10001),"
            "os.chmod('/audit/'+dst,0o600)) for src,dst in pairs]")


def maintenance(a,work,root):
    """Reuse the previously reviewed synthetic maintenance journey with current proof binding."""
    import types
    config=json.loads((root/'instance.json').read_text());command,env=a.operator.compose(root,config)
    fixture=json.loads((root/'browser-fixture.json').read_text());state=json.loads((root/'acceptance.json').read_text())
    selection=json.loads((root/'release-selection.json').read_text())
    images={r:v['id'] for r,v in selection['images'].items()};references={r:v['id'] for r,v in selection['reference_images'].items()}
    def sql(text,cmd=command,environ=env):
        return subprocess.run(cmd+['exec','-T','postgres','psql','-X','-q','-A','-t','-v','ON_ERROR_STOP=1','-U','postgres','-d','ratefreak'],env=environ,input=text,text=True,capture_output=True,check=True).stdout.strip()
    def cli(name,**kw):a.operator.dispatch(argparse.Namespace(command=name,**kw),root,config,command,env)
    def client(handle='selfhost_owner',password=state['password']):
        c=a.Client(fixture['origin'],Path(fixture['ca']));c.login(handle,password);return c
    for handle in ('capacity_0','capacity_3'):
        c=a.Client(fixture['origin'],Path(fixture['ca']));c.token()
        c.call('auth/register','POST',{'email':handle+'@example.test','password':state['password'],'handle':handle,'displayName':'Synthetic maintenance fixture'},201)
    common=types.ModuleType('common')
    common.__dict__.update(BASE=work,ROOT=ROOT,REVISION=selection['revision'],a=a,root=root,config=config,command=command,env=env,
        fixture=fixture,state=state,images=images,references=references,sql=sql,cli=cli,client=client,
        Path=Path,json=json,subprocess=subprocess,argparse=argparse,os=os,sys=sys,export_record_script=export_record_script)
    sys.modules['common']=common
    script=ROOT/'deploy/release/live_maintenance.py'
    exec(compile(script.read_text(),str(script),'exec'),{})


if __name__=='__main__':main(sys.argv[1])
