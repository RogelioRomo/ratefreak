from pathlib import Path
import json
import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch
try:
    import runner_storage as storage
except ModuleNotFoundError:
    storage = None

PROFILE = {'format': 1, 'measurement': {'revision': 'a'*40, 'method': 'disposable runner peak sampling', 'measured_at': '2026-11-30'}, 'candidate_bytes': 100, 'source_bytes': 200, 'baseline_bytes': 300, 'build_workspace_bytes': 400}

class RunnerStorageTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(storage, 'runner capacity and ownership policy is missing')

    def test_capacity_rejects_shortfall_and_records_only_portable_numbers(self):
        with tempfile.TemporaryDirectory() as temporary, patch('runner_storage.shutil.disk_usage', return_value=shutil._ntuple_diskusage(2000, 801, 1199)):
            with self.assertRaisesRegex(ValueError, 'Insufficient'):storage.check_capacity(Path(temporary), 1200)
            self.assertEqual(storage.check_capacity(Path(temporary),1199), {'available_bytes':1199, 'required_bytes':1199})
            for invalid in [True, -1, 0, 1.5]:
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):storage.check_capacity(Path(temporary),invalid)

    def test_measured_budget_has_twenty_percent_headroom_and_survives_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);profile=root/'profile.json';profile.write_text(json.dumps(PROFILE));receipt=root/'receipt.json'
            policy=storage.CapacityPolicy(profile,receipt)
            with patch('runner_storage.shutil.disk_usage', return_value=shutil._ntuple_diskusage(2000,800,1200)):
                policy.check('build',root)
            with patch('runner_storage.shutil.disk_usage', return_value=shutil._ntuple_diskusage(2000,801,1199)):
                with self.assertRaises(ValueError):policy.check('baseline',root)
            record=json.loads(receipt.read_text())
            self.assertEqual(record['required_bytes'],1200)
            self.assertEqual(record['measurements'],PROFILE)
            self.assertEqual([r['phase'] for r in record['checks']],['build','baseline'])
            self.assertEqual([r['sufficient'] for r in record['checks']],[True,False])
            self.assertNotIn(temporary,receipt.read_text())

    def test_budget_requires_measurements_and_rejects_invalid_inputs(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);profile=root/'profile.json'
            for value in [{}, {**PROFILE,'source_bytes':-1}, {**PROFILE,'baseline_bytes':True}, {**PROFILE,'measurement':{}}, {**PROFILE,'extra':1}]:
                profile.write_text(json.dumps(value))
                with self.subTest(value=value),self.assertRaises(ValueError):storage.CapacityPolicy(profile,root/'receipt.json')

    def test_cleanup_is_scoped_even_after_build_failure(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ,{'RUNNER_TEMP':temporary}):
            task=Path(temporary)/'ratefreak-release-123-1-abcdef123456';builder=task.name
            task.mkdir();(task/'owner.json').write_text(json.dumps({'builder':builder}));(task/'partial').write_text('partial')
            neighbor=Path(temporary)/'retained-candidate';neighbor.mkdir();(neighbor/'image').write_text('keep')
            calls=[]
            def execute(command,**kwargs):
                calls.append(command)
                return subprocess.CompletedProcess(command,0)
            with patch('runner_storage.subprocess.run',side_effect=execute):result=storage.cleanup_owned_resources(builder,task)
            self.assertEqual(calls,[['docker','buildx','rm','--force',builder]])
            self.assertFalse(task.exists());self.assertEqual((neighbor/'image').read_text(),'keep')
            self.assertEqual(result,{'builder_removed':True,'scratch_removed':True})

    def test_cleanup_refuses_unowned_paths_global_names_and_symlinks(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ,{'RUNNER_TEMP':temporary}), patch('runner_storage.subprocess.run') as command:
            root=Path(temporary);task=root/'ratefreak-release-123-1-abcdef123456';task.mkdir();(task/'owner.json').write_text(json.dumps({'builder':task.name}))
            for builder,path in [('default',task),(task.name,root),(task.name,root/'other')]:
                with self.subTest(builder=builder,path=path),self.assertRaises(ValueError):storage.cleanup_owned_resources(builder,path)
            link=root/'ratefreak-release-123-1-111111111111';link.symlink_to(task,target_is_directory=True)
            with self.assertRaises(ValueError):storage.cleanup_owned_resources(link.name,link)
            command.assert_not_called();self.assertTrue(task.exists())

    def test_failed_builder_removal_preserves_ownership_for_retry(self):
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ,{'RUNNER_TEMP':temporary}):
            task=Path(temporary)/'ratefreak-release-123-1-abcdef123456';task.mkdir();(task/'owner.json').write_text(json.dumps({'builder':task.name}))
            with patch('runner_storage.subprocess.run',side_effect=subprocess.CalledProcessError(1,['docker'])):
                with self.assertRaises(subprocess.CalledProcessError):storage.cleanup_owned_resources(task.name,task)
            self.assertTrue((task/'owner.json').exists())

if __name__=='__main__':unittest.main()

class BuilderLifecycleTests(unittest.TestCase):
    def test_builder_failure_cleans_only_owned_builder_and_scratch(self):
        self.assertIsNotNone(storage, 'disposable builder lifecycle missing')
        with tempfile.TemporaryDirectory() as temporary, patch.dict(os.environ,{'RUNNER_TEMP':temporary,'GITHUB_RUN_ID':'123','GITHUB_RUN_ATTEMPT':'1'}):
            root=Path(temporary);calls=[]
            def execute(command,**kwargs):
                calls.append(command)
                if command[2]=='create':
                    config=Path(command[command.index('--buildkitd-config')+1]).read_text()
                    self.assertIn('maxUsedSpace',config)
                    self.assertNotIn('registry',config)
                return subprocess.CompletedProcess(command,0)
            with patch('runner_storage.subprocess.run',side_effect=execute):
                with self.assertRaisesRegex(RuntimeError,'build failed'):
                    with storage.disposable_builder() as (builder,scratch):
                        self.assertEqual(builder,scratch.name)
                        raise RuntimeError('build failed')
            self.assertEqual([c[2] for c in calls],['create','rm'])
            self.assertFalse(scratch.exists())
            self.assertEqual(list(root.iterdir()),[])
