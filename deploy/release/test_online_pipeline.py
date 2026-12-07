"""Online publication consumes authenticated source metadata, never source payloads."""
import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch
import test_online
import online_delivery as delivery
import source_delivery
from online import archive_name
from distribution import file_entry
from test_staging import PROVENANCE


class NativePublicationTests(unittest.TestCase):
    def setUp(self):
        self.f=test_online.OnlineTests();self.f.setUp();self.addCleanup(self.f.doCleanups);self.f.package()
        self.sources=self.f.root/'sources'
        source_delivery.prepare_online_sources(self.f.f.root,self.f.out,
            self.f.root/'delivery-tools-source.tar.gz',self.sources,access_mode='authenticated-draft')
        for name in self.f.f.index['files']:(self.sources/name).unlink()
        (self.sources/'delivery-tools-source.tar.gz').unlink()
        self.original={'format':1,'digest':'sha256:'+'a'*64,'provenance':{**PROVENANCE,'kind':'qualified','version':'0.1.0','revision':'a'*40}}
        self.source_proof={'format':1,'digest':'sha256:'+'b'*64,'provenance':{**PROVENANCE,'kind':'sources','version':'0.1.0','revision':'a'*40}}
        self.output=self.f.root/'publication'

    def prepare(self):
        return delivery.prepare(self.f.out,self.f.root/archive_name(self.f.f.manifest),self.output,
            qualification=self.original,sources=self.sources,source_proof=self.source_proof,
            approved_source_sha256=file_entry(self.sources/'source-delivery-receipt.json')['sha256'],
            mappings=self.f.receipt)

    def test_publication_is_closed_and_needs_only_source_metadata(self):
        with patch.object(source_delivery,'reconstructed_sources',side_effect=AssertionError('dependency payload access')):
            result=self.prepare()
            self.assertEqual(delivery.validate(self.output)['version'],'0.1.0')
        self.assertLess(result['bytes'],25*1024*1024)
        self.assertFalse((self.output/'offline-publication-files.json').exists())
        self.assertFalse((self.output/'source-downloads.json').exists())
        qualification=json.loads((self.output/'packaging-qualification.json').read_text())
        self.assertEqual(qualification['operator_sha256'],file_entry(self.f.out/'delivery-tools.json')['sha256'])
        self.assertEqual(qualification['source_proof'],self.source_proof)
        self.assertEqual(qualification['original_qualification'],self.original)

    def test_new_candidate_build_provenance_is_retained_without_claiming_app_acceptance(self):
        self.original['provenance']['kind']='candidate'
        self.prepare()
        receipt=json.loads((self.output/'packaging-qualification.json').read_text())
        self.assertEqual(receipt['original_qualification'],self.original)
        self.assertEqual(receipt['hosted_acceptance'],'pending separate exact-installer qualification')
        self.assertEqual(delivery.validate(self.output)['revision'],'a'*40)

    def test_unrelated_source_provenance_cannot_replace_candidate_or_qualified_build(self):
        self.original['provenance']['kind']='sources'
        with self.assertRaises(ValueError):self.prepare()
        self.assertFalse(self.output.exists())

    def test_exported_publication_cli_needs_no_offline_or_checkout_modules(self):
        import subprocess,sys
        self.prepare()
        script=self.f.out/'deploy/release/bundle.py'
        result=subprocess.run([sys.executable,'-E','-s',str(script),'verify-online-publication',str(self.output)],
            cwd=self.f.root,capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertFalse((self.f.out/'deploy/release/distribution.py').exists())
        self.assertFalse((self.f.out/'deploy/release/image_transport.py').exists())
        self.assertFalse((self.f.out/'deploy/release/online_adoption.py').exists())

    def test_absent_or_mismatched_receipt_fails_before_creating_publication(self):
        path=self.sources/'source-delivery-receipt.json'
        receipt=json.loads(path.read_text());receipt['operator_sha256']='f'*64;path.write_text(json.dumps(receipt))
        with self.assertRaises(ValueError):self.prepare()
        self.assertFalse(self.output.exists())
        path.unlink()
        with self.assertRaises((ValueError,OSError)):self.prepare()
        self.assertFalse(self.output.exists())

    def test_old_qualification_cannot_qualify_altered_operator_hash(self):
        self.prepare()
        path=self.output/'packaging-qualification.json';receipt=json.loads(path.read_text())
        receipt['operator_sha256']='f'*64;path.write_text(json.dumps(receipt))
        index=self.output/'online-publication.json';inventory=json.loads(index.read_text())
        inventory['files'][path.name]=file_entry(path);index.write_text(json.dumps(inventory))
        with self.assertRaises(ValueError):delivery.validate(self.output)

    def test_wrong_source_approval_or_provenance_fails_closed(self):
        self.source_proof['provenance']['revision']='b'*40
        with self.assertRaises(ValueError):self.prepare()
        self.assertFalse(self.output.exists())

    def test_source_producer_commit_must_match_exported_operator_commit(self):
        self.source_proof['provenance']['workflow_revision']='b'*40
        with self.assertRaisesRegex(ValueError,'operator commit'):self.prepare()
        self.assertFalse(self.output.exists())


class RetiredProducerCommandsTests(unittest.TestCase):
    def test_retired_operations_refuse_before_any_github_access(self):
        import registry_workflow as driver
        for operation in ('finalize','publish','anonymous'):
            with self.subTest(operation=operation),patch.object(driver,'GitHub',side_effect=AssertionError('GitHub reached')):
                with self.assertRaises(ValueError):driver.main(operation)

class MetadataArchiveTests(unittest.TestCase):
    def test_archive_prepared_installer_without_source_or_legacy_inputs(self):
        import shutil
        import online
        fixture=test_online.OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        original=fixture.package()
        # The routine packager receives only the closed, validated native tree.
        shutil.rmtree(fixture.f.root)
        (fixture.root/'delivery-tools-source.tar.gz').unlink()
        destination=fixture.root/'routine'
        destination.mkdir()
        with patch.object(source_delivery,'reconstructed_sources',side_effect=AssertionError('payload access')):
            result=online.package_online(fixture.out,destination)
        self.assertEqual(result['sha256'],original['sha256'])
        online.validate_online_archive(fixture.out,destination/result['name'])
        with self.assertRaises(FileExistsError):online.package_online(fixture.out,destination)

    def test_invalid_prepared_tree_fails_before_archive_creation(self):
        import online
        fixture=test_online.OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.package()
        (fixture.out/'deploy/self-host/ratefreak.py').write_text('changed')
        destination=fixture.root/'routine'
        with self.assertRaises(ValueError):online.package_online(fixture.out,destination)
        self.assertFalse(destination.exists())

class NativeProducerTests(unittest.TestCase):
    setUp=NativePublicationTests.setUp
    def stage_sources(self):
        import shutil
        from staging import stage_directory
        from test_staging import MemoryStore
        seed=self.f.root/'seed';seed.mkdir()
        shutil.copytree(self.f.out,seed/'online')
        (seed/'metadata').mkdir()
        for name in delivery.SOURCE_METADATA:shutil.copyfile(self.sources/name,seed/'metadata'/name)
        (seed/'original-qualification.json').write_text(json.dumps(self.original))
        store=MemoryStore()
        receipt=stage_directory(seed,self.source_proof['provenance'],store)
        return seed,store,receipt

    def test_routine_publish_restores_small_seed_and_checks_exact_five_digests(self):
        import os
        import registry_workflow as driver
        _,store,receipt=self.stage_sources()
        work=self.f.root/'job';work.mkdir()
        env={'SOURCES_DIGEST':receipt['digest'],
             'APPROVED_SOURCE_RECEIPT_SHA256':file_entry(self.sources/'source-delivery-receipt.json')['sha256']}
        with patch.dict(os.environ,env),patch.object(driver,'origin'), \
                patch.object(driver,'verify_online_images',return_value=self.f.receipt) as images:
            result=driver.publish_online_delivery(work,self.f.root,store,None,{},None,None,dict(self.source_proof['provenance']))
        self.assertEqual(result['provenance']['kind'],'publication')
        images.assert_called_once()
        self.assertEqual(delivery.validate(work/'online-publication')['version'],'0.1.0')

    def test_missing_approval_precedes_remote_image_access(self):
        import os
        import registry_workflow as driver
        _,store,receipt=self.stage_sources()
        work=self.f.root/'job';work.mkdir()
        env={'SOURCES_DIGEST':receipt['digest'],'APPROVED_SOURCE_RECEIPT_SHA256':'f'*64}
        with patch.dict(os.environ,env),patch.object(driver,'origin'), \
                patch.object(driver,'verify_online_images',side_effect=AssertionError('runtime accessed')):
            with self.assertRaisesRegex(ValueError,'owner approval'):
                driver.publish_online_delivery(work,self.f.root,store,None,{},None,None,dict(self.source_proof['provenance']))

    def test_source_payload_in_seed_is_rejected_without_downloading_it(self):
        import os
        import registry_workflow as driver
        from staging import stage_directory
        seed,store,_=self.stage_sources()
        (seed/'metadata/dependency-sources-001.tar.gz').write_bytes(b'payload must stay separate')
        receipt=stage_directory(seed,{**self.source_proof['provenance'],'run_attempt':'2'},store)
        calls=[];original=store.blob
        def blob(row,target):
            calls.append(row['digest']);original(row,target)
        store.blob=blob
        forbidden='sha256:'+file_entry(seed/'metadata/dependency-sources-001.tar.gz')['sha256']
        work=self.f.root/'job';work.mkdir()
        with patch.dict(os.environ,{'SOURCES_DIGEST':receipt['digest'],'APPROVED_SOURCE_RECEIPT_SHA256':'f'*64}),patch.object(driver,'origin'):
            with self.assertRaises(ValueError):driver.publish_online_delivery(work,self.f.root,store,None,{},None,None,dict(self.source_proof['provenance']))
        self.assertNotIn(forbidden,calls)

class SourceUploadTests(unittest.TestCase):
    setUp=NativePublicationTests.setUp
    def test_all_asset_conflicts_are_checked_before_upload(self):
        from source_delivery import upload_online_sources
        directory=self.sources
        # Restore fixture source payloads for the separate full operation.
        import shutil
        for name in self.f.f.index['files']:shutil.copyfile(self.f.f.root/name,directory/name)
        shutil.copyfile(self.f.root/'delivery-tools-source.tar.gz',directory/'delivery-tools-source.tar.gz')
        uploaded=[]
        class Client:
            def draft_release(self,version):return {'id':17,'draft':True,'tag_name':'v'+version,'assets':[{'name':'delivery-tools-source.tar.gz','size':1,'digest':'sha256:'+'f'*64}]}
            def upload(self,version,path):uploaded.append(path.name)
        with self.assertRaisesRegex(ValueError,'conflict'):upload_online_sources(Client(),directory,self.f.out)
        self.assertEqual(uploaded,[])

    def test_exact_existing_assets_are_reused_and_draft_remains_unpublished(self):
        from source_delivery import upload_online_sources
        import shutil
        for name in self.f.f.index['files']:shutil.copyfile(self.f.f.root/name,self.sources/name)
        shutil.copyfile(self.f.root/'delivery-tools-source.tar.gz',self.sources/'delivery-tools-source.tar.gz')
        assets=[];uploaded=[]
        class Client:
            def draft_release(self,version):return {'id':17,'draft':True,'tag_name':'v'+version,'assets':list(assets)}
            def upload(self,version,path):
                row=file_entry(path);uploaded.append(path.name)
                assets.append({'name':path.name,'size':row['bytes'],'digest':'sha256:'+row['sha256']})
        client=Client()
        with patch.object(source_delivery,'reconstructed_sources',side_effect=AssertionError('repeat full source unpacking')):
            receipt=upload_online_sources(client,self.sources,self.f.out)
        self.assertEqual(receipt['access_mode'],'authenticated-draft')
        self.assertEqual(len(uploaded),len(assets))
        uploaded.clear();upload_online_sources(client,self.sources,self.f.out)
        self.assertEqual(uploaded,[])

class SourceProducerTests(unittest.TestCase):
    def test_explicit_source_operation_uploads_then_stages_only_small_receipt(self):
        import os
        import shutil
        import registry_workflow as driver
        import staging
        from test_staging import MemoryStore
        from image_transport import archive_proof
        fixture=test_online.OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.package()
        store=MemoryStore();original={**PROVENANCE,'kind':'qualified','version':'0.1.0','revision':'a'*40}
        old=fixture.root/'qualified';old.mkdir();shutil.copytree(fixture.f.root,old/'release')
        retained=staging.stage_directory(old,original,store)
        root=fixture.root/'repository';evidence=root/'docs/release-evidence/2026-12-02-online-only-packaging';evidence.mkdir(parents=True)
        record={'version':'0.1.0','revision':'a'*40,'original_qualification':{'digest':retained['digest']},
                'dependency_index':file_entry(fixture.f.root/'sources-manifest.json'),
                'packs':fixture.f.index['files'],'total_pack_bytes':sum(r['bytes'] for r in fixture.f.index['files'].values()),**fixture.receipt}
        (evidence/'source-retention.json').write_text(json.dumps(record))
        # The original real release has format-1 supplement metadata. This small
        # fixture's archive supplies equivalent frozen runtime identities.
        from delivery_tools import RUNTIME_FILES
        operator=json.loads((fixture.out/'delivery-tools.json').read_text())
        proofs={role:archive_proof(fixture.f.root/image['file'],image,fixture.f.manifest)
                for group in fixture.receipt for role,image in fixture.f.manifest[group].items()}
        uploaded=[]
        def build(repository,revision,candidate,runtime,output):
            self.assertEqual(runtime,operator['runtime_files'])
            shutil.copytree(fixture.root/'prepared-operator',output)
            shutil.copyfile(fixture.root/'prepared-tooling-source.tar.gz',output.parent/'delivery-tools-source.tar.gz')
        work=fixture.root/'source-job';work.mkdir()
        with patch.dict(os.environ,{'CANDIDATE_DIGEST':retained['digest']}),patch.object(driver,'origin'), \
                patch('online_adoption.qualified_inputs',return_value=(fixture.f.manifest,proofs)), \
                patch('delivery_tools.build_online_tools',side_effect=build), \
                patch.object(driver,'verify_online_images',return_value=fixture.receipt), \
                patch.object(source_delivery,'upload_online_sources',side_effect=[ValueError('source upload refused'),None]):
            failed=fixture.root/'failed-source-job';failed.mkdir()
            with self.assertRaisesRegex(ValueError,'source upload refused'):
                driver.prepare_online_source_delivery(failed,root,store,None,{'workflow_sha':'a'*40},None,None,
                    {**original,'run_id':'455'})
            self.assertNotIn('sources-455-1',store.manifests)
            self.assertFalse((failed/'sources').exists())
            receipt=driver.prepare_online_source_delivery(work,root,store,None,{'workflow_sha':'a'*40},None,None,
                {**original,'run_id':'456'})
        envelope=staging.read_inventory(receipt['digest'],store)
        self.assertEqual(envelope['provenance']['kind'],'sources')
        self.assertLess(sum(row['size'] for row in envelope['files'].values()),25*1024*1024)
        self.assertFalse(any('dependency-sources-' in name or name.endswith('delivery-tools-source.tar.gz') for name in envelope['files']))
        source_receipt=json.loads((work/'sources/metadata/source-delivery-receipt.json').read_text())
        self.assertEqual({name:{k:r[k] for k in ('sha256','bytes')} for name,r in source_receipt['assets'].items() if name in fixture.f.index['files']},fixture.f.index['files'])

class FrozenDescriptorTests(unittest.TestCase):
    def test_actual_descriptor_verifier_keeps_every_frozen_mapping(self):
        import registry_workflow as driver
        from test_online_delivery import LazyRuntimePublicationTests
        fixture=LazyRuntimePublicationTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        fixture.fixture.receipt={g:{r:{**i,'manifest_digest':fixture.remotes[r]['descriptor']['digest']}
                                   for r,i in fixture.fixture.receipt[g].items()} for g in ('images','reference_images')}
        fixture.fixture.package()
        import online
        document=online.validate_online(fixture.fixture.out)
        with patch.object(driver,'GhcrStore',side_effect=lambda repository,**kwargs:repository), \
                patch.object(driver,'remote_image',side_effect=lambda repository,*args:fixture.remotes[repository.rsplit('-',1)[1]]):
            self.assertEqual(driver.verify_online_images(document,{},fixture.fixture.out),fixture.fixture.receipt)
            changed=copy.deepcopy(document);changed['images']['api']['manifest_digest']='sha256:'+'f'*64
            with self.assertRaises(ValueError):driver.verify_online_images(changed,{},fixture.fixture.out)
