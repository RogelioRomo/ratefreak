import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import prepare
import registry_workflow as driver
from runner_storage import CapacityPolicy
from versioning import read_identity


class TaggedBuildTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)/'repo'; self.root.mkdir()
        self.git('init', '-q'); self.git('config', 'user.name', 'Fixture'); self.git('config', 'user.email', 'fixture@example.invalid')
        (self.root/'web').mkdir(); (self.root/'docs/releases').mkdir(parents=True)
        (self.root/'VERSION').write_text('0.1.2\n')
        (self.root/'web/package.json').write_text('{"version":"0.1.2"}\n')
        (self.root/'application.txt').write_text('reviewed application')
        (self.root/'docs/releases/0.1.2.md').write_text('# 0.1.2\n'+''.join('## '+name+'\nFixture.\n' for name in ['Changes','Upgrade','Migrations','Recovery','Known issues']))
        self.git('add', '.'); self.git('commit', '-qm', 'reviewed source'); self.git('tag', 'v0.1.2')
        self.revision = self.git('rev-parse', 'HEAD')
        (self.root/'docs/measurement.md').write_text('new maintainer evidence')
        self.git('add', '.'); self.git('commit', '-qm', 'measurement tooling')
        self.workflow_revision = self.git('rev-parse', 'HEAD')
        self.scratch = Path(self.temp.name)/'scratch'; self.scratch.mkdir()

    def git(self, *args):
        return subprocess.check_output(['git','-C',str(self.root),*args], text=True).strip()

    def test_older_reviewed_tag_builds_exact_source_without_changing_main_or_tag(self):
        self.assertTrue(hasattr(driver, 'tagged_build_source'), 'tagged source checkout is missing')
        with driver.tagged_build_source(self.root, 'v0.1.2', self.workflow_revision, self.scratch) as source:
            self.assertEqual(read_identity(source, 'v0.1.2')['revision'], self.revision)
            self.assertFalse((source/'docs/measurement.md').exists())
            self.assertEqual(self.git('rev-parse','HEAD'), self.workflow_revision)
        self.assertFalse(source.exists())
        self.assertEqual(self.git('rev-parse','refs/tags/v0.1.2'), self.revision)
        self.assertNotIn(str(source), self.git('worktree', 'list', '--porcelain'))

    def test_changed_application_inputs_are_rejected_before_creating_checkout(self):
        self.assertTrue(hasattr(driver, 'tagged_build_source'), 'tag admission is missing')
        (self.root/'application.txt').write_text('different application')
        self.git('add', '.'); self.git('commit','-qm','changed application')
        with self.assertRaisesRegex(ValueError, 'build inputs'):
            with driver.tagged_build_source(self.root,'v0.1.2',self.git('rev-parse','HEAD'),self.scratch):
                self.fail('unreviewed build source admitted')
        self.assertEqual(list(self.scratch.iterdir()), [])

    def test_host_archive_validator_fix_is_allowed_but_runtime_inputs_are_rejected(self):
        path = self.root/'deploy/self-host'; path.mkdir(parents=True)
        (path/'release_bundle.py').write_text('# trusted host archive validator fix')
        (path/'test_reference_selection.py').write_text('# host archive regression test')
        self.git('add', '.'); self.git('commit', '-qm', 'host archive validator')
        with driver.tagged_build_source(self.root, 'v0.1.2', self.git('rev-parse', 'HEAD'), self.scratch):
            pass
        for name in ['entrypoint.py', 'api.Dockerfile']:
            with self.subTest(name=name):
                (path/name).write_text('changed runtime input')
                self.git('add', '.'); self.git('commit', '-qm', 'runtime change')
                with self.assertRaisesRegex(ValueError, 'build inputs'):
                    with driver.tagged_build_source(self.root, 'v0.1.2', self.git('rev-parse', 'HEAD'), self.scratch):
                        self.fail('runtime change admitted')
                (path/name).unlink()
                self.git('add', '.'); self.git('commit', '-qm', 'restore runtime input')

    def test_checkout_is_removed_on_build_failure(self):
        self.assertTrue(hasattr(driver, 'tagged_build_source'), 'tagged source cleanup is missing')
        with self.assertRaisesRegex(RuntimeError,'build failed'):
            with driver.tagged_build_source(self.root,'v0.1.2',self.workflow_revision,self.scratch) as source:
                raise RuntimeError('build failed')
        self.assertFalse(source.exists())
        self.assertEqual(self.git('rev-parse','HEAD'), self.workflow_revision)

    def test_missing_or_unrelated_tag_cannot_be_used(self):
        self.assertTrue(hasattr(driver, 'tagged_build_source'), 'tag ancestry admission is missing')
        orphan=self.git('commit-tree',self.git('rev-parse','HEAD^{tree}'),'-m','unrelated source')
        self.git('tag','v0.2.0',orphan)
        for tag in ['v9.9.9', '--detach', 'v0.2.0']:
            with self.subTest(tag=tag), self.assertRaises((ValueError, subprocess.CalledProcessError)):
                with driver.tagged_build_source(self.root, tag, self.workflow_revision, self.scratch):
                    self.fail('invalid tag admitted')

    def test_tag_verification_uses_trusted_main_driver_on_tagged_source(self):
        profile=Path(self.temp.name)/'profile.json'
        profile.write_text(json.dumps({'format':1,'measurement':{'revision':self.revision,'method':'fixture','measured_at':'2026-11-30'},'candidate_bytes':1,'source_bytes':1,'baseline_bytes':1,'build_workspace_bytes':1}))
        capacity=CapacityPolicy(profile,Path(self.temp.name)/'receipt.json')
        calls=[]
        def verify(command, *args, **kwargs):
            calls.append(command)
            raise RuntimeError('verification intercepted before any image build')
        # The actual clean tagged source provides identity/notes; only external
        # Docker inspection and the verification subprocess boundary are replaced.
        self.git('checkout','--detach','-q','v0.1.2')
        with patch.object(prepare,'require_unused_image_tag'), patch.object(prepare,'run',side_effect=verify):
            with self.assertRaisesRegex(RuntimeError,'verification intercepted'):
                prepare.prepare(self.root,'v0.1.2',Path(self.temp.name)/'candidate',capacity=capacity,builder='fixture',scratch=self.scratch)
        command=calls[0]
        self.assertEqual(Path(command[1]),Path(prepare.__file__).resolve().with_name('verify.py'))
        self.assertIn('--repository',command)
        self.assertEqual(command[command.index('--repository')+1],str(self.root))
