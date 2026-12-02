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

# This workflow qualifies exactly the already-published, owner-approved candidate.
PUBLICATION='sha256:ceba8f3b4f069240db240d1626c795a7fb6a9b059bbd18078b99d581a2bc5b6d'
QUALIFICATION='sha256:80b91f12705b8671e1dd970b97f0d3e3d41178ef5e30c03474a75fc89a2fa330'
REVISION='b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3'
BASELINE_REVISION='bc9f28398d6314320a8fcfe2bfa59c26e57996f9'
PUBLIC_REPORTS=('fresh/acceptance.json','upgrade/acceptance.json','maintenance-acceptance.json','browser-results.json','journey.json')


def baseline_assets(release):
    if release.get('tag_name')!='v0.1.1' or release.get('draft') is not False or release.get('prerelease') is not False:
        raise ValueError('Expected published stable v0.1.1 baseline.')
    expected={'ratefreak-0.1.1-linux-amd64.tar','SHA256SUMS','sources-manifest.json'}
    selected={}
    for asset in release.get('assets',[]):
        name=asset.get('name')
        if name in expected:
            if name in selected or type(asset.get('size')) is not int or not 0<asset['size']<=1024**3:
                raise ValueError('Ambiguous or oversized baseline asset.')
            selected[name]=asset
    if set(selected)!=expected:raise ValueError('Missing published baseline installation/checksums.')
    return selected


def selected_checksums(text,names):
    rows={}
    for line in text.splitlines():
        match=re.fullmatch(r'([a-f0-9]{64})  ([A-Za-z0-9_.+-]+)',line)
        if not match or match[2] in rows:raise ValueError('Invalid published checksums.')
        rows[match[2]]=match[1]
    if not names<=set(rows):raise ValueError('Missing selected baseline checksum.')
    return {name:rows[name] for name in names}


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
    from delivery_tools import TOOL_FILES
    store=GhcrStore(REVIEW_REPOSITORY)  # Anonymous registry reads; never docker login.
    envelope=read_inventory(PUBLICATION,store)
    origin(envelope['provenance'],github,repository,owner,digest=PUBLICATION)
    if any(envelope['provenance'][k]!=v for k,v in {'version':'0.1.2','revision':REVISION,'kind':'publication'}.items()):
        raise ValueError('Unexpected frozen publication.')
    target=work/'publication';restore_selected(PUBLICATION,target,store,set(envelope['files']),maximum=64*1024**2)
    document=online_delivery.validate(target)
    if json.loads((target/'source-downloads.json').read_text())['qualified_digest']!=QUALIFICATION:
        raise ValueError('Unexpected qualified release.')
    operator=work/'operator'
    for name in TOOL_FILES:
        destination=operator/name;destination.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(target/'online'/name,destination)
    a=acceptance_module();a.configure_operator(operator,target/'online/delivery-tools.json')
    return a,target/'online',document


def baseline(work,github):
    from release_bundle import validate_bundle, load_bundle
    release=github.get('/repos/RogelioRomo/ratefreak/releases/tags/v0.1.1')
    selected=baseline_assets(release)
    downloads=work/'baseline-downloads';downloads.mkdir()
    github.download(selected['SHA256SUMS'],downloads/'SHA256SUMS',65536)
    hashes=selected_checksums((downloads/'SHA256SUMS').read_text(),set(selected)-{'SHA256SUMS'})
    for name,digest in hashes.items():
        github.download(selected[name],downloads/name,1024**3)
        if file_entry(downloads/name)['sha256']!=digest:raise ValueError('Published baseline checksum differs.')
    target=work/'baseline';extract_materials(downloads/'ratefreak-0.1.1-linux-amd64.tar',target,4*1024**3,root_name='ratefreak-0.1.1-linux-amd64')
    source=target/'sources-manifest.json'
    if source.exists():
        if source.read_bytes()!=(downloads/'sources-manifest.json').read_bytes():raise ValueError('Baseline source index differs.')
    else:shutil.copyfile(downloads/'sources-manifest.json',source)
    manifest=validate_bundle(target)
    if manifest['version']!='0.1.1' or manifest['revision']!=BASELINE_REVISION:raise ValueError('Unexpected baseline app identity.')
    def inspect(reference):
        found=subprocess.run(['docker','image','inspect',reference],capture_output=True,text=True)
        return json.loads(found.stdout)[0] if found.returncode==0 else None
    selected=load_bundle(target,inspect,lambda path:subprocess.run(['docker','image','load','--input',str(path)],check=True,stdout=subprocess.DEVNULL))
    return selected,{'version':manifest['version'],'revision':manifest['revision']}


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
    if operation!='run':raise ValueError('Unsupported live operation.')
    work.mkdir(mode=0o700);os.environ['TMPDIR']=str(work)
    import tempfile;tempfile.tempdir=str(work)
    from runner_storage import check_capacity
    capacity=check_capacity(work,24*1024**3)
    a,online,document=restore_online(work,github,ctx,repository,owner)
    journey=os.environ['ACCEPTANCE_JOURNEY']
    if journey not in {'fresh','upgrade'}:raise ValueError('Unsupported app journey.')
    started=time.monotonic()
    receipt={'version':document['version'],'revision':document['revision'],'publication_digest':PUBLICATION,
             'journey':journey,'complete':False,'capacity':capacity,'docker_info':json.loads(subprocess.check_output(['docker','info','--format','{{json .DriverStatus}}'],text=True))}
    (work/'journey.json').write_text(json.dumps(receipt,indent=2)+'\n')
    kwargs={}
    if journey=='upgrade':
        previous,identity=baseline(work,github)
        candidate=json.loads((online/'execution-identities.json').read_text())['candidate']
        kwargs={'baseline':{r:v['id'] for r,v in previous['images'].items()},
                'baseline_reference_images':{r:v['id'] for r,v in previous['reference_images'].items()},
                'baseline_identity':identity,'execution_identities':{'candidate':candidate,'baseline':previous}}
    with docker_credentials(anonymous=True):
        root,result=a.run_online(online,work/journey,keep=True,anonymous=True,**kwargs)
    (work/'roots.json').write_text(json.dumps([str(root)]))
    (work/'active-root.txt').write_text(str(root)+'\n')
    if journey=='fresh':
        maintenance(a,work,root)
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
    common.__dict__.update(BASE=work,ROOT=ROOT,REVISION=REVISION,a=a,root=root,config=config,command=command,env=env,
        fixture=fixture,state=state,images=images,references=references,sql=sql,cli=cli,client=client,
        Path=Path,json=json,subprocess=subprocess,argparse=argparse,os=os,sys=sys,export_record_script=export_record_script)
    sys.modules['common']=common
    script=ROOT/'deploy/release/live_maintenance.py'
    exec(compile(script.read_text(),str(script),'exec'),{})


if __name__=='__main__':main(sys.argv[1])
