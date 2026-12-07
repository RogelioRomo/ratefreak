import copy
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import MagicMock, patch

spec=importlib.util.spec_from_file_location('release_acceptance',Path(__file__).with_name('acceptance.py'))
a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)


def table(rows, columns=None):
    return {'columns':columns or list(rows[0]),'rows':rows}


def migration_fixture():
    before={'users':table([{'id':'owner','name':'Original'}]),
            'catalog_categories':table([{'id':'original','name':'Original'}],
                ['id','name','normalized_name','scope','is_hidden','is_seeded','revision','owner_user_id']),
            '__EFMigrationsHistory':table([{'MigrationId':'old','ProductVersion':'9.0'}])}
    after=copy.deepcopy(before)
    after['catalog_categories']['rows'].append({'id':'f11e0000-0000-0000-0000-000000000006','name':'Songs',
        'normalized_name':'SONGS','scope':'public','is_hidden':False,'is_seeded':True,'revision':1,'owner_user_id':None})
    for migration in ['20261124233146_AddTmdbContentLifecycle','20261127171719_AddIgdbContentLifecycle','20261127222703_AddSongs']:
        after['__EFMigrationsHistory']['rows'].append({'MigrationId':migration,'ProductVersion':'9.0'})
    for provider in ['tmdb','igdb']:
        after[provider+'_lifecycle_states']=table([],['mapping_id','next_attempt_at','last_attempt_at','failures','last_outcome','content_removed'])
        after[provider+'_poster_identities']=table([],['mapping_id','filename'])
        after[provider+'_refresh_schedule']=table([{'id':1,'last_batch_at':None,'next_allowed_at':None}])
    return before,after


class UpgradePreservationTests(unittest.TestCase):
    def test_accepts_only_reviewed_migrations_and_preserves_original_rows(self):
        before,after=migration_fixture()
        proof=a.verify_upgrade_preservation(before,after)
        self.assertEqual(proof['original_table_count'],3)
        self.assertEqual(len(proof['added_tables']),6)
        self.assertTrue(proof['songs_seed_verified'])

    def test_rejects_original_row_edit_deletion_duplication_and_unexpected_insert(self):
        for change in ['edit','delete','duplicate','insert']:
            with self.subTest(change=change):
                before,after=migration_fixture()
                if change=='edit':after['users']['rows'][0]['name']='Changed'
                elif change=='delete':after['users']['rows']=[]
                elif change=='duplicate':after['users']['rows']*=2
                else:after['users']['rows'].append({'id':'other','name':'Other'})
                with self.assertRaises(AssertionError):a.verify_upgrade_preservation(before,after)

    def test_rejects_unreviewed_table_column_or_migration_changes(self):
        for change in ['table','drop-table','column','drop-column','history','missing-history','history-edit']:
            with self.subTest(change=change):
                before,after=migration_fixture()
                if change=='table':after['unexpected']=table([],['id'])
                elif change=='drop-table':after.pop('users')
                elif change=='column':after['users']['columns'].append('unreviewed')
                elif change=='drop-column':after['users']['columns'].remove('name')
                elif change=='history':after['__EFMigrationsHistory']['rows'].append({'MigrationId':'unreviewed','ProductVersion':'9.0'})
                elif change=='missing-history':after['__EFMigrationsHistory']['rows'].pop()
                else:after['__EFMigrationsHistory']['rows'][0]['ProductVersion']='changed'
                with self.assertRaises(AssertionError):a.verify_upgrade_preservation(before,after)

    def test_rejects_bad_songs_seed_and_unexpected_lifecycle_data(self):
        for change in ['seed-name','seed-owner','seed-missing','seed-duplicate','lifecycle-schema','schedule','lifecycle-row']:
            with self.subTest(change=change):
                before,after=migration_fixture();rows=after['catalog_categories']['rows']
                if change=='seed-name':rows[-1]['name']='Other'
                elif change=='seed-owner':rows[-1]['owner_user_id']='owner'
                elif change=='seed-missing':rows.pop()
                elif change=='seed-duplicate':rows.append(copy.deepcopy(rows[-1]))
                elif change=='lifecycle-schema':after['tmdb_lifecycle_states']['columns'].append('unexpected')
                elif change=='schedule':after['tmdb_refresh_schedule']['rows'][0]['id']=2
                else:after['igdb_poster_identities']['rows'].append({'mapping_id':'unexpected','filename':'cover.jpg'})
                with self.assertRaises(AssertionError):a.verify_upgrade_preservation(before,after)

    def test_existing_new_schema_is_preserved_without_requiring_duplicate_seed(self):
        _,current=migration_fixture()
        proof=a.verify_upgrade_preservation(current,copy.deepcopy(current))
        self.assertEqual(proof['added_tables'],[])

    def test_rejects_an_original_column_type_change(self):
        before,after=migration_fixture()
        before['users']['column_types']={'id':['text','NO'],'name':['text','NO']}
        after['users']['column_types']={'id':['text','NO'],'name':['varchar','NO']}
        with self.assertRaises(AssertionError):a.verify_upgrade_preservation(before,after)


class SelectionTests(unittest.TestCase):
    def test_reference_identities_are_separate_and_fully_verified(self):
        apps={role:'sha256:'+str(i)*64 for i,role in enumerate(['api','web','tools'],1)}
        refs={'postgres':'sha256:'+'4'*64,'caddy':'sha256:'+'5'*64}
        roles={value:role for role,value in (apps|refs).items()}
        def inspect(command,**kw):
            identity=command[-1];return json.dumps([{'Id':identity,'RepoTags':['ratefreak-'+roles[identity]+':trial']}])
        with patch.object(a.operator,'execute',side_effect=inspect):selection=a.image_selection(apps,reference_images=refs)
        self.assertEqual(set(selection['images']),set(apps))
        self.assertEqual({role:item['id'] for role,item in selection['reference_images'].items()},refs)
        with self.assertRaises(ValueError):a.image_selection(apps,reference_images={'postgres':refs['postgres']})

    def test_wrong_reference_id_or_tag_is_rejected(self):
        apps={role:'sha256:'+str(i)*64 for i,role in enumerate(['api','web','tools'],1)}
        refs={'postgres':'sha256:'+'4'*64,'caddy':'sha256:'+'5'*64}
        def inspect(command,**kw):
            identity=command[-1];role=next(role for role,value in (apps|refs).items() if value==identity)
            return json.dumps([{'Id':identity,'RepoTags':['foreign:caddy'] if role=='caddy' else ['ratefreak-'+role+':trial']}])
        with patch.object(a.operator,'execute',side_effect=inspect),self.assertRaises(ValueError):a.image_selection(apps,reference_images=refs)

    def test_baseline_preparation_uses_candidate_tools_without_changing_selection(self):
        env={'RATEFREAK_TOOLS_IMAGE':'baseline-tools','RATEFREAK_POSTGRES_IMAGE':'patched-postgres'}
        candidate={'images':{'tools':{'tag':'ratefreak-tools:trial','id':'sha256:'+'9'*64}}}
        with patch.object(a.operator,'execute') as execute:a.prepare_candidate_storage(['docker','compose'],env,candidate)
        command,actual=execute.call_args.args
        self.assertEqual(command,['docker','compose','run','--rm','--no-deps','storage-init'])
        self.assertEqual(actual['RATEFREAK_TOOLS_IMAGE'],'sha256:'+'9'*64)
        self.assertEqual(actual['RATEFREAK_POSTGRES_IMAGE'],'patched-postgres')
        self.assertEqual(env['RATEFREAK_TOOLS_IMAGE'],'baseline-tools')

    def test_reference_cli_option_is_accepted(self):
        parsed=a.argument_parser().parse_args(['--confirm-disposable','--report-directory','out','--images-json','apps.json','--reference-images-json','references.json'])
        self.assertEqual(parsed.reference_images_json,Path('references.json'))

    def test_upgrade_keeps_exact_references_and_orders_candidate_storage_before_old_migrations(self):
        apps={role:'sha256:'+str(i)*64 for i,role in enumerate(['api','web','tools'],1)}
        baseline={role:'sha256:'+str(i)*64 for i,role in enumerate(['api','web','tools'],6)}
        refs={'postgres':'sha256:'+'4'*64,'caddy':'sha256:'+'5'*64}
        baseline_refs={'postgres':'sha256:'+'a'*64,'caddy':'sha256:'+'b'*64}
        roles={value:role for role,value in (apps|refs).items()}
        roles.update({value:role for role,value in (baseline|baseline_refs).items()})
        events=[]
        def execute(command,env=None,capture=False):
            if command[:3]==['docker','image','inspect']:
                identity=command[-1];return json.dumps([{'Id':identity,'RepoTags':['ratefreak-'+roles[identity]+':trial']}])
            events.append(('execute',command,dict(env or {})))
        def selection(root):return json.loads((root/'release-selection.json').read_text())
        def compose(root,config):
            selected=selection(root)
            actual={name:item['id'] for name,item in selected['reference_images'].items()}
            self.assertEqual(actual,baseline_refs if selected['images']['api']['id']==baseline['api'] else refs)
            return ['compose'],{'RATEFREAK_TOOLS_IMAGE':selected['images']['tools']['id'],
                'RATEFREAK_POSTGRES_IMAGE':actual['postgres'],'RATEFREAK_CADDY_IMAGE':actual['caddy']}
        def dispatch(args,root,config,command,env):events.append((args.command,env['RATEFREAK_TOOLS_IMAGE']))
        def seed(root,origin,ca):
            (root/'acceptance.json').write_text(json.dumps({'password':'fixture','public':{'id':'item','imageReference':'/api/v1/artwork/fixture'}}))
        class Client:
            def __init__(self,*args):pass
            def login(self,*args):pass
            def call(self,path,*args,**kwargs):
                if path=='admin/updates':return json.dumps({'state':'disabled','enabled':False}).encode(),{'Cache-Control':'no-store'}
                return json.dumps({'status':'completed'}).encode(),{}
        before,after=migration_fixture()
        socket=MagicMock();socket.__enter__.return_value.getsockname.return_value=('127.0.0.1',44444)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'fixture';root.mkdir()
            with patch.object(a.tempfile,'mkdtemp',return_value=str(root)),patch.object(a.socket,'socket',return_value=socket),\
                 patch.object(a.operator,'execute',side_effect=execute),patch.object(a.operator,'compose',side_effect=compose),\
                 patch.object(a.operator,'dispatch',side_effect=dispatch),patch.object(a.operator,'release_images',side_effect=lambda root:{name:item['id'] for name,item in selection(root)['images'].items()}),\
                 patch.object(a.operator,'require_release',side_effect=[None,a.operator.OperatorError('stale'),None]),\
                 patch.object(a.subprocess,'run',return_value=subprocess.CompletedProcess([],0)),patch.object(a,'Client',Client),\
                 patch.object(a,'seed',side_effect=seed),patch.object(a,'database_snapshot',side_effect=[before,after]),\
                 patch.object(a,'verify_backup_storage') as verify:
                _,result=a.run(apps,Path(directory)/'reports',baseline,reference_images=refs,baseline_reference_images=baseline_refs,baseline_identity={'version':'0.1.0','revision':'a'*40})
            self.assertEqual(result['referenceImages'],refs)
            self.assertEqual(result['baselineReferenceImages'],baseline_refs)
            self.assertEqual(result['baselineVersion'],'0.1.0')
            self.assertEqual(result['baselineRevision'],'a'*40)
            self.assertEqual(result['candidateImages'],apps)
            self.assertTrue(result['upgrade'])
            self.assertEqual(selection(root)['reference_images']['caddy']['id'],refs['caddy'])
            override=json.loads((root/'compose.override.yaml').read_text())
            self.assertEqual(override['services']['caddy']['image'],refs['caddy'])
            preparation=[event for event in events if event[0] in ['prepare','migrate']]
            self.assertEqual(preparation,[('prepare',baseline['tools']),('migrate',baseline['tools']),('prepare',apps['tools']),('migrate',apps['tools'])])
            self.assertEqual(events[0],('prepare',baseline['tools']))
            self.assertFalse(any(event[0]=='execute' and 'storage-init' in event[1] for event in events))
            verify.assert_called_once()


class BackupPreservationTests(unittest.TestCase):
    def test_compares_original_archive_members_and_allows_new_key_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name,content in [('artwork',b'original image'),('keys',b'original key')]:
                with tarfile.open(root/(name+'.tar'),'w') as archive:
                    entry=tarfile.TarInfo('original');entry.size=len(content);archive.addfile(entry,io.BytesIO(content))
            actual={name:{'original':hashlib.sha256(content).hexdigest()} for name,content in [('artwork',b'original image'),('keys',b'original key')]}
            actual['keys']['new-key']='new-digest'
            with patch.object(a.subprocess,'check_output',return_value=json.dumps(actual)):
                a.verify_backup_storage(root,['docker','compose'],{})
            actual['artwork']['original']='changed'
            with patch.object(a.subprocess,'check_output',return_value=json.dumps(actual)),self.assertRaises(AssertionError):
                a.verify_backup_storage(root,['docker','compose'],{})

class OnlineBaselineRegistryProofTests(unittest.TestCase):
    def test_upgrade_selection_keeps_independently_verified_baseline_registry_ids(self):
        import image_identity
        from test_image_identity import ImageIdentityTests
        fixture=ImageIdentityTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        manifest,record,metadata=fixture.execution_fixture()
        registry={r:'sha256:'+'f'*64 for r in ('api','web','tools','postgres','caddy')}
        for role,binding in record['identity_bindings'].items():binding['additional_ids']=[registry[role]]
        with self.assertRaisesRegex(ValueError,'unproved registry identity'):
            image_identity.verify_execution_record(record)
        image_identity.verify_execution_record(record,registry_digests=registry)
        apps={r:v['id'] for r,v in record['images'].items()}
        refs={r:v['id'] for r,v in record['reference_images'].items()}
        class SelectionReached(Exception):pass
        def write(path,selected):
            self.assertEqual(selected['producer_images'],record['producer_images'])
            raise SelectionReached()
        socket=MagicMock();socket.__enter__.return_value.getsockname.return_value=('127.0.0.1',44444)
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'instance';root.mkdir()
            with patch.object(a.tempfile,'mkdtemp',return_value=str(root)),patch.object(a.socket,'socket',return_value=socket), \
                 patch.object(a.operator,'initialize',return_value={}),patch.object(a.operator,'execute',return_value=json.dumps([metadata])), \
                 patch.object(a.operator,'write_state',side_effect=write),self.assertRaises(SelectionReached):
                a.run(apps,Path(directory)/'reports',baseline=apps,reference_images=refs,
                    baseline_reference_images=refs,baseline_identity={k:record[k] for k in ('version','revision')},
                    execution_identities={'candidate':record,'baseline':record},baseline_registry_digests=registry)


class BaselineRequirementsTests(unittest.TestCase):
    def test_missing_baseline_references_or_identity_fails_before_startup(self):
        apps={name:'sha256:'+'a'*64 for name in ['api','web','tools']};refs={name:'sha256:'+'b'*64 for name in ['postgres','caddy']}
        with patch.object(a.operator,'initialize',side_effect=AssertionError('Instance initialized before baseline validation')):
            for baseline_refs,identity in [(None,None),(refs,None),(None,{'version':'0.1.0','revision':'a'*40})]:
                with self.subTest(refs=baseline_refs),self.assertRaises(ValueError):
                    a.run(apps,Path('reports'),baseline=apps,reference_images=refs,baseline_reference_images=baseline_refs,baseline_identity=identity)

class OnlineAcquisitionTests(unittest.TestCase):
    def setUp(self):
        from test_online import OnlineTests
        self.f=OnlineTests();self.f.setUp();self.addCleanup(self.f.doCleanups);self.f.package()
        self.images={};self.calls=[]
        for group in ('images','reference_images'):
            for role,image in self.f.receipt[group].items():
                raw=json.loads((self.f.out/'image-configs'/f'{role}.json').read_text())
                self.images[image['repository']+'@'+image['manifest_digest']]={'Id':image['local_id'],'Os':'linux','Architecture':'amd64','Config':raw['config'],'RootFS':{'Type':'layers','Layers':raw['rootfs']['diff_ids']}}
        self.available={}

    def acquire(self,**kwargs):
        self.assertTrue(hasattr(a,'acquire_online'),'online acceptance adapter missing')
        def pull(reference):
            self.calls.append(reference)
            if kwargs.get('fail')==reference:raise OSError('registry unavailable or private')
            self.available[reference]=self.images[reference]
        def tag(source,target):self.available[target]=self.available[source]
        return a.acquire_online(self.f.out,self.available.get,pull,tag)

    def test_adapter_returns_existing_five_image_schema_and_exact_mapping_receipt(self):
        selected=self.acquire()
        self.assertEqual(selected['images'],{r:v['id'] for r,v in self.f.f.manifest['images'].items()})
        self.assertEqual(selected['reference_images'],{r:v['id'] for r,v in self.f.f.manifest['reference_images'].items()})
        self.assertEqual(selected['acquisition']['mode'],'online')
        self.assertFalse(selected['acquisition']['anonymous'])
        self.assertEqual(selected['acquisition']['mapping'],self.f.receipt)
        self.assertEqual(len(self.calls),5)

    def test_invalid_metadata_or_missing_private_digest_never_runs_acceptance(self):
        with patch.object(a,'run',side_effect=AssertionError('acceptance ran after acquisition failure')):
            self.assertTrue(hasattr(a,'run_online'),'online acceptance harness entry missing')
            with self.assertRaises(OSError):a.run_online(self.f.out,Path('reports'),inspect_image=self.available.get,pull_image=lambda ref:(_ for _ in ()).throw(OSError('private digest')),tag_image=lambda source,target:None)
        (self.f.out/'online-release.json').write_text('{}')
        with self.assertRaises(ValueError):self.acquire()
        self.assertEqual(self.calls,[])

    def test_anonymous_claim_requires_fresh_empty_docker_configuration(self):
        import os
        self.assertTrue(hasattr(a,'acquire_online'),'online acceptance adapter missing')
        with tempfile.TemporaryDirectory() as temporary,patch.dict(os.environ,{'DOCKER_CONFIG':temporary}):
            (Path(temporary)/'config.json').write_text('{"auths":{"ghcr.io":{}}}')
            with self.assertRaises(ValueError):a.acquire_online(self.f.out,anonymous=True)
        self.assertEqual(self.calls,[])

    def test_same_adapter_feeds_fresh_and_real_baseline_acceptance(self):
        self.assertTrue(hasattr(a,'run_online'),'online acceptance harness entry missing')
        baseline={role:'sha256:'+'f'*64 for role in ('api','web','tools')}
        baseline_refs={role:'sha256:'+'e'*64 for role in ('postgres','caddy')}
        baseline_registry={role:'sha256:'+'d'*64 for role in ('api','web','tools','postgres','caddy')}
        def pull(reference):self.available[reference]=self.images[reference]
        def tag(source,target):self.available[target]=self.available[source]
        seen=[]
        def acceptance(images,reports,baseline=None,keep=False,reference_images=None,baseline_reference_images=None,baseline_identity=None,legacy_three_image_baseline=False,*,acquisition=None,execution_identities=None,registry_digests=None,baseline_registry_digests=None):
            self.assertEqual(baseline_registry_digests,baseline_registry if baseline else None)
            self.assertEqual(execution_identities['candidate']['producer_images'],self.f.f.index['images'])
            self.assertEqual(set(registry_digests),{'api','web','tools','postgres','caddy'})
            seen.append((images,reference_images,baseline,baseline_reference_images,baseline_identity,acquisition))
            return 'fixture',{'acquisition':acquisition}
        with patch.object(a,'run',side_effect=acceptance):
            for previous in [None,baseline]:
                a.run_online(self.f.out,Path('reports'),baseline=previous,baseline_reference_images=baseline_refs if previous else None,baseline_identity={'version':'0.1.1','revision':'b'*40} if previous else None,inspect_image=self.available.get,pull_image=pull,tag_image=tag,baseline_registry_digests=baseline_registry if previous else None)
        self.assertEqual([row[2] for row in seen],[None,baseline])
        self.assertEqual(seen[1][3],baseline_refs);self.assertEqual(seen[1][4]['version'],'0.1.1')
        for row in seen:
            self.assertEqual(row[0],{r:v['id'] for r,v in self.f.f.manifest['images'].items()});self.assertEqual(row[1],{r:v['id'] for r,v in self.f.f.manifest['reference_images'].items()});self.assertEqual(row[5]['mode'],'online')

    def test_cli_selects_one_acquisition_source(self):
        args=a.argument_parser().parse_args(['--confirm-disposable','--report-directory','out','--online-directory','online','--anonymous-online'])
        self.assertEqual(args.online_directory,Path('online'));self.assertTrue(args.anonymous_online)
        import contextlib
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):a.argument_parser().parse_args(['--confirm-disposable','--report-directory','out','--online-directory','online','--images-json','images.json'])

    def test_anonymous_acquisition_issues_all_five_digest_pulls_even_when_cached(self):
        import os
        self.assertTrue(hasattr(a,'acquire_online'))
        self.available.update(self.images)
        def pull(reference):self.calls.append(reference)
        def tag(source,target):self.available[target]=self.available[source]
        with tempfile.TemporaryDirectory() as temporary,patch.dict(os.environ,{'DOCKER_CONFIG':temporary,'DOCKER_AUTH_CONFIG':'','REGISTRY_AUTH_FILE':''}):
            selected=a.acquire_online(self.f.out,self.available.get,pull,tag,anonymous=True)
        self.assertEqual(len(self.calls),5);self.assertTrue(selected['acquisition']['anonymous'])
