import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch
try:
    import registry_workflow as driver
except ModuleNotFoundError:
    driver=None

class RegistryWorkflowTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(driver,'trusted registry workflow driver missing')

    def test_github_client_accepts_only_canonical_project_and_owner_paths(self):
        client=driver.GitHub('ephemeral')
        for path in ['/repos/RogelioRomo/ratefreak','/repos/RogelioRomo/ratefreak/commits/main','/users/RogelioRomo']:
            with self.subTest(path=path),patch.object(client.opener,'open',return_value=io.BytesIO(b'{}')) as opened:
                self.assertEqual(client.get(path),{})
                self.assertEqual(opened.call_args.args[0].full_url,'https://api.github.com'+path)
        for path in ['/repos/RogelioRomo/ratefreak-other','/users/RogelioRomo-other','https://evil.test/']:
            with self.subTest(path=path),patch.object(client.opener,'open') as opened,self.assertRaises(ValueError):client.get(path)
            opened.assert_not_called()

    def test_github_metadata_retries_connection_closure(self):
        import http.client
        client=driver.GitHub('ephemeral')
        with patch.object(client.opener,'open',side_effect=[http.client.RemoteDisconnected(),io.BytesIO(b'{}')]) as opened,patch('time.sleep'):
            self.assertEqual(client.get('/repos/RogelioRomo/ratefreak'),{})
        self.assertEqual(opened.call_count,2)

    def test_draft_lookup_uses_authenticated_release_listing(self):
        client=driver.GitHub('ephemeral');release={'id':17,'draft':True,'tag_name':'v0.1.2'}
        with patch.object(client.opener,'open',return_value=io.BytesIO(json.dumps([release]).encode())) as opened:
            self.assertEqual(client.draft_release('0.1.2'),release)
            self.assertEqual(opened.call_args.args[0].full_url,'https://api.github.com/repos/RogelioRomo/ratefreak/releases?per_page=100&page=1')

    def test_draft_listing_rejects_missing_ambiguous_or_malformed_results(self):
        client=driver.GitHub('ephemeral');release={'id':17,'draft':True,'tag_name':'v0.1.2'}
        for rows in [[],[release,release],{},[None],[{**release,'draft':False}]]:
            with self.subTest(rows=rows),patch.object(client.opener,'open',return_value=io.BytesIO(json.dumps(rows).encode())),self.assertRaises(ValueError):client.draft_release('0.1.2')

    def test_live_guard_reads_canonical_repository_root(self):
        import os
        client=driver.GitHub('ephemeral');paths=[]
        def open_request(request,**kwargs):
            paths.append(request.full_url)
            if request.full_url=='https://api.github.com/repos/RogelioRomo/ratefreak/':
                raise driver.urllib.error.HTTPError(request.full_url,404,'trailing slash',{},None)
            if request.full_url.endswith('/commits/main'):return io.BytesIO(b'{"sha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"}')
            return io.BytesIO(b'{}')
        with patch.dict(os.environ,{'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'1'}),patch.object(client.opener,'open',side_effect=open_request),patch.object(driver,'validate_registry_dispatch'):
            driver.context(client)
        self.assertEqual(paths[0],'https://api.github.com/repos/RogelioRomo/ratefreak')

    def test_anonymous_gate_exercises_packaged_cli_before_independent_pulls(self):
        from test_online import OnlineTests
        import delivery_tools
        fixture=OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.package()
        document=json.loads((fixture.out/'online-release.json').read_text());offline=fixture.f.manifest
        offline={**offline,'files':{**offline['files'],'delivery-tools.json':{}}};events=[]
        def pull(reference):
            role=next(r for group in ('images','reference_images') for r,image in document[group].items() if reference==image['repository']+'@'+image['manifest_digest'])
            events.append(role);return fixture.f.inspect((fixture.f.manifest['images']|fixture.f.manifest['reference_images'])[role]['tag'])
        with patch.object(delivery_tools,'qualify_online_acquisition',side_effect=lambda *args:events.append('packaged-cli') or {'verified':True}),patch.object(driver,'inspect_pull',side_effect=pull):
            result=driver.anonymous_acquisition(Path('.'),fixture.out,document,offline)
        self.assertEqual(events,['packaged-cli','api','tools','web','caddy','postgres'])
        self.assertEqual(result,{'verified':True})

    def tar(self,rows):
        raw=io.BytesIO()
        with tarfile.open(fileobj=raw,mode='w:gz') as archive:
            for name,data,kind in rows:
                member=tarfile.TarInfo(name);member.type=kind;member.size=len(data);member.linkname='outside' if kind==tarfile.SYMTYPE else ''
                archive.addfile(member,io.BytesIO(data) if kind==tarfile.REGTYPE else None)
        return raw.getvalue()

    def test_reviewed_source_asset_extraction_rejects_links_duplicates_and_bombs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);archive=root/'materials.tar.gz'
            for rows in [[('../escape',b'bad',tarfile.REGTYPE)],[('credentials.env',b'bad',tarfile.REGTYPE)],[('link',b'',tarfile.SYMTYPE)],[('same',b'a',tarfile.REGTYPE),('same',b'b',tarfile.REGTYPE)],[('large',b'a'*100,tarfile.REGTYPE)]]:
                archive.write_bytes(self.tar(rows))
                with self.subTest(rows=rows),self.assertRaises(ValueError):driver.extract_materials(archive,root/'materials',50)
                self.assertFalse((root/'escape').exists());self.assertFalse((root/'materials').exists())
            archive.write_bytes(self.tar([('coverage.json',b'{}\n',tarfile.REGTYPE)]))
            driver.extract_materials(archive,root/'materials',50)
            self.assertEqual((root/'materials/coverage.json').read_bytes(),b'{}\n')

    def test_wrong_source_asset_owner_name_or_hash_is_rejected(self):
        expected={'id':11,'name':'reviewed-source-materials-0.1.2.tar.gz','uploader':{'id':7},'state':'uploaded','size':20}
        owner={'id':7,'login':'RogelioRomo'}
        driver.validate_source_asset(expected,'11','0.1.2',owner,100)
        for changes in [{'uploader':{'id':8}},{'name':'other.tar.gz'},{'id':12},{'size':101},{'state':'new'}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):driver.validate_source_asset({**expected,**changes},'11','0.1.2',owner,100)

    def test_split_source_asset_inputs_are_exact_ordered_and_bounded(self):
        self.assertEqual(driver.source_asset_inputs('11,12', 'a'*64+','+'b'*64), [('11','a'*64),('12','b'*64)])
        for ids,hashes in [('11,11','a'*64+','+'b'*64),('11,12','a'*64),('11,','a'*64+','+'b'*64),(' 11','a'*64),('11','A'*64),(','.join(str(i) for i in range(1,34)),','.join(['a'*64]*33))]:
            with self.subTest(ids=ids),self.assertRaises(ValueError):driver.source_asset_inputs(ids,hashes)

    def source_import(self, root, *, bad=None):
        import hashlib
        raw=self.tar([('coverage.json',b'{}',tarfile.REGTYPE),('reference-coverage.json',b'{}',tarfile.REGTYPE)])
        pieces=[raw[:len(raw)//2],raw[len(raw)//2:]]
        assets=[{'id':i+11,'name':f'reviewed-source-materials-0.1.2.tar.gz.part{i+1:03d}','uploader':{'id':7},'state':'uploaded','size':len(piece)} for i,piece in enumerate(pieces)]
        if bad=='owner':assets[1]['uploader']={'id':8}
        if bad=='name':assets[1]['name']='reviewed-source-materials-0.1.2.tar.gz.part003'
        if bad=='size':assets[1]['size']=1_900_000_000
        calls=[]
        class GitHub:
            def get(self,path):return assets[int(path.rsplit('/',1)[1])-11]
            def download(self,asset,path,maximum):
                calls.append(asset['id']);path.write_bytes(pieces[asset['id']-11])
        hashes=','.join(hashlib.sha256(p).hexdigest() for p in pieces)
        if bad=='hash':hashes='f'*64+','+hashes.split(',')[1]
        return GitHub(),hashes,calls,raw

    def test_split_sources_reassemble_hash_check_and_safely_extract(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);github,hashes,calls,raw=self.source_import(root)
            receipts=driver.import_source_assets(github,'11,12',hashes,'0.1.2',{'id':7},10000,root)
            self.assertEqual(calls,[11,12]);self.assertEqual((root/'materials.tar.gz').read_bytes(),raw)
            self.assertEqual([r['id'] for r in receipts],['11','12'])
            self.assertEqual((root/'sources/coverage.json').read_bytes(),b'{}')
            self.assertFalse(list(root.glob('materials-part-*')))

    def test_single_source_asset_remains_supported(self):
        import hashlib
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            raw=self.tar([('coverage.json',b'{}',tarfile.REGTYPE),('reference-coverage.json',b'{}',tarfile.REGTYPE)])
            asset={'id':11,'name':'reviewed-source-materials-0.1.2.tar.gz','uploader':{'id':7},'state':'uploaded','size':len(raw)}
            class GitHub:
                def get(self,path):return asset
                def download(self,asset,path,maximum):path.write_bytes(raw)
            result=driver.import_source_assets(GitHub(),'11',hashlib.sha256(raw).hexdigest(),'0.1.2',{'id':7},10000,root)
            self.assertEqual(result[0]['name'],asset['name'])
            self.assertEqual((root/'sources/reference-coverage.json').read_bytes(),b'{}')

    def test_source_import_preserves_preexisting_archive_and_part(self):
        for name in ['materials.tar.gz','materials-part-001']:
            with self.subTest(name=name),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);github,hashes,calls,raw=self.source_import(root)
                (root/name).write_bytes(b'preserve existing input')
                with self.assertRaises(FileExistsError):driver.import_source_assets(github,'11,12',hashes,'0.1.2',{'id':7},10000,root)
                self.assertEqual((root/name).read_bytes(),b'preserve existing input')
                self.assertEqual(calls,[])

    def test_owner_draft_resolves_only_exact_versioned_parts_with_explicit_hashes(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);github,hashes,calls,raw=self.source_import(root)
            assets=[github.get('/assets/11'),github.get('/assets/12')]
            lookup=github.get
            def get(path):
                if path=='/repos/RogelioRomo/ratefreak/releases/tags/v0.1.2':
                    return {'draft':True,'tag_name':'v0.1.2','author':{'id':7},'assets':assets}
                return lookup(path)
            github.get=get
            github.draft_release=lambda version:get('/repos/RogelioRomo/ratefreak/releases/tags/v'+version)
            result=driver.import_source_assets(github,'draft',hashes,'0.1.2',{'id':7},10000,root)
            self.assertEqual([r['id'] for r in result],['11','12'])
            self.assertEqual((root/'materials.tar.gz').read_bytes(),raw)

    def test_draft_lookup_rejects_wrong_author_tag_state_and_ambiguous_parts(self):
        for change in ['author','tag','published','missing','duplicate','bad_hash']:
            with self.subTest(change=change),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);github,hashes,calls,raw=self.source_import(root)
                assets=[github.get('/assets/11'),github.get('/assets/12')]
                release={'draft':True,'tag_name':'v0.1.2','author':{'id':7},'assets':assets}
                if change=='author':release['author']={'id':8}
                if change=='tag':release['tag_name']='v0.1.3'
                if change=='published':release['draft']=False
                if change=='missing':release['assets']=assets[:1]
                if change=='duplicate':release['assets']=assets+[assets[0]]
                if change=='bad_hash':hashes='bad'
                github.get=lambda path:release
                github.draft_release=lambda version:release
                with self.assertRaises(ValueError):driver.import_source_assets(github,'draft',hashes,'0.1.2',{'id':7},10000,root)
                self.assertEqual(calls,[])

    def test_split_sources_preflight_all_metadata_before_any_download(self):
        for bad in ['owner','name','size','capacity']:
            with self.subTest(bad=bad),tempfile.TemporaryDirectory() as temporary:
                root=Path(temporary);github,hashes,calls,raw=self.source_import(root,bad=bad)
                with self.assertRaises(ValueError):driver.import_source_assets(github,'11,12',hashes,'0.1.2',{'id':7},len(raw)-1 if bad=='capacity' else 10000,root)
                self.assertEqual(calls,[]);self.assertFalse((root/'sources').exists())

    def test_split_sources_bad_hash_leaves_no_imported_sources(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);github,hashes,calls,_=self.source_import(root,bad='hash')
            with self.assertRaisesRegex(ValueError,'hash'):driver.import_source_assets(github,'11,12',hashes,'0.1.2',{'id':7},10000,root)
            self.assertFalse((root/'sources').exists());self.assertFalse((root/'materials.tar.gz').exists())
            self.assertFalse(list(root.glob('materials-part-*')))

    def test_docker_login_uses_stdin_and_leaves_no_credentials(self):
        import os
        calls=[]
        def execute(command,**kwargs):
            calls.append((command,kwargs))
            if command[:2]==['docker','login']:
                config=Path(os.environ['DOCKER_CONFIG']);(config/'config.json').write_text('sensitive credentials')
                self.assertEqual(kwargs['input'],'ephemeral-secret')
            class Result:returncode=0
            return Result()
        with patch('registry_workflow.subprocess.run',side_effect=execute),patch.dict(os.environ,{'GITHUB_ACTOR':'RogelioRomo','GITHUB_TOKEN':'ephemeral-secret'}):
            before=os.environ.get('DOCKER_CONFIG')
            with driver.docker_credentials():path=Path(os.environ['DOCKER_CONFIG']);self.assertTrue(path.is_dir())
            self.assertFalse(path.exists());self.assertEqual(os.environ.get('DOCKER_CONFIG'),before)
        self.assertNotIn('ephemeral-secret',str([c[0] for c in calls]))

    def test_source_review_candidate_failure_is_not_silently_accepted(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            with patch('registry_workflow.prepare',side_effect=ValueError('Verification failed: backend')):
                with self.assertRaisesRegex(ValueError,'Verification failed'):driver.build_review_candidate(root,'v0.1.2',root/'candidate',object(),'builder',root)

    def test_published_baseline_requires_exact_release_checksums_and_version(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'release').mkdir();(root/'downloads').mkdir();(root/'release/release-manifest.json').write_text(json.dumps({'version':'0.1.1'}));(root/'downloads/SHA256SUMS').write_bytes(b'published exact checksum bytes\n')
            class GitHub:
                def get(self,path):return {'tag_name':'v0.1.1','draft':False,'prerelease':False,'assets':[{'id':9,'name':'SHA256SUMS','size':31}]}
                def download(self,asset,path,maximum):path.write_bytes(b'published exact checksum bytes\n')
            driver.verify_published_baseline(root,GitHub())
            (root/'downloads/SHA256SUMS').write_text('substitution')
            with self.assertRaises(ValueError):driver.verify_published_baseline(root,GitHub())
            (root/'release/release-manifest.json').write_text(json.dumps({'version':'0.1.0'}))
            with self.assertRaises(ValueError):driver.verify_published_baseline(root,GitHub())

class PublishedBaselineBootstrapTests(unittest.TestCase):
    def test_bootstrap_uses_published_bytes_and_verifies_complete_sources(self):
        self.assertIsNotNone(driver,'published baseline bootstrap missing')
        from source_delivery_fixture import DeliveryFixture
        from distribution import prepare_downloads,file_entry
        f=DeliveryFixture();self.addCleanup(f.cleanup)
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);downloads=root/'published';prepare_downloads(f.root,downloads)
            assets=[{'id':i+1,'name':p.name,'size':p.stat().st_size} for i,p in enumerate(downloads.iterdir()) if p.name!='publication-files.json']
            class GitHub:
                def get(self,path):return {'tag_name':'v0.1.0','draft':False,'prerelease':False,'assets':assets}
                def download(self,asset,path,maximum):path.write_bytes((downloads/asset['name']).read_bytes())
            result=driver.obtain_published_baseline(root/'baseline',GitHub(),10*1024*1024)
            self.assertEqual((result/'release-manifest.json').read_bytes(),(f.root/'release-manifest.json').read_bytes())
            for name in f.index['files']:self.assertEqual(file_entry(result/name),file_entry(f.root/name))
            path=downloads/'SHA256SUMS';path.write_text('forged checksums\n')
            with self.assertRaises(ValueError):driver.obtain_published_baseline(root/'substituted',GitHub(),10*1024*1024)

class HostedPublishIntegrationTests(unittest.TestCase):
    def test_publish_then_same_run_anonymous_gate_uses_exact_frozen_closure(self):
        self.assertIsNotNone(driver)
        import contextlib,hashlib,os,shutil
        from test_online import OnlineTests
        from test_publish import Client
        from test_staging import MemoryStore
        from source_delivery_fixture import entry
        import distribution,staging
        fixture=OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);candidate=root/'candidate';candidate.mkdir();shutil.copytree(fixture.f.root,candidate/'release');distribution.prepare_downloads(candidate/'release',candidate/'downloads')
            store=MemoryStore();proof={'repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'122','run_attempt':'1','actor_id':'7','workflow_revision':'b'*40,'revision':'a'*40,'version':'0.1.0','kind':'qualified'}
            frozen=staging.stage_directory(candidate,proof,store)
            approved=entry((candidate/'downloads/publication-files.json').read_bytes())['sha256']
            owner={'id':7,'login':'RogelioRomo'};repository={'id':42,'full_name':'RogelioRomo/ratefreak'}
            ctx={'actor':'RogelioRomo','triggering_actor':'RogelioRomo','actor_id':'7','repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','workflow_sha':'b'*40,'sha':'b'*40}
            class GitHub:
                def producer_receipt(self,selected):
                    if selected['kind']=='qualified':return {'format':1,'digest':frozen['digest'],'provenance':proof}
                    return json.loads((publish_temp/'ratefreak-delivery/producer-receipt.json').read_text())
                def get(self,path):
                    current='/123/' in path
                    return {'id':123 if current else 122,'run_attempt':1,'head_sha':'b'*40,'path':'.github/workflows/release-registry.yml','event':'workflow_dispatch','head_branch':'main','status':'in_progress' if current else 'completed','conclusion':None if current else 'success','repository':repository,'head_repository':repository,'actor':owner,'triggering_actor':owner}
            class Publisher(Client):
                def __init__(self,path):super().__init__(candidate/'release',fixture.f.manifest);self.path=path
                def record(self,value):super().record(value);self.path.write_text(json.dumps(value))
            publisher=[]
            def make_publisher(path):value=Publisher(path);publisher.append(value);return value
            def resolve(root,*args):
                if args[0]=='show':return '0.1.0'
                return 'a'*40
            profile={'format':1,'measurement':{'revision':'a'*40,'method':'fixture controlled peak','measured_at':'2026-11-30'},'candidate_bytes':10000000,'source_bytes':10000000,'baseline_bytes':10000000,'build_workspace_bytes':10000000}
            publish_temp=root/'publish';publish_temp.mkdir();anon_temp=root/'anon';anon_temp.mkdir();output=root/'output'
            environment={'GITHUB_TOKEN':'ephemeral','GITHUB_ACTOR':'RogelioRomo','RUNNER_TEMP':str(publish_temp),'STORAGE_PROFILE':json.dumps(profile),'CANDIDATE_TAG':'v0.1.0','CANDIDATE_DIGEST':frozen['digest'],'APPROVED_INVENTORY_SHA256':approved,'GITHUB_OUTPUT':str(output)}
            summaries=[]
            with patch.dict(os.environ,environment),patch.object(driver,'context',return_value=(ctx,repository,owner)),patch.object(driver,'GitHub',return_value=GitHub()),patch.object(driver,'GhcrStore',return_value=store) as store_factory,patch.object(driver,'git',side_effect=resolve),patch.object(driver.subprocess,'run'),patch.object(driver,'docker_credentials',return_value=contextlib.nullcontext()),patch.object(driver,'DockerPublisher',side_effect=make_publisher),patch.object(driver,'summary',side_effect=summaries.append):
                driver.main('publish')
                digest=output.read_text().strip().split('=',1)[1]
                os.environ['RUNNER_TEMP']=str(anon_temp);os.environ['PUBLICATION_DIGEST']=digest
                images={v['descriptor']['digest']:v['inspection'] for v in publisher[0].remotes.values()}
                def inspect(reference):return images[reference.partition('@')[2]]
                with patch.object(driver,'inspect_pull',side_effect=inspect):driver.main('anonymous')
                self.assertTrue(summaries[-1]['anonymous_full_digest_pulls'])
                self.assertEqual(summaries[-1]['publication_digest'],digest)
                self.assertEqual(store_factory.call_args.args,('ghcr.io/rogelioromo/ratefreak-review',))
                self.assertEqual(store_factory.call_args.kwargs,{})
                retained=publish_temp/'ratefreak-delivery/candidate'
                published_proof=json.loads((publish_temp/'ratefreak-delivery/producer-receipt.json').read_text())['provenance']
                stable_run={'id':123,'run_attempt':1,'head_sha':'b'*40,'path':'.github/workflows/release-registry.yml','event':'workflow_dispatch','head_branch':'main','status':'completed','conclusion':'success','repository':repository,'head_repository':repository,'actor':owner,'triggering_actor':owner}
                class PublishedGitHub:
                    def get(self,path):
                        if path.endswith('/releases/latest'):return {'tag_name':'v0.1.0','draft':False,'prerelease':False,'assets':[{'id':9,'name':'SHA256SUMS','size':(retained/'combined-downloads/SHA256SUMS').stat().st_size}]}
                        return stable_run
                    def download(self,asset,path,maximum):path.write_bytes((retained/'combined-downloads/SHA256SUMS').read_bytes())
                    def producer_receipt(self,selected):raise AssertionError('Published baseline must outlive the review artifact.')
                driver.origin(published_proof,PublishedGitHub(),repository,owner,digest=digest,published_baseline=retained)
                (retained/'online/image-configs/api.json').write_text('{}')
                with self.assertRaises(ValueError):driver.origin(published_proof,PublishedGitHub(),repository,owner,digest=digest,published_baseline=retained)

class NewReleaseVersionTests(unittest.TestCase):
    def test_initial_cloud_build_cannot_target_published_010_or_011_versions(self):
        self.assertIsNotNone(driver)
        self.assertTrue(hasattr(driver,'validate_new_release'),'new release version gate missing')
        for version in ['0.1.0','0.1.1','0.1.1+online','0.1.1-rc.2']:
            with self.subTest(version=version),self.assertRaises(ValueError):driver.validate_new_release(version)
        for version in ['0.1.2','0.1.2-rc.1','0.2.0','1.0.0']:self.assertEqual(driver.validate_new_release(version),version)

class ProducerReceiptTests(unittest.TestCase):
    def test_origin_rejects_another_envelope_claiming_the_same_genuine_run(self):
        import inspect
        from test_workflows import RegistryTrustTests
        trust=RegistryTrustTests();trust.setUp()
        proof={'repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','actor_id':'7','workflow_revision':'a'*40,'revision':'b'*40,'version':'0.1.2','kind':'qualified'}
        genuine='sha256:'+'c'*64;substitution='sha256:'+'d'*64
        class GitHub:
            def get(self,path):return trust.run
            def producer_receipt(self,selected):return {'format':1,'digest':genuine,'provenance':proof}
        self.assertIn('digest',inspect.signature(driver.origin).parameters,'origin must bind the actual digest to an independent receipt')
        driver.origin(proof,GitHub(),trust.repository,trust.owner,digest=genuine)
        with self.assertRaises(ValueError):driver.origin(proof,GitHub(),trust.repository,trust.owner,digest=substitution)
        with self.assertRaises(ValueError):driver.origin({**proof,'kind':'publication'},GitHub(),trust.repository,trust.owner,digest=genuine)

    def test_producer_receipt_is_bounded_and_bound_to_the_authenticated_artifact(self):
        import hashlib,zipfile
        from test_staging import PROVENANCE
        self.assertTrue(hasattr(driver.GitHub,'producer_receipt'),'independent producer receipt retrieval is missing')
        value={'format':1,'digest':'sha256:'+'c'*64,'provenance':PROVENANCE}
        raw=io.BytesIO()
        with zipfile.ZipFile(raw,'w') as archive:archive.writestr('producer-receipt.json',json.dumps(value))
        zipped=raw.getvalue()
        artifact={'id':5,'name':'delivery-receipt-123-1','expired':False,'size_in_bytes':len(zipped),'digest':'sha256:'+hashlib.sha256(zipped).hexdigest(),'workflow_run':{'id':123,'repository_id':42,'head_repository_id':42,'head_branch':'main','head_sha':'a'*40}}
        client=driver.GitHub('ephemeral')
        def retrieve(row,body=zipped):
            def open_request(request,**kwargs):
                if '/actions/artifacts?' in request.full_url:return io.BytesIO(json.dumps({'total_count':1,'artifacts':[row]}).encode())
                self.assertEqual(request.full_url,'https://api.github.com/repos/RogelioRomo/ratefreak/actions/artifacts/5/zip')
                if request.get_header('Accept')!='application/vnd.github+json':
                    raise driver.urllib.error.HTTPError(request.full_url,415,'Unsupported Accept header',{},None)
                return io.BytesIO(body)
            with patch.object(client.opener,'open',side_effect=open_request):return client.producer_receipt(PROVENANCE)
        self.assertEqual(retrieve(artifact),value)
        for changes in [{'expired':True},{'name':'delivery-receipt-123-2'},{'size_in_bytes':65537},{'workflow_run':{**artifact['workflow_run'],'id':124}},{'workflow_run':{**artifact['workflow_run'],'head_sha':'b'*40}},{'digest':'sha256:'+'d'*64}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):retrieve({**artifact,**changes})
        # No extraction: a huge compressed JSON or an unexpected archive member is refused.
        for filename,data in [('producer-receipt.json','x'*4097),('../escape','{}')]:
            raw=io.BytesIO()
            with zipfile.ZipFile(raw,'w',compression=zipfile.ZIP_DEFLATED) as archive:archive.writestr(filename,data)
            bad=raw.getvalue();row={**artifact,'size_in_bytes':len(bad),'digest':'sha256:'+hashlib.sha256(bad).hexdigest()}
            with self.subTest(filename=filename),self.assertRaises(ValueError):retrieve(row,bad)

    def test_published_baseline_does_not_depend_on_expired_review_artifacts(self):
        import inspect
        from test_workflows import RegistryTrustTests
        trust=RegistryTrustTests();trust.setUp()
        proof={'repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','actor_id':'7','workflow_revision':'a'*40,'revision':'b'*40,'version':'0.1.2','kind':'publication'}
        class GitHub:
            def get(self,path):return trust.run
            def producer_receipt(self,selected):raise AssertionError('A published baseline must use retained published bytes, not expiring review artifacts.')
        self.assertIn('published_baseline',inspect.signature(driver.origin).parameters,'retained releases need independent published checksum validation')
        with patch.object(driver,'verify_published_baseline') as published,patch.object(driver,'validate_online_publication') as closure,patch.object(Path,'is_dir',return_value=True):
            driver.origin(proof,GitHub(),trust.repository,trust.owner,digest='sha256:'+'c'*64,published_baseline=Path('/retained'))
        published.assert_called_once();closure.assert_called_once()


class DockerPushRecoveryTests(unittest.TestCase):
    def exercise(self,results,manifests):
        import os,contextlib
        events=[]
        def run(command,**kwargs):
            if command[2]=='tag':return driver.subprocess.CompletedProcess(command,0)
            events.append('push');code,output=results.pop(0)
            if kwargs.get('stdout') is not None:kwargs['stdout'].write(output.encode())
            if kwargs.get('check') and code:raise driver.subprocess.CalledProcessError(code,command)
            return driver.subprocess.CompletedProcess(command,code)
        def manifest(tag):events.append('inspect');return manifests.pop(0)
        from unittest.mock import Mock
        store=Mock();store.manifest.side_effect=manifest
        environment={'GITHUB_ACTOR':'RogelioRomo','GITHUB_TOKEN':'ephemeral'}
        with patch.dict(os.environ,environment),patch.object(driver.subprocess,'run',side_effect=run),patch.object(driver,'GhcrStore',return_value=store),patch('time.sleep'),contextlib.redirect_stdout(io.StringIO()):
            driver.DockerPublisher(Path('unused')).push('postgres','ratefreak-postgres:0.1.2','ghcr.io/rogelioromo/ratefreak-postgres:0.1.2')
        return events

    def test_unknown_blob_retries_only_after_confirming_absent_version(self):
        self.assertEqual(self.exercise([(1,'unknown blob\n'),(0,'pushed\n')],[None]),['push','inspect','push'])

    def test_visible_version_stops_push_replay_for_caller_identity_validation(self):
        self.assertEqual(self.exercise([(1,'unknown blob\n')],[b'present manifest']),['push','inspect'])

    def test_other_push_errors_fail_without_replay(self):
        with self.assertRaises(driver.subprocess.CalledProcessError):self.exercise([(1,'denied\n')],[])

    def test_missing_blob_recovery_is_bounded(self):
        with self.assertRaises(driver.subprocess.CalledProcessError):self.exercise([(1,'unknown blob\n')]*3,[None,None])
