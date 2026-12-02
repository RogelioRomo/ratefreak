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

    def test_tooling_revision_and_source_binding_cannot_be_substituted(self):
        self.build();metadata=json.loads((self.out/'delivery-tools.json').read_text());metadata['maintainer_revision']='b'*40
        (self.out/'delivery-tools.json').write_text(json.dumps(metadata))
        with self.assertRaises(ValueError):tools.validate(self.out,self.candidate)
