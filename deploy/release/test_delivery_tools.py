"""Native tooling is an exact Git export with frozen runtime file identities."""
import copy
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
import delivery_tools as tools


class DeliveryToolsTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.repo=self.root/'repo';self.repo.mkdir()
        source=Path(__file__).resolve().parents[2]
        for name in tools.ONLINE_FILES-tools.GENERATED:
            target=self.repo/name;target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes((source/name).read_bytes())
        self.git('init','-q');self.git('add','.');self.git('-c','user.name=Fixture','-c','user.email=fixture@example.invalid','commit','-qm','trusted source')
        self.revision=self.git('rev-parse','HEAD').strip()
        self.candidate={'version':'0.1.2','revision':'a'*40,'platform':'linux/amd64',
            'images':{r:{'id':'sha256:'+'1'*64} for r in ('api','web','tools')},
            'reference_images':{r:{'id':'sha256:'+'2'*64} for r in ('postgres','caddy')}}
        self.frozen={name:tools.entry((self.repo/name).read_bytes()) for name in tools.RUNTIME_FILES}
        self.out=self.root/'first/operator'

    def git(self,*args):return subprocess.check_output(['git','-C',str(self.repo),*args],text=True)
    def build(self):return tools.build_online_tools(self.repo,self.revision,self.candidate,self.frozen,self.out)

    def test_exact_git_export_is_deterministic_and_application_identity_stays_frozen(self):
        metadata=self.build()
        self.assertEqual(metadata['maintainer_revision'],self.revision)
        self.assertEqual((self.out/'SOURCE_REVISION').read_bytes(),b'a'*40+b'\n')
        self.assertEqual((self.out/'MAINTAINER_REVISION').read_bytes(),self.revision.encode()+b'\n')
        other=self.root/'second/operator'
        tools.build_online_tools(self.repo,self.revision,self.candidate,self.frozen,other)
        self.assertEqual((self.out.parent/'delivery-tools-source.tar.gz').read_bytes(),(other.parent/'delivery-tools-source.tar.gz').read_bytes())
        tools.validate_online_export(metadata,self.out,self.candidate)
        self.assertFalse((self.out/'deploy/self-host/release_bundle.py').exists())

    def test_changed_or_missing_tool_and_runtime_mount_fail(self):
        metadata=self.build()
        for name in ('deploy/self-host/ratefreak.py','deploy/self-host/entrypoint.py'):
            path=self.out/name;original=path.read_bytes();path.write_bytes(b'changed')
            with self.assertRaises(ValueError):tools.validate_online_export(metadata,self.out,self.candidate)
            path.write_bytes(original)
        (self.out/'LICENSE').unlink()
        with self.assertRaises(ValueError):tools.validate_online_export(metadata,self.out,self.candidate)

    def test_packaged_entrypoints_work_without_checkout_imports(self):
        self.build()
        for script in ['deploy/self-host/ratefreak.py','deploy/release/bundle.py']:
            result=subprocess.run(['python3','-E','-s',str(self.out/script),'--help'],cwd='/tmp',text=True,capture_output=True)
            self.assertEqual(result.returncode,0,result.stderr)

    def test_acceptance_uses_exact_exported_operator_and_rejects_byte_changes(self):
        self.build()
        # The qualification copy contains exactly exported tools, no metadata.
        import shutil
        target=self.root/'qualification';shutil.copytree(self.out,target);(target/'delivery-tools.json').unlink()
        spec=importlib.util.spec_from_file_location('packaged_acceptance',Path(__file__).with_name('acceptance.py'))
        acceptance=importlib.util.module_from_spec(spec);spec.loader.exec_module(acceptance)
        acceptance.configure_operator(target,self.out/'delivery-tools.json')
        self.assertEqual(acceptance.operator.PACKAGE,target/'deploy/self-host')
        self.assertEqual(acceptance.OPERATOR_PROOF['maintainerRevision'],self.revision)
        (target/'deploy/self-host/ratefreak.py').write_text('changed')
        with self.assertRaises(ValueError):acceptance.configure_operator(target,self.out/'delivery-tools.json')

    def test_candidate_or_generated_revision_substitution_is_rejected(self):
        metadata=self.build()
        for change in [lambda m:m.update(maintainer_revision='b'*40),
                       lambda m:m['candidate'].update(revision='b'*40)]:
            altered=copy.deepcopy(metadata);change(altered)
            with self.assertRaises(ValueError):tools.validate_online_export(altered,self.out,self.candidate)
