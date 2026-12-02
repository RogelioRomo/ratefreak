"""Online acquisition preserves existing selection/migration state on failure."""
import contextlib
import copy
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'release'))
import ratefreak as cli
import online
try:
    import online_release as acquisition
except ModuleNotFoundError:
    acquisition = None


class OnlineReleaseTests(unittest.TestCase):
    def setUp(self):
        spec = importlib.util.spec_from_file_location('online_fixture_tests',
            Path(__file__).resolve().parents[1] / 'release/test_online.py')
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.fixture = module.OnlineTests()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.package()
        self.bundle = self.fixture.out
        self.document = online.validate_online(self.bundle)
        self.root = self.fixture.root / 'instance'
        cli.initialize(self.root, 'https://reader.example', False)
        self.old = {'format': 2, 'images': {r: {'id': 'sha256:' + 'f' * 64,
            'tag': 'ratefreak-' + r + ':0.0.9'} for r in ['api', 'web', 'tools']},
            'reference_images': {r: {'id': 'sha256:' + 'e' * 64,
            'tag': 'ratefreak-' + r + ':0.0.9'} for r in ['postgres', 'caddy']}}
        cli.write_state(self.root / 'release-selection.json', self.old)
        cli.write_state(self.root / 'migrated.json', {'accepted': 'previous'})
        self.before = {name: (self.root / name).read_bytes() for name in ['release-selection.json', 'migrated.json']}
        self.loaded = {}
        self.pulls = []
        self.tags = []
        self.inspections = []
        self.commands = []
        self.fail_pull = None
        self.bad_role = None
        self.fail_tag = None
        self.race = None
        self.records = {r:{**image,'tag':acquisition.local_tag(r,image)} for r,image in (self.document['images']|self.document['reference_images']).items()}
        self.references = {r: image['repository'] + '@' + image['manifest_digest'] for r, image in self.records.items()}

    def metadata(self, role):
        image = self.records[role]
        raw = json.loads((self.bundle / ('image-configs/' + role + '.json')).read_text())
        result = {'Id': image['local_id'], 'Architecture': 'amd64', 'Os': 'linux',
            'RootFS': {'Type': 'layers', 'Layers': image['diff_ids']}, 'Config': raw['config']}
        if self.bad_role == role: result['Id'] = 'sha256:' + '0' * 64
        return result

    def inspect(self, reference):
        self.inspections.append(reference)
        if self.race and reference == self.records[self.race]['tag'] and len(self.pulls) == 5:
            return {'Id': 'sha256:' + '0' * 64}
        value=self.loaded.get(reference)
        if value is None and reference.startswith('sha256:'):
            value=next((v for v in self.loaded.values() if v.get('Id')==reference),None)
        return copy.deepcopy(value)

    def pull(self, reference):
        role = next(r for r, value in self.references.items() if value == reference)
        self.pulls.append(reference)
        if self.fail_pull == role: raise RuntimeError('registry unavailable or private image')
        self.loaded[reference] = self.metadata(role)

    def tag(self, source, target):
        if self.fail_tag == target: raise KeyboardInterrupt()
        self.tags.append((source, target))
        self.loaded[target] = copy.deepcopy(self.loaded[source])

    def test_registry_descriptor_ids_become_execution_selection_not_producer_evidence(self):
        original=self.metadata
        def descriptor_metadata(role):
            value=original(role);value['Id']=self.records[role]['manifest_digest'];return value
        self.metadata=descriptor_metadata
        selection=self.acquire()
        for role in ['api','web','tools']:
            self.assertEqual(selection['images'][role]['id'],self.records[role]['manifest_digest'])
            self.assertEqual(selection['producer_images'][role],self.records[role]['qualified_archive_id'])
        cli.activate_selection(self.root,selection)
        with patch.object(cli.subprocess,'run',side_effect=self.fake_run):
            self.assertEqual(cli.backup_release_images(self.root),selection['producer_images'])

    def test_online_store_does_not_block_fresh_offline_instance_or_backup_identity(self):
        original=self.metadata
        def descriptor_metadata(role):
            value=original(role);value['Id']=self.records[role]['manifest_digest'];return value
        self.metadata=descriptor_metadata;online_selection=self.acquire()
        from release_bundle import load_bundle
        from image_identity import verified_producer_images
        frozen=self.fixture.f.manifest
        def load(path):
            role=path.name.removesuffix('.tar.gz')
            image=(frozen['images']|frozen['reference_images'])[role]
            self.loaded[image['tag']]=self.fixture.f.inspect(image['tag'])
        offline=load_bundle(self.fixture.f.root,self.inspect,load)
        self.assertEqual(verified_producer_images(offline,self.inspect),online_selection['producer_images'])
        for role,image in (frozen['images']|frozen['reference_images']).items():
            self.assertNotEqual(online_selection['images' if role in frozen['images'] else 'reference_images'][role]['tag'],image['tag'])
        again=self.acquire()
        self.assertEqual(verified_producer_images(again,self.inspect),offline['producer_images'])

    def test_backup_identity_binding_rejects_tampered_producer_claim(self):
        selection=self.acquire();cli.activate_selection(self.root,selection)
        selection['producer_images']['api']='sha256:'+'f'*64
        cli.write_state(self.root/'release-selection.json',selection)
        with patch.object(cli.subprocess,'run',side_effect=self.fake_run),self.assertRaises(ValueError):cli.backup_release_images(self.root)

    def acquire(self):
        self.assertIsNotNone(acquisition, 'online acquisition is not implemented')
        return acquisition.pull_release(self.bundle, self.inspect, self.pull, self.tag)

    def preserved(self):
        for name, raw in self.before.items(): self.assertEqual((self.root / name).read_bytes(), raw)

    def fake_run(self, command, **kwargs):
        self.commands.append(command)
        if command[:3] == ['docker', 'image', 'inspect']:
            metadata = self.inspect(command[-1])
            return subprocess.CompletedProcess(command, 0 if metadata else 1,
                stdout=json.dumps([metadata]) if metadata else '', stderr='')
        if command[:2] == ['docker', 'pull']:
            self.assertEqual(command[:4], ['docker', 'pull', '--platform', 'linux/amd64'])
            try:
                self.pull(command[-1])
            except RuntimeError:
                raise subprocess.CalledProcessError(1,command) from None
            return subprocess.CompletedProcess(command, 0, stdout='')
        if command[:3] == ['docker', 'image', 'tag']:
            self.tag(command[-2], command[-1])
            return subprocess.CompletedProcess(command, 0, stdout='')
        if 'compose' in command and 'config' in command:
            services = {s: {'image': self.old[key][r]['id']} for key, mappings in [
                ('images', {'api': 'api', 'web': 'web', 'tools': 'tools', 'migrate': 'tools', 'storage-init': 'tools'}),
                ('reference_images', {'postgres': 'postgres', 'caddy': 'caddy'})] for s, r in mappings.items()}
            return subprocess.CompletedProcess(command, 0, stdout=json.dumps({'services': services}))
        if command[-4:] == ['ps', '--all', '--format', 'json']:
            return subprocess.CompletedProcess(command, 0, stdout='[]')
        raise AssertionError('Unexpected Docker operation: ' + repr(command))

    def run_cli(self):
        argv = ['ratefreak.py', '--instance-dir', str(self.root), 'pull-release', '--bundle', str(self.bundle)]
        with patch.object(sys, 'argv', argv), patch('subprocess.run', side_effect=self.fake_run), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            return cli.main()

    def assert_same_release_selection(self,result):
        for key,value in self.fixture.f.manifest.items():
            if key in ('images','reference_images'):
                self.assertEqual({r:{**image,'tag':value[r]['tag']} for r,image in result[key].items()},value)
                for r,image in result[key].items():self.assertEqual(image['tag'],self.records[r]['tag'])
            else:self.assertEqual(result[key],value)
        self.assertEqual(result['mode'],'online')
        self.assertEqual(result['producer_images'],{role:image['id'] for role,image in self.fixture.f.manifest['images'].items()})

    def test_valid_five_image_acquisition_returns_verified_execution_selection(self):
        result = self.acquire()
        self.assert_same_release_selection(result)
        self.assertEqual(set(self.pulls), set(self.references.values()))
        self.assertEqual(len(self.tags), 5)
        self.assertEqual({target for _, target in self.tags}, {r['tag'] for r in self.records.values()})
        self.preserved()

    def test_invalid_local_metadata_triggers_no_docker_command(self):
        (self.bundle / 'online-release.json').write_text('{}')
        self.assertEqual(self.run_cli(), 1)
        self.assertEqual(self.commands, [])
        self.preserved()

    def test_fifth_pull_failure_preserves_selection_and_migration_without_tagging(self):
        # Role order must be stable and include Caddy even with external ingress.
        self.fail_pull = 'caddy'
        with self.assertRaises(RuntimeError): self.acquire()
        self.assertEqual(len(self.pulls), 5)
        self.assertEqual(self.tags, [])
        self.preserved()

    def test_bad_identity_and_existing_tag_conflict_abort(self):
        self.bad_role = 'tools'
        with self.assertRaises(ValueError): self.acquire()
        self.assertEqual(self.tags, [])
        self.preserved()
        self.bad_role = None
        self.loaded.clear()
        self.pulls.clear()
        self.loaded[self.records['caddy']['tag']] = {'Id': 'sha256:' + '0' * 64}
        with self.assertRaises(ValueError): self.acquire()
        self.assertEqual(self.pulls, [])
        self.preserved()

    def test_recheck_tag_conflicts_after_full_acquisition_before_any_tagging(self):
        self.race = 'caddy'
        with self.assertRaises(ValueError): self.acquire()
        self.assertEqual(len(self.pulls), 5)
        self.assertEqual(self.tags, [])
        self.preserved()

    def test_interrupted_tagging_retry_reuses_images_and_matching_unselected_tags(self):
        self.fail_tag = self.records['tools']['tag']
        with self.assertRaises(KeyboardInterrupt): self.acquire()
        self.assertEqual(len(self.pulls), 5)
        self.assertEqual(len(self.tags), 2)
        self.preserved()
        self.fail_tag = None
        self.assert_same_release_selection(self.acquire())
        self.assertEqual(len(self.pulls), 5)
        self.assertEqual(len(self.tags), 5)

    def test_cli_activates_complete_selection_and_invalidates_migration_acceptance(self):
        self.assertEqual(self.run_cli(), 0)
        selected = json.loads((self.root / 'release-selection.json').read_text())
        self.assert_same_release_selection(selected)
        self.assertFalse((self.root / 'migrated.json').exists())
        self.assertEqual(cli.selected_images(self.root), {r: v['id'] for r, v in selected['images'].items()})
        self.assertEqual(cli.selected_reference_images(self.root), {r: v['id'] for r, v in selected['reference_images'].items()})
        forbidden = {'start', 'up', 'migrate', 'build', 'prune'}
        self.assertFalse(any(forbidden.intersection(command) for command in self.commands))

    def test_cli_failed_fifth_digest_preserves_instance_state(self):
        self.fail_pull = 'caddy'
        self.assertEqual(self.run_cli(), 1)
        self.assertEqual(len(self.pulls), 5)
        self.assertEqual(self.tags, [])
        self.preserved()

    def test_cli_requires_stopped_writers_before_pulling(self):
        original = self.fake_run
        def running(command, **kwargs):
            if command[-4:] == ['ps', '--all', '--format', 'json']:
                return subprocess.CompletedProcess(command, 0,
                    stdout='[{"Service":"api","State":"running"}]')
            return original(command, **kwargs)
        argv = ['ratefreak.py', '--instance-dir', str(self.root), 'pull-release', '--bundle', str(self.bundle)]
        with patch.object(sys, 'argv', argv), patch('subprocess.run', side_effect=running), \
                contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(cli.main(), 1)
        self.assertEqual(self.pulls, [])
        self.preserved()

    def test_operator_lock_blocks_all_docker_work(self):
        with cli.instance_lock(self.root): self.assertEqual(self.run_cli(), 1)
        self.assertEqual(self.commands, [])
        self.preserved()

    def test_pulled_runtime_config_platform_and_layers_are_checked(self):
        for field, value in [('Config', {}), ('Architecture', 'arm64'),
                ('RootFS', {'Type': 'layers', 'Layers': ['sha256:' + 'd' * 64]})]:
            self.loaded = {reference: self.metadata(role) for role, reference in self.references.items()}
            self.loaded[self.references['api']][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError): self.acquire()
            self.preserved()


if __name__ == '__main__': unittest.main()
