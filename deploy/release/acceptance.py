#!/usr/bin/env python3
"""Disposable HTTPS install/upgrade acceptance; no developer instance access."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import secrets
import re
import socket
import subprocess
import sys
import tempfile
import tarfile
import time
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))
import ratefreak as operator
from acceptance import Client,seed


OPERATOR_PROOF={}

def configure_operator(directory,metadata_path):
    """Execute only the exact supplement already verified against trusted Git."""
    import importlib.util
    from delivery_tools import read_json,validate_online_export,ONLINE_FILES
    metadata=read_json(metadata_path)
    candidate=metadata.get('candidate',{})
    candidate={**candidate,**{group:{r:{'id':value} for r,value in candidate.get(group,{}).items()}
                            for group in ('images','reference_images')}}
    validate_online_export(metadata,directory,candidate)
    actual={p.relative_to(directory).as_posix() for p in directory.rglob('*') if p.is_file()}
    if directory.is_symlink() or any(p.is_symlink() for p in directory.rglob('*')) or actual!=ONLINE_FILES:
        raise ValueError('Qualification operator differs from exact online export.')
    sys.path[:0]=[str(directory/'deploy/self-host'),str(directory/'deploy/release')]
    spec=importlib.util.spec_from_file_location('qualified_operator',directory/'deploy/self-host/ratefreak.py')
    selected=importlib.util.module_from_spec(spec);spec.loader.exec_module(selected)
    global operator,OPERATOR_PROOF
    operator=selected
    OPERATOR_PROOF={'maintainerRevision':metadata['maintainer_revision'],'deliveryToolsMetadataSha256':hashlib.sha256(metadata_path.read_bytes()).hexdigest()}


def image_selection(identities,preferred=None,reference_images=None,execution_record=None,registry_digests=None):
    if set(identities)!={'api','web','tools'}:raise ValueError('Incomplete acceptance image set.')
    if reference_images is not None and set(reference_images)!={'postgres','caddy'}:
        raise ValueError('Incomplete acceptance reference image set.')
    inspections={}
    def selected(values):
        result={}
        for name,image_id in values.items():
            metadata=json.loads(operator.execute(['docker','image','inspect',image_id],capture=True))[0]
            inspections[name]=metadata
            tags=[tag for tag in metadata.get('RepoTags',[]) if tag.startswith('ratefreak-'+name+':')]
            if preferred:tags.sort(key=lambda tag:not tag.endswith(':'+preferred))
            if not tags or metadata['Id']!=image_id:raise ValueError('Missing acceptance image identity.')
            result[name]={'id':image_id,'tag':tags[0]}
        return result
    result={'format':1,'images':selected(identities)}
    if reference_images is not None:result['reference_images']=selected(reference_images)
    if execution_record is not None:
        from image_identity import refresh_execution_selection
        bound=refresh_execution_selection(execution_record,inspections,registry_digests=registry_digests)
        if ({r:v['id'] for r,v in bound['images'].items()}!=identities
                or {r:v['id'] for r,v in bound['reference_images'].items()}!=reference_images):
            raise ValueError('Acceptance execution binding differs from requested images.')
        return bound
    return result


def execution_inputs(path, images, references, baseline=None, baseline_references=None):
    from release_metadata import read_manifest
    from image_identity import verify_execution_record
    data=read_manifest(path)
    if set(data)!={'format','candidate','baseline'} or type(data['format']) is not int or data['format']!=1:
        raise ValueError('Unsupported execution identity input.')
    candidate=verify_execution_record(data['candidate']);previous=verify_execution_record(data['baseline'])
    if images is not None and images!=candidate['producer_images'] or references is not None and references!=candidate['producer_reference_images']:
        raise ValueError('Candidate producer inputs differ from verified execution record.')
    if baseline is not None and (baseline!=previous['producer_images'] or baseline_references!=previous['producer_reference_images']):
        raise ValueError('Baseline producer inputs differ from verified execution record.')
    values=lambda record,group:{r:v['id'] for r,v in record[group].items()}
    with path.open('rb') as stream:sha=hashlib.file_digest(stream,'sha256').hexdigest()
    return {'images':values(candidate,'images'),'references':values(candidate,'reference_images'),
            'baseline':values(previous,'images') if baseline is not None else None,
            'baseline_references':values(previous,'reference_images') if baseline is not None else None,
            'execution_identities':data,'execution_sha256':sha}


SONGS_ID='f11e0000-0000-0000-0000-000000000006'
UPGRADE_MIGRATIONS={'20261124233146_AddTmdbContentLifecycle',
                    '20261127171719_AddIgdbContentLifecycle','20261127222703_AddSongs'}
LIFECYCLE_COLUMNS={provider+'_'+suffix:columns for provider in ['tmdb','igdb'] for suffix,columns in [
    ('lifecycle_states',['mapping_id','next_attempt_at','last_attempt_at','failures','last_outcome','content_removed']),
    ('poster_identities',['mapping_id','filename']),
    ('refresh_schedule',['id','last_batch_at','next_allowed_at'])]}


def database_snapshot(command,env):
    """Private synthetic rows and original column order, never a public receipt."""
    def query(sql):
        return subprocess.run(command+['exec','-T','postgres','psql','-X','-q','-A','-t',
            '-v','ON_ERROR_STOP=1','-U','postgres','-d','ratefreak'],env=env,input=sql,text=True,
            stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True).stdout.strip()
    schema=json.loads(query("""SELECT coalesce(jsonb_object_agg(table_name,
        jsonb_build_object('columns', columns, 'column_types', column_types)), '{}'::jsonb)
        FROM (SELECT table_name, jsonb_agg(column_name ORDER BY ordinal_position) AS columns,
        jsonb_object_agg(column_name, jsonb_build_array(udt_name, is_nullable,
            character_maximum_length, numeric_precision, numeric_scale)) AS column_types
        FROM information_schema.columns WHERE table_schema='public' GROUP BY table_name) s;"""))
    quoted=lambda value:'"'+value.replace('"','""')+'"'
    result={}
    for name,definition in schema.items():
        columns=definition['columns']
        rows=json.loads(query("SELECT coalesce(jsonb_agg(to_jsonb(t)), '[]'::jsonb) FROM (SELECT "+
            ','.join(map(quoted,columns))+' FROM '+quoted(name)+') t;'))
        result[name]={**definition,'rows':rows}
    return result


def verify_upgrade_preservation(before,after):
    """Permit only the reviewed 9cc808a -> 0.1.0 migration/seed deltas."""
    added=set(after)-set(before)
    assert not set(before)-set(after),'Upgrade dropped an original table'
    assert added==set(LIFECYCLE_COLUMNS)-set(before),'Unreviewed upgrade table delta'
    multiset=lambda rows:Counter(json.dumps(row,sort_keys=True,separators=(',',':')) for row in rows)
    for name,original in before.items():
        assert original['columns']==after[name]['columns'],'Unreviewed original-column delta: '+name
        assert original.get('column_types')==after[name].get('column_types'),'Original column type/nullability changed: '+name
        rows=after[name]['rows']
        if name=='__EFMigrationsHistory':
            old_ids={row['MigrationId'] for row in original['rows']}
            new_rows=[row for row in rows if row['MigrationId'] not in old_ids]
            expected=UPGRADE_MIGRATIONS-old_ids
            assert len(new_rows)==len(expected) and {row['MigrationId'] for row in new_rows}==expected,'Unexpected migration history'
            rows=[row for row in rows if row['MigrationId'] in old_ids]
        if name=='catalog_categories' and not any(row['id']==SONGS_ID for row in original['rows']):
            seeds=[row for row in rows if row['id']==SONGS_ID]
            required={'id':SONGS_ID,'name':'Songs','normalized_name':'SONGS','scope':'public',
                      'is_hidden':False,'is_seeded':True,'revision':1,'owner_user_id':None}
            assert len(seeds)==1 and all(seeds[0].get(key)==value for key,value in required.items()),'Invalid Songs seed'
            rows=[row for row in rows if row['id']!=SONGS_ID]
        # Compare exact multisets, including extra/missing/duplicated rows.
        projected=lambda values:[{column:row.get(column) for column in original['columns']} for row in values]
        assert multiset(projected(original['rows']))==multiset(projected(rows)),'Upgrade changed original rows: '+name
    for name in added:
        assert after[name]['columns']==LIFECYCLE_COLUMNS[name],'Unreviewed lifecycle schema: '+name
        expected=[{'id':1,'last_batch_at':None,'next_allowed_at':None}] if name.endswith('_refresh_schedule') else []
        assert multiset(after[name]['rows'])==multiset(expected),'Unexpected new lifecycle data: '+name
    return {'original_table_count':len(before),'original_column_rows_preserved':True,
            'added_tables':sorted(added),'songs_seed_verified':True,'original_migration_history_preserved':True}


def prepare_candidate_storage(command,env,candidate_selection):
    # Historical tools cannot provision the current Compose's independent policy binds.
    current_env=dict(env);current_env['RATEFREAK_TOOLS_IMAGE']=candidate_selection['images']['tools']['id']
    operator.execute(command+['run','--rm','--no-deps','storage-init'],current_env)


def verify_backup_storage(backup,command,env):
    expected={}
    for name in ['artwork','keys']:
        with tarfile.open(backup/(name+'.tar')) as archive:
            expected[name]={member.name:hashlib.sha256(archive.extractfile(member).read()).hexdigest()
                            for member in archive if member.isfile()}
    script="""import hashlib,json
from pathlib import Path
print(json.dumps({name:{str(p.relative_to(root)):hashlib.sha256(p.read_bytes()).hexdigest()
    for p in root.rglob('*') if p.is_file()} for name,root in [('artwork',Path('/data/artwork')),('keys',Path('/data/keys'))]}))"""
    actual=json.loads(subprocess.check_output(command+['run','--rm','--no-deps','--user','0:0',
        '--entrypoint','python3','tools','-c',script],env=env,text=True))
    for name,files in expected.items():
        assert all(actual.get(name,{}).get(path)==digest for path,digest in files.items()),'Original '+name+' bytes changed'


def fingerprints(command,env):
    def query(sql):
        result=subprocess.run(command+['exec','-T','postgres','psql','-X','-q','-A','-t','-v','ON_ERROR_STOP=1','-U','postgres','-d','ratefreak'],env=env,input=sql,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True)
        return result.stdout.strip()
    tables=query("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename;").splitlines()
    result={}
    for table in tables:
        quoted='"'+table.replace('"','""')+'"'
        result[table]=query('SELECT count(*)::text || \':\' || coalesce(md5(string_agg(to_jsonb(t)::text, chr(10) ORDER BY to_jsonb(t)::text)), md5(\'\')) FROM '+quoted+' t;')
    return result


def acquire_online(directory,inspect_image=None,pull_image=None,tag_image=None,*,anonymous=False):
    """Use the operator's exact acquisition path before disposable acceptance."""
    from online import validate_online
    from online_release import pull_release
    document=validate_online(directory)
    if anonymous:
        config=Path(os.environ.get('DOCKER_CONFIG','/nonexistent-docker-config'))
        if not config.is_dir() or config.is_symlink() or any(config.iterdir()) or os.environ.get('DOCKER_AUTH_CONFIG') or os.environ.get('REGISTRY_AUTH_FILE'):
            raise ValueError('Anonymous acceptance requires a fresh empty Docker configuration without registry credentials.')
    def inspected(reference):
        result=subprocess.run(['docker','image','inspect',reference],text=True,capture_output=True)
        return json.loads(result.stdout)[0] if result.returncode==0 else None
    inspect_image=inspect_image or inspected
    pull_image=pull_image or (lambda reference:operator.execute(['docker','pull','--platform','linux/amd64',reference]))
    tag_image=tag_image or (lambda source,target:operator.execute(['docker','image','tag',source,target]))
    original_inspect,original_pull=inspect_image,pull_image
    acquired=set()
    def inspect(reference):
        if anonymous and '@sha256:' in reference and reference not in acquired:return None
        return original_inspect(reference)
    def pull(reference):
        original_pull(reference);acquired.add(reference)
    selection=pull_release(directory,inspect,pull,tag_image)
    return {'images':{role:image['id'] for role,image in selection['images'].items()},
            'reference_images':{role:image['id'] for role,image in selection['reference_images'].items()},
            'selection':selection,
            'acquisition':{'mode':'online','anonymous':anonymous,'version':document['version'],'revision':document['revision'],
                'online_release_sha256':selection['online_release_sha256'],
                'operator_sha256':selection['operator_sha256'],
                'source_reference_sha256':selection['source_reference_sha256'],
                'mapping':{group:document[group] for group in ('images','reference_images')}}}


def run_online(directory,reports,*,baseline=None,keep=False,baseline_reference_images=None,baseline_identity=None,
               anonymous=False,inspect_image=None,pull_image=None,tag_image=None,execution_identities=None,execution_sha256=None,baseline_registry_digests=None):
    selected=acquire_online(directory,inspect_image,pull_image,tag_image,anonymous=anonymous)
    if execution_identities and (any(selected['selection'].get(k)!=execution_identities['candidate'].get(k) for k in ('version','revision','platform'))
            or any(selected['selection'][k]!=execution_identities['candidate'][k] for k in ('producer_images','producer_reference_images'))):
        raise ValueError('Online acquisition differs from frozen candidate execution proof.')
    records={'candidate':selected['selection'],'baseline':execution_identities['baseline'] if execution_identities else None}
    if execution_sha256:selected['acquisition']['offline_execution_proof_sha256']=execution_sha256
    registry_digests={role:image['manifest_digest'] for values in selected['acquisition']['mapping'].values() for role,image in values.items()}
    return run(selected['images'],reports,baseline,keep,selected['reference_images'],baseline_reference_images,baseline_identity,
               acquisition=selected['acquisition'],execution_identities=records,registry_digests=registry_digests,
               baseline_registry_digests=baseline_registry_digests)


def run(identities,reports,baseline=None,keep=False,reference_images=None,baseline_reference_images=None,baseline_identity=None,legacy_three_image_baseline=False,*,acquisition=None,execution_identities=None,execution_sha256=None,registry_digests=None,baseline_registry_digests=None):
    if baseline is not None and reference_images is not None and not legacy_three_image_baseline:
        if (not isinstance(baseline_reference_images,dict) or set(baseline_reference_images)!={'postgres','caddy'}
                or not isinstance(baseline_identity,dict) or not isinstance(baseline_identity.get('version'),str)
                or not re.fullmatch('[a-f0-9]{40}',str(baseline_identity.get('revision','')))):
            raise ValueError('Five-image upgrade requires explicit baseline references and identity.')
    if legacy_three_image_baseline and (baseline is None or baseline_reference_images is not None or baseline_identity is not None):
        raise ValueError('Historical three-image baseline cannot claim five-image predecessor evidence.')
    initial_references=reference_images if baseline is None or legacy_three_image_baseline else baseline_reference_images
    root=Path(tempfile.mkdtemp(prefix='ratefreak-release-acceptance-'));root.chmod(0o700)
    with socket.socket() as listener:listener.bind(('127.0.0.1',0));port=listener.getsockname()[1]
    origin='https://localhost:'+str(port)
    config=operator.initialize(root,origin,True)
    candidate_record=execution_identities['candidate'] if execution_identities else None
    initial_record=(execution_identities.get('baseline') if baseline else candidate_record) if execution_identities else None
    if baseline and initial_record and any(initial_record.get(k)!=baseline_identity.get(k) for k in ('version','revision')):
        raise ValueError('Published baseline identity differs from execution proof.')
    selection=image_selection(baseline or identities,'release-baseline' if baseline else 'release-proof',initial_references,initial_record,baseline_registry_digests if baseline else registry_digests)
    operator.write_state(root/'release-selection.json',selection)
    # An isolated edge with its own CA/port; no host 80/443 or developer web port.
    caddy={'image':initial_references['caddy'] if initial_references is not None else 'caddy:2@sha256:ce773ec7a742ce15ee6bf2bb5f65882b9e2a4487b10733e6f1484f86e6b5d8bc','entrypoint':['/bin/sh','/etc/ratefreak/edge-entrypoint.sh'],
           'ports':[f'127.0.0.1:{port}:{port}'],'environment':{'RATEFREAK_PUBLIC_ORIGIN':origin,'RATEFREAK_CADDY_TLS':'tls internal'},
           'volumes':[str(operator.PACKAGE/'Caddyfile')+':/etc/caddy/Caddyfile:ro',str(operator.PACKAGE/'edge-entrypoint.sh')+':/etc/ratefreak/edge-entrypoint.sh:ro',str(root/'runtime/web/ingress')+':/run/ratefreak/ingress:ro','release_ca:/data'],
           'networks':['ingress'],'depends_on':{'web':{'condition':'service_healthy'}}}
    operator.write_state(root/'compose.override.yaml',{'services':{'caddy':caddy,'api':{'environment':{'Updates__Enabled':'false'}}},'volumes':{'release_ca':{}}})
    command,env=operator.compose(root,config)
    def cli(action):
        operator.dispatch(argparse.Namespace(command=action),root,config,command,env)
    result={'candidateImages':identities,'baselineImages':baseline,'https':False,'freshInstall':baseline is None,'upgrade':False}
    if OPERATOR_PROOF:result['operatorTooling']=dict(OPERATOR_PROOF)
    if acquisition is not None:result['acquisition']=acquisition
    if execution_identities is not None:
        result.update(candidateImages=candidate_record['producer_images'],referenceImages=candidate_record['producer_reference_images'],
            observedCandidateImages=dict(identities),observedReferenceImages=dict(reference_images))
        if execution_sha256:result['execution_identities_sha256']=execution_sha256
        if baseline and execution_identities.get('baseline'):
            result.update(baselineImages=execution_identities['baseline']['producer_images'],observedBaselineImages=dict(baseline),
                observedBaselineReferenceImages=dict(baseline_reference_images))
    if reference_images is not None:
        assert operator.selected_reference_images(root)==initial_references,'Selected reference images differ from requested identities'
        if execution_identities is None:result['referenceImages']=dict(reference_images)
        if baseline is not None and not legacy_three_image_baseline:
            result.update(baselineReferenceImages=(execution_identities['baseline']['producer_reference_images'] if execution_identities and execution_identities.get('baseline') else dict(baseline_reference_images)),baselineVersion=baseline_identity['version'],baselineRevision=baseline_identity['revision'])
    if legacy_three_image_baseline:result['baselineScope']='historical-three-application-images'
    try:
        if baseline and (reference_images is None or legacy_three_image_baseline):prepare_candidate_storage(command,env,image_selection(identities,'release-proof',reference_images,candidate_record,registry_digests))
        cli('prepare');cli('migrate');operator.require_release(root,operator.release_images(root))
        operator.execute(command+['up','-d','--wait','api','web','caddy'],env)
        ca=root/'ca.crt'
        for attempt in range(40):
            copy=subprocess.run(command+['cp','caddy:/data/caddy/pki/authorities/local/root.crt',str(ca)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            if copy.returncode==0:break
            time.sleep(.5)
        else:raise ValueError('Disposable HTTPS certificate was not ready.')
        for attempt in range(40):
            try:Client(origin,ca).call('setup/status');break
            except OSError:time.sleep(.5)
        seed(root,origin,ca)
        state=json.loads((root/'acceptance.json').read_text());password=state['password']
        owner=Client(origin,ca);owner.login('selfhost_owner',password)
        owner.call('users/me/library/'+state['public']['id'],'PUT',{'status':'completed','completedAt':'2026-11-20'})
        if baseline:
            operator.execute(command+['stop','api','web','caddy'],env)
            before=database_snapshot(command,env)
            # Preserve a real coordinated synthetic-data backup outside public reports.
            operator.dispatch(argparse.Namespace(command='backup',output=root/'backup'),root,config,command,env)
            operator.execute(command+['stop','postgres'],env)
            if reference_images is not None:
                caddy['image']=reference_images['caddy']
                override=json.loads((root/'compose.override.yaml').read_text())
                override['services']['caddy']=caddy
                operator.write_state(root/'compose.override.yaml',override)
            operator.write_state(root/'release-selection.json',image_selection(identities,'release-proof',reference_images,candidate_record,registry_digests))
            if reference_images is not None:
                assert operator.selected_reference_images(root)==reference_images,'Upgrade changed reference selection'
            try:operator.require_release(root,operator.release_images(root))
            except operator.OperatorError:pass
            else:raise AssertionError('Old migration acceptance survived release replacement.')
            command,env=operator.compose(root,config);cli('prepare');cli('migrate')
            operator.require_release(root,operator.release_images(root))
            result['upgradePreservation']=verify_upgrade_preservation(before,database_snapshot(command,env))
            verify_backup_storage(root/'backup',command,env)
            result['upgradePreservation']['originalArtworkAndKeysPreserved']=True
            operator.execute(command+['up','-d','--wait','api','web','caddy'],env)
            # Compose considers Caddy started without waiting for its TLS listener.
            # Recheck HTTPS after replacing the edge before authenticated requests.
            for attempt in range(40):
                try:Client(origin,ca).call('setup/status');break
                except OSError:time.sleep(.5)
            else:raise ValueError('Upgraded HTTPS endpoint was not ready.')
            result['upgrade']=True
        admin=Client(origin,ca);admin.login('selfhost_admin',password)
        response,headers=admin.call('admin/updates');status=json.loads(response)
        assert status['state']=='disabled' and status['enabled'] is False and 'no-store' in headers['Cache-Control']
        admin.call('admin/updates/check','POST',{})
        owner=Client(origin,ca);owner.login('selfhost_owner',password);owner.call('admin/updates',expected=403)
        assert json.loads(owner.call('users/me/library/'+state['public']['id'])[0])['status']=='completed'
        owner.call(state['public']['imageReference'].removeprefix('/api/v1/'))
        admin.call('auth/logout','POST',{},204);admin.call('admin/updates',expected=401)
        result.update(https=True,disabledUpdateChecks=True,ordinaryDenied=True,logoutDenied=True,dataPreserved=True)
        reports.mkdir(parents=True,exist_ok=True);(reports/'acceptance.json').write_text(json.dumps(result,indent=2)+'\n')
        if keep:
            # Private path/credentials retained only for the subsequent local browser proof.
            (root/'browser-fixture.json').write_text(json.dumps({'origin':origin,'password':password,'ca':str(ca)})+'\n');(root/'browser-fixture.json').chmod(0o600)
            print('Disposable browser fixture: '+str(root),flush=True)
        return root,result
    finally:
        if not keep or not result['https']:operator.execute(command+['down','--volumes','--remove-orphans'],env)
        # Root-owned synthetic storage is deliberately retained for diagnosis; never
        # put private keys/passwords/backups into candidate verification reports.

def argument_parser():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--confirm-disposable',required=True,action='store_true');parser.add_argument('--report-directory',required=True,type=Path);source=parser.add_mutually_exclusive_group(required=True);source.add_argument('--images-json',type=Path);source.add_argument('--online-directory',type=Path);parser.add_argument('--anonymous-online',action='store_true');parser.add_argument('--baseline-images-json',type=Path);parser.add_argument('--reference-images-json',type=Path);parser.add_argument('--legacy-three-image-baseline',action='store_true',help='Retained format-1 synthetic baseline only; never qualifies a five-image transition.');parser.add_argument('--baseline-reference-images-json',type=Path);parser.add_argument('--baseline-identity-json',type=Path);parser.add_argument('--keep-disposable',action='store_true')
    parser.add_argument('--execution-identities-json',type=Path)
    parser.add_argument('--operator-directory',type=Path);parser.add_argument('--operator-metadata-json',type=Path)
    return parser

if __name__=='__main__':
    args=argument_parser().parse_args()
    if bool(args.operator_directory)!=bool(args.operator_metadata_json):argument_parser().error('Operator directory and metadata must be supplied together.')
    if args.operator_directory:configure_operator(args.operator_directory,args.operator_metadata_json)
    if args.anonymous_online and args.online_directory is None:argument_parser().error('--anonymous-online requires --online-directory')
    images=json.loads(args.images_json.read_text()) if args.images_json else None;baseline=json.loads(args.baseline_images_json.read_text()) if args.baseline_images_json else None
    references=json.loads(args.reference_images_json.read_text()) if args.reference_images_json else None
    baseline_references=json.loads(args.baseline_reference_images_json.read_text()) if args.baseline_reference_images_json else None
    baseline_identity=json.loads(args.baseline_identity_json.read_text()) if args.baseline_identity_json else None
    binding=execution_inputs(args.execution_identities_json,images,references,baseline,baseline_references) if args.execution_identities_json else None
    if binding:
        images=binding['images'];references=binding['references'];baseline=binding['baseline'];baseline_references=binding['baseline_references']
    if args.online_directory:
        if args.reference_images_json is not None or args.legacy_three_image_baseline:argument_parser().error('Online acquisition supplies the complete five-image set and requires a real five-image baseline.')
        run_online(args.online_directory,args.report_directory,baseline=baseline,keep=args.keep_disposable,baseline_reference_images=baseline_references,baseline_identity=baseline_identity,anonymous=args.anonymous_online,execution_identities=binding['execution_identities'] if binding else None,execution_sha256=binding['execution_sha256'] if binding else None)
    else:run(images,args.report_directory,baseline,args.keep_disposable,references,baseline_references,baseline_identity,args.legacy_three_image_baseline,execution_identities=binding['execution_identities'] if binding else None,execution_sha256=binding['execution_sha256'] if binding else None)
