"""Committed intake identities gate new-candidate sources before any network write."""
import copy
from contextlib import ExitStack, nullcontext
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import delivery_tools
from distribution import file_entry
import native_release
from prepare import SOURCE_SCOPES
from source_delivery import reconstructed_sources, validate_source_receipt
import test_native_candidate


class NativeIntakeTests(unittest.TestCase):
    def setUp(self):
        self.proof={'version':'0.1.3','revision':'a'*40}
        self.digest='sha256:'+'b'*64
        self.record={'format':1,**self.proof,'candidate_digest':self.digest,
            'source_assets':[{'id':'123','sha256':'c'*64}]}

    def validate(self,record):
        from native_release import validate_intake
        return validate_intake(record,self.proof,self.digest)

    def test_exact_committed_source_asset_identity_and_checksum_are_selected(self):
        self.assertEqual(self.validate(self.record),('123','c'*64))

    def test_changed_release_or_candidate_is_rejected(self):
        for key,value in [('version','0.1.2'),('revision','d'*40),('candidate_digest','sha256:'+'e'*64)]:
            record=copy.deepcopy(self.record);record[key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):self.validate(record)

    def test_duplicate_assets_and_unbounded_intake_are_rejected(self):
        for assets in [[],self.record['source_assets']*2,self.record['source_assets']*33,
                       [{'id':'123','sha256':'not-a-hash'}]]:
            record=copy.deepcopy(self.record);record['source_assets']=assets
            with self.subTest(assets=len(assets)),self.assertRaises(ValueError):self.validate(record)


class NativeSourceOperationTests(unittest.TestCase):
    def setUp(self):
        self.fixture=test_native_candidate.NativeCandidateTests()
        self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        temporary=tempfile.TemporaryDirectory();self.addCleanup(temporary.cleanup)
        self.base=Path(temporary.name);self.repo=self.base/'repo';self.repo.mkdir()
        self.work=self.base/'work';self.work.mkdir()
        source=Path(__file__).resolve().parents[2]
        for name in delivery_tools.ONLINE_FILES-delivery_tools.GENERATED:
            path=self.repo/name;path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes((source/name).read_bytes())
        self.proof={'version':self.fixture.candidate['version'],
            'revision':self.fixture.candidate['revision'],'kind':'sources',
            'repository':'RogelioRomo/ratefreak','repository_id':'1',
            'run_id':'2','run_attempt':'1','actor_id':'3','workflow_revision':'a'*40}
        self.digest='sha256:'+'b'*64
        self.intake={'format':1,**{k:self.proof[k] for k in ('version','revision')},
            'candidate_digest':self.digest,'source_assets':[{'id':'123','sha256':'c'*64}]}
        self.intake_path=self.repo/'docs/releases'/(self.proof['version']+'-inputs.json')
        self.intake_path.parent.mkdir(parents=True);self.intake_path.write_text(json.dumps(self.intake))
        def git(*args):
            return subprocess.check_output(['git','-C',str(self.repo),*args],text=True).strip()
        git('init','-q');git('add','.')
        git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','source')
        self.proof['workflow_revision']=git('rev-parse','HEAD')
        self.context={'workflow_sha':self.proof['workflow_revision']}

    def import_materials(self,github,ids,hashes,version,owner,maximum,destination):
        with reconstructed_sources(self.fixture.f.f.root) as (_,materials):
            shutil.copytree(materials,destination/'sources')
        path=destination/'sources/coverage.json';coverage=json.loads(path.read_text())
        coverage['format']=1
        for role,row in coverage['images'].items():row['scopes']=sorted(SOURCE_SCOPES[role])
        path.write_text(json.dumps(coverage))
        return []

    def operation(self):
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,{'CANDIDATE_DIGEST':self.digest,
                'STORAGE_PROFILE':json.dumps({'source_bytes':100_000_000})}))
            stack.enter_context(patch('registry_workflow.origin'))
            stack.enter_context(patch('registry_workflow.import_source_assets',side_effect=self.import_materials))
            stack.enter_context(patch('registry_workflow.docker_credentials',return_value=nullcontext()))
            stack.enter_context(patch('registry_workflow.summary'))
            self.network_read=stack.enter_context(patch('staging.read_inventory',return_value={
                'provenance':{**self.proof,'kind':'candidate'}}))
            stack.enter_context(patch('staging.restore_directory',side_effect=lambda digest,output,store:
                shutil.copytree(self.fixture.f.f.root,output)))
            publication=self.publication=stack.enter_context(patch('registry.publish_images',return_value=self.fixture.f.receipt))
            upload=self.upload=stack.enter_context(patch('source_delivery.upload_online_sources'))
            stage=stack.enter_context(patch('staging.stage_directory',return_value={'staged':True}))
            result=native_release.prepare_sources(self.work,self.repo,None,None,self.context,None,None,self.proof)
            return result,publication,upload,stage

    def test_source_operation_exports_exact_operator_and_metadata_only_envelope(self):
        result,publication,upload,stage=self.operation()
        self.assertEqual(result,{'staged':True})
        publication.assert_called_once();upload.assert_called_once();stage.assert_called_once()
        seed,provenance,_=stage.call_args.args
        self.assertEqual(provenance,self.proof)
        self.assertEqual({p.name for p in seed.iterdir()},
                         {'metadata','online','original-qualification.json'})
        original=json.loads((seed/'original-qualification.json').read_text())
        self.assertEqual(original,{'format':1,'digest':self.digest,
                                  'provenance':{**self.proof,'kind':'candidate'}})
        receipt=validate_source_receipt(seed/'metadata',seed/'online')
        self.assertEqual(receipt['operator_sha256'],file_entry(seed/'online/delivery-tools.json')['sha256'])
        self.assertEqual(receipt['candidate']['revision'],self.proof['revision'])
        index=json.loads((seed/'online/sources-manifest.json').read_text())
        self.assertEqual({k:index['materials']['delivery-tools.json'][k] for k in ('sha256','bytes')},
                         file_entry(seed/'online/delivery-tools.json'))
        forbidden={'installation.tar.gz','release-manifest.json','api.tar.gz','web.tar.gz',
                   'tools.tar.gz','postgres.tar.gz','caddy.tar.gz','delivery-tools-source.tar.gz'}
        for path in seed.rglob('*'):
            self.assertFalse(path.name in forbidden or path.name.startswith('dependency-sources-'),str(path))
        self.assertTrue((self.work/'source-assets/delivery-tools-source.tar.gz').is_file())

    def test_native_source_archive_needs_runtime_files_without_legacy_loader(self):
        # Current online-only Git exports deliberately omit the retired loader.
        from source_delivery_fixture import unpack
        archive=self.fixture.f.f.root/'installation.tar.gz'
        payload=unpack(archive.read_bytes())
        del payload['deploy/self-host/release_bundle.py']
        archive.write_bytes(delivery_tools.deterministic_source(payload))
        self.fixture.candidate['files']['installation.tar.gz']=file_entry(archive)
        (self.fixture.f.f.root/'candidate-manifest.json').write_text(json.dumps(self.fixture.candidate))
        result,publication,upload,stage=self.operation()
        self.assertEqual(result,{'staged':True})
        publication.assert_called_once();upload.assert_called_once();stage.assert_called_once()

    def test_changed_committed_intake_stops_before_network_access(self):
        self.intake['candidate_digest']='sha256:'+'d'*64
        self.intake_path.write_text(json.dumps(self.intake))
        with self.assertRaisesRegex(ValueError,'Committed source intake'):
            self.operation()
        self.network_read.assert_not_called()
        self.assertFalse((self.work/'sources').exists())

    def test_changed_candidate_stops_before_publication_or_source_upload(self):
        (self.fixture.f.f.root/'RELEASE-NOTES.md').write_text('changed after build')
        with self.assertRaises(ValueError):
            self.operation()
        self.publication.assert_not_called();self.upload.assert_not_called()
        self.assertFalse((self.work/'sources').exists())
