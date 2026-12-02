import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from source_delivery_fixture import tar_bytes,unpack,entry
try:
    import delivery_tools as tools
except ModuleNotFoundError:
    tools=None

class DeliveryToolsTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(tools,'trusted operator supplement missing')
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.repo=self.root/'repo';self.repo.mkdir()
        source=Path(__file__).resolve().parents[2]
        for name in tools.GIT_FILES:
            target=self.repo/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((source/name).read_bytes())
        self.git('init','-q');self.git('add','.');self.git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','trusted source')
        self.revision=self.git('rev-parse','HEAD').strip()
        self.candidate={'version':'0.1.2','revision':'a'*40,'platform':'linux/amd64','images':{r:{'id':'sha256:'+'1'*64} for r in ('api','web','tools')},'reference_images':{r:{'id':'sha256:'+'2'*64} for r in ('postgres','caddy')}}
        self.out=self.root/'out';self.out.mkdir();self.original=self.out/'installation.tar.gz'
        self.original.write_bytes(tar_bytes({name:(self.repo/name).read_bytes() for name in tools.RUNTIME_FILES}))
        self.candidate['files']={'installation.tar.gz':entry(self.original.read_bytes())}
    def git(self,*args):return subprocess.check_output(['git','-C',str(self.repo),*args],text=True)
    def build(self):return tools.build(self.repo,self.revision,self.candidate,self.out)
    def test_exact_git_export_is_deterministic_and_application_identity_stays_frozen(self):
        metadata=self.build();payload=tools.validate(self.out,self.candidate)
        self.assertEqual(payload['SOURCE_REVISION'],b'a'*40+b'\n');self.assertEqual(payload['MAINTAINER_REVISION'],self.revision.encode()+b'\n')
        self.assertEqual(metadata['maintainer_revision'],self.revision)
        other=self.root/'other';other.mkdir();(other/'installation.tar.gz').write_bytes(self.original.read_bytes())
        tools.build(self.repo,self.revision,self.candidate,other)
        self.assertEqual((self.out/'delivery-tools.tar.gz').read_bytes(),(other/'delivery-tools.tar.gz').read_bytes())
        tools.verify_trusted_export(self.repo,self.revision,self.out,self.candidate)
        self.assertEqual((self.out/'delivery-tools.tar.gz').read_bytes(),(self.out/'delivery-tools-source.tar.gz').read_bytes())
    def test_tamper_extra_missing_and_changed_runtime_mount_fail(self):
        self.build();original=(self.out/'delivery-tools.tar.gz').read_bytes();payload=unpack(original)
        for changed in [{**payload,'extra.py':b'x'},{k:v for k,v in payload.items() if k!='LICENSE'},{**payload,'deploy/self-host/ratefreak.py':b'changed'}]:
            (self.out/'delivery-tools.tar.gz').write_bytes(tar_bytes(changed))
            with self.assertRaises(ValueError):tools.validate(self.out,self.candidate)
        (self.out/'delivery-tools.tar.gz').write_bytes(original)
        self.original.write_bytes(tar_bytes({name:b'changed' for name in tools.RUNTIME_FILES}))
        with self.assertRaises(ValueError):tools.validate(self.out,self.candidate)
    def test_packaged_entrypoints_work_without_checkout_imports(self):
        self.build();target=self.root/'isolated';tools.extract_trusted(self.repo,self.revision,self.out,self.candidate,target)
        for script in ['deploy/self-host/ratefreak.py','deploy/release/bundle.py']:
            result=subprocess.run(['python3','-E','-s',str(target/script),'--help'],cwd='/tmp',text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)
    def test_acceptance_uses_exact_exported_operator_and_rejects_byte_changes(self):
        import importlib.util
        self.build();target=self.root/'isolated';tools.extract_trusted(self.repo,self.revision,self.out,self.candidate,target)
        spec=importlib.util.spec_from_file_location('packaged_acceptance',Path(__file__).with_name('acceptance.py'))
        acceptance=importlib.util.module_from_spec(spec);spec.loader.exec_module(acceptance)
        acceptance.configure_operator(target,self.out/'delivery-tools.json')
        self.assertEqual(acceptance.operator.PACKAGE,target/'deploy/self-host')
        self.assertEqual(acceptance.OPERATOR_PROOF['maintainerRevision'],self.revision)
        (target/'deploy/self-host/ratefreak.py').write_text('changed')
        with self.assertRaises(ValueError):acceptance.configure_operator(target,self.out/'delivery-tools.json')

    def test_full_offline_source_online_and_download_closures_share_operator(self):
        import hashlib
        from source_delivery_fixture import DeliveryFixture
        from image_identity import archive_proof,execution_selection
        from source_delivery import validate_release
        from distribution import prepare_downloads
        from online import package_online,validate_online
        from test_online import OnlineTests
        fixture=OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups)
        f=fixture.f;self.candidate=f.manifest
        # Frozen runtime mounts must remain byte-identical to the trusted export.
        tools.build(self.repo,self.revision,f.manifest,f.root)
        for name in tools.ARTIFACTS:f.artifact(name,(f.root/name).read_bytes())
        for name in tools.SOURCE_FILES:
            f.materials[name]=(f.root/name).read_bytes()
        f.pack()
        groups=('images','reference_images');proofs={};inspections={}
        for group in groups:
            for role,image in f.manifest[group].items():
                proofs[role]=archive_proof(f.root/image['file'],image,f.manifest);inspections[role]=f.inspect(image['tag'])
        record=execution_selection(f.manifest,proofs,inspections)
        baseline=copy.deepcopy(f.manifest);baseline['revision']='b'*40;prior_proofs={};prior_inspect={}
        for group in groups:
            for role,image in baseline[group].items():
                config=json.loads(proofs[role]['config']);config['config']['Labels']['org.opencontainers.image.revision']='b'*40
                raw=json.dumps(config);image['id']='sha256:'+hashlib.sha256(raw.encode()).hexdigest()
                prior_proofs[role]={'format':1,'producer_id':image['id'],'config':raw,'root':None,'nodes':{}}
                prior_inspect[role]={**inspections[role],'Id':image['id'],'Config':config['config']}
        prior=execution_selection(baseline,prior_proofs,prior_inspect)
        raw=json.dumps({'format':1,'candidate':record,'baseline':prior}).encode();f.artifact('execution-identities.json',raw)
        f.artifact('baseline-images.json',json.dumps(prior['producer_images']).encode())
        f.artifact('baseline-reference-images.json',json.dumps(prior['producer_reference_images']).encode())
        metadata=(f.root/'delivery-tools.json').read_bytes()
        for name,prefix in [('fresh-acceptance.tar.gz','fresh-acceptance'),('acceptance.tar.gz','acceptance')]:
            members=unpack((f.root/name).read_bytes());leaf=prefix+'/acceptance.json';receipt=json.loads(members[leaf])
            receipt.update(execution_identities_sha256=hashlib.sha256(raw).hexdigest(),observedCandidateImages=record['producer_images'],observedReferenceImages=record['producer_reference_images'],operatorTooling={'maintainerRevision':self.revision,'deliveryToolsMetadataSha256':hashlib.sha256(metadata).hexdigest()})
            if prefix=='acceptance':receipt.update(baselineImages=prior['producer_images'],baselineReferenceImages=prior['producer_reference_images'],observedBaselineImages=prior['producer_images'],observedBaselineReferenceImages=prior['producer_reference_images'])
            members[leaf]=json.dumps(receipt).encode();f.artifact(name,tar_bytes(members))
        f.save();validate_release(f.root)
        downloads=self.root/'downloads'
        with self.assertRaises(ValueError):prepare_downloads(f.root,downloads)
        # An interrupted attempt must not reserve the next attempt's receipt.
        stale=f.root.parent/'operator-acquisition.json';stale.write_text('retained interrupted receipt')
        first=f.root.parent/'operator-acquisition-first.json'
        first.write_text(json.dumps(tools.acquisition_record(f.root)))
        import shutil
        from unittest.mock import patch
        shutil.rmtree(downloads)
        with patch('distribution.package_installation',side_effect=OSError('interrupted downloads')),self.assertRaises(OSError):
            prepare_downloads(f.root,downloads,acquisition_receipt=first)
        self.assertFalse((downloads/'publication-files.json').exists())
        second=f.root.parent/'operator-acquisition-second.json'
        second.write_bytes(first.read_bytes())
        retry=self.root/'retry-downloads'
        prepare_downloads(f.root,retry,acquisition_receipt=second)
        self.assertEqual((retry/'operator-acquisition.json').read_bytes(),second.read_bytes())
        self.assertEqual(stale.read_text(),'retained interrupted receipt')
        self.assertTrue(first.is_file())
        self.assertTrue((retry/'delivery-tools.tar.gz').is_file())
        fixture.package();validate_online(fixture.out)
        self.assertEqual((fixture.out/'deploy/self-host/ratefreak.py').read_bytes(),(self.repo/'deploy/self-host/ratefreak.py').read_bytes())
        self.assertEqual((fixture.out/'MAINTAINER_REVISION').read_text().strip(),self.revision)
        proof_path=fixture.out/'image-archives/api.json';proof=json.loads(proof_path.read_text())
        descriptor=json.dumps({'schemaVersion':2,'config':{'digest':proof['producer_id']},'annotations':{'forged':'serialization'}})
        value='sha256:'+hashlib.sha256(descriptor.encode()).hexdigest()
        proof.update(root={'digest':value},nodes={value:descriptor})
        proof_path.write_text(json.dumps(proof));inventory=json.loads((fixture.out/'online-files.json').read_text());inventory['files']['image-archives/api.json']=entry(proof_path.read_bytes());(fixture.out/'online-files.json').write_text(json.dumps(inventory))
        with self.assertRaisesRegex(ValueError,'frozen archive'):validate_online(fixture.out)

        f.materials['delivery-tools-source.tar.gz']=b'changed';f.pack()
        with self.assertRaises(ValueError):validate_release(f.root)

    def test_tooling_revision_and_source_binding_cannot_be_substituted(self):
        self.build();metadata=json.loads((self.out/'delivery-tools.json').read_text());metadata['maintainer_revision']='b'*40
        (self.out/'delivery-tools.json').write_text(json.dumps(metadata))
        with self.assertRaises(ValueError):tools.validate(self.out,self.candidate)
