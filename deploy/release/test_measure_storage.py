from collections import namedtuple
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import measure_storage
import workflow_checks

Usage = namedtuple('Usage', 'total used free')


class MeasurementTests(unittest.TestCase):
    def test_failed_worker_cleanup_runs_before_temporary_docker_config_is_deleted(self):
        self.assertTrue(hasattr(measure_storage, 'measurement_session'), 'aborted builds need cleanup inside their Docker configuration session')
        with tempfile.TemporaryDirectory() as temporary:
            parent = Path(temporary)
            name = 'ratefreak-release-123-1-aaaaaaaaaaaa'
            scratch = parent/name; scratch.mkdir()
            (scratch/'owner.json').write_text(json.dumps({'builder': name}))
            def docker_remove(command, **kwargs):
                registration = Path(os.environ['DOCKER_CONFIG'])/'builder-registration'
                self.assertTrue(registration.is_file(), 'builder registration must still exist during cleanup')
                registration.unlink()
            with patch.dict(os.environ, RUNNER_TEMP=temporary, GITHUB_RUN_ID='123', GITHUB_RUN_ATTEMPT='1'), patch('subprocess.run', side_effect=docker_remove):
                with self.assertRaisesRegex(RuntimeError, 'worker failed'):
                    with measure_storage.measurement_session():
                        (Path(os.environ['DOCKER_CONFIG'])/'builder-registration').touch()
                        raise RuntimeError('worker failed')
            self.assertFalse(scratch.exists())

    def test_samples_keep_each_filesystem_peak_even_after_space_is_reclaimed(self):
        free = {'root': 900, 'docker': 800}
        tracker = measure_storage.DiskTracker({'root': Path('/'), 'docker': Path('/tmp')}, usage=lambda path: Usage(1000, 0, free['root' if path == Path('/') else 'docker']))
        tracker.sample('initial')
        free.update(root=600, docker=300)
        tracker.sample('build-api')
        free.update(root=850, docker=700)
        tracker.sample('cleanup')
        result = tracker.records
        self.assertEqual(result['root']['minimum_free_bytes'], 600)
        self.assertEqual(result['root']['peak_growth_bytes'], 300)
        self.assertEqual(result['docker']['peak_growth_bytes'], 500)
        self.assertEqual(result['docker']['phases']['build-api']['minimum_free_bytes'], 300)

    def test_duplicate_paths_on_one_filesystem_are_not_counted_twice(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            child = root/'child'; child.mkdir()
            self.assertEqual(len(measure_storage.filesystems([root, child])), 1)

    def test_low_space_refuses_to_start_worker_and_writes_incomplete_report(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); marker = root/'should-not-exist'
            command = [sys.executable, '-c', 'from pathlib import Path; Path('+repr(str(marker))+').touch()']
            report = measure_storage.supervise(command, {'root': root}, root/'report.json', root/'phase', reserve=100, usage=lambda path: Usage(1000, 950, 50))
            self.assertEqual(report['status'], 'insufficient-space')
            self.assertFalse(marker.exists())
            self.assertFalse(report['complete_capacity_profile'])
            self.assertEqual(json.loads((root/'report.json').read_text())['status'], 'insufficient-space')

    def test_worker_failure_and_timeout_cannot_be_reported_as_success(self):
        for script, deadline, want in [('raise SystemExit(3)', 5, 'failed'), ('import time; time.sleep(30)', .03, 'timeout')]:
            with self.subTest(want=want), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                report = measure_storage.supervise([sys.executable, '-c', script], {'root': root}, root/'report.json', root/'phase', reserve=1, timeout=deadline, interval=.01)
                self.assertEqual(report['status'], want)
                self.assertFalse(report['complete_capacity_profile'])

    def test_low_space_during_work_stops_the_running_worker(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary); marker = root/'worker.pid'
            script = 'import os,time; from pathlib import Path; Path('+repr(str(marker))+').write_text(str(os.getpid())); time.sleep(30)'
            report = measure_storage.supervise([sys.executable, '-c', script], {'root': root}, root/'report.json', root/'phase', reserve=100, interval=.01, usage=lambda path: Usage(1000, 0, 50 if marker.exists() else 900))
            self.assertEqual(report['status'], 'insufficient-space')
            with self.assertRaises(ProcessLookupError):
                os.kill(int(marker.read_text()), 0)

    def test_report_size_limit_preserves_an_existing_receipt(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/'report.json'; path.write_text('original')
            with self.assertRaises(ValueError):
                measure_storage.write_report(path, {'oversized': 'x'*32768})
            self.assertEqual(path.read_text(), 'original')

    def test_success_report_is_small_and_does_not_claim_full_release_qualification(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            report = measure_storage.supervise([sys.executable, '-c', 'pass'], {'root': root}, root/'report.json', root/'phase', reserve=1, interval=.01)
            self.assertEqual(report['status'], 'success')
            self.assertFalse(report['complete_capacity_profile'])
            self.assertIn('baseline', ' '.join(report['unmeasured']))
            self.assertLess((root/'report.json').stat().st_size, 32768)


class MeasurementDispatchTests(unittest.TestCase):
    def setUp(self):
        self.repository = {'id': 42, 'full_name': 'RogelioRomo/ratefreak', 'visibility': 'public', 'default_branch': 'main'}
        self.owner = {'id': 7, 'login': 'RogelioRomo'}
        self.context = {'actor': 'RogelioRomo', 'triggering_actor': 'RogelioRomo', 'actor_id': '7', 'repository': 'RogelioRomo/ratefreak', 'repository_id': '42', 'event_name': 'workflow_dispatch', 'ref': 'refs/heads/main', 'sha': 'a'*40, 'workflow_sha': 'a'*40, 'workflow_ref': 'RogelioRomo/ratefreak/.github/workflows/release-registry.yml@refs/heads/main', 'run_id': '123', 'run_attempt': '1', 'billing_verified_until': '2026-12-01'}
        self.run = {'id': 123, 'run_attempt': 1, 'path': '.github/workflows/release-registry.yml', 'event': 'workflow_dispatch', 'head_branch': 'main', 'head_sha': 'a'*40, 'status': 'completed', 'conclusion': 'success', 'repository': self.repository, 'head_repository': self.repository, 'actor': self.owner, 'triggering_actor': self.owner}

    def test_measurement_requires_its_own_explicit_workflow_identity(self):
        path = '.github/workflows/release-measurement.yml'
        context = {**self.context, 'workflow_ref': 'RogelioRomo/ratefreak/'+path+'@refs/heads/main'}
        run = {**self.run, 'path': path}
        result = workflow_checks.validate_registry_dispatch(context, self.repository, self.owner, run, 'a'*40, today='2026-11-30', workflow_path=path)
        self.assertEqual(result['actor_id'], '7')
        with self.assertRaises(ValueError):
            workflow_checks.validate_registry_dispatch(context, self.repository, self.owner, run, 'a'*40, today='2026-11-30')
        with self.assertRaises(ValueError):
            workflow_checks.validate_registry_dispatch(context, self.repository, self.owner, run, 'a'*40, today='2026-11-30', workflow_path='.github/workflows/anything.yml')

    def test_measurement_workflow_rejects_paid_runner_upload_and_missing_owner_guard(self):
        original = Path(__file__).resolve().parents[2]/'.github/workflows/release-measurement.yml'
        self.assertTrue(original.exists(), 'measurement workflow must exist')
        text = original.read_text()
        workflow_checks.check(original)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)/original.name
            for changed in [text.replace('ubuntu-24.04', 'ubuntu-24.04-16core'), text.replace("github.actor == 'RogelioRomo'", 'true'), text+'\n# actions/upload-artifact@'+'a'*40, text.replace('contents: read', 'packages: write')]:
                path.write_text(changed)
                with self.subTest(change=changed[-80:]), self.assertRaises(ValueError):
                    workflow_checks.check(path)
