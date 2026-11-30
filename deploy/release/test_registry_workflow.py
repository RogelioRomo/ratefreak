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

class NewReleaseVersionTests(unittest.TestCase):
    def test_initial_cloud_build_cannot_target_published_010_or_011_versions(self):
        self.assertIsNotNone(driver)
        self.assertTrue(hasattr(driver,'validate_new_release'),'new release version gate missing')
        for version in ['0.1.0','0.1.1','0.1.1+online','0.1.1-rc.2']:
            with self.subTest(version=version),self.assertRaises(ValueError):driver.validate_new_release(version)
        for version in ['0.1.2','0.1.2-rc.1','0.2.0','1.0.0']:self.assertEqual(driver.validate_new_release(version),version)
