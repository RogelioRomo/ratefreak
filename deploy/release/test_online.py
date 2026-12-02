import hashlib
"""An online package is a closed, offline-verifiable metadata/tooling closure."""
import contextlib
import copy
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

from source_delivery_fixture import DeliveryFixture, entry, tar_bytes, unpack
import distribution
import registry
try:
    import online
except ModuleNotFoundError:
    online = None


class OnlineTests(unittest.TestCase):
    def setUp(self):
        self.f = DeliveryFixture()
        self.addCleanup(self.f.cleanup)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.out = self.root / 'online'
        self.receipt = {'images': {}, 'reference_images': {}}
        # These bytes represent the actual first-party tooling frozen in the
        # candidate, rather than allowing the packager to use its current cwd.
        source = Path(__file__).resolve().parents[2]
        tools = {str(p.relative_to(source)): p.read_bytes()
            for folder in ['deploy/self-host', 'deploy/release']
            for p in (source / folder).iterdir()
            if p.is_file() and p.suffix in {'.py', '.yaml', '.sql', '.sh'} and not p.name.startswith('test_')}
        tools.update({'deploy/self-host/Caddyfile': (source / 'deploy/self-host/Caddyfile').read_bytes(),
            'LICENSE': (source / 'LICENSE').read_bytes(), 'VERSION': b'0.1.0\n',
            'SOURCE_REVISION': b'a' * 40 + b'\n'})
        self.f.artifact('installation.tar.gz', tar_bytes(tools))
        self.f.save()
        for key in self.receipt:
            for role, image in self.f.manifest[key].items():
                qualified = registry.qualified_identity(self.f.root / image['file'], image, self.f.manifest)
                self.receipt[key][role] = {'repository': qualified['repository'],
                    'manifest_digest': 'sha256:' + hashlib.sha256(('registry-'+role).encode()).hexdigest(),
                    'config_digest': qualified['config_digest'], 'diff_ids': qualified['diff_ids'],
                    'qualified_archive_id': image['id'], 'local_id': image['id'], 'tag': image['tag']}

    def package(self, target=None):
        self.assertIsNotNone(online, 'online packaging is not implemented')
        return online.package_online(self.f.root, self.receipt, target or self.out)

    def document(self, name):
        return json.loads((self.out / name).read_text())

    def save(self, name, value):
        (self.out / name).write_text(json.dumps(value))
        inventory = self.document('online-files.json')
        inventory['files'][name] = entry((self.out / name).read_bytes())
        (self.out / 'online-files.json').write_text(json.dumps(inventory))

    def test_every_compose_local_file_mount_exists_with_frozen_bytes(self):
        import re
        self.package()
        frozen=unpack((self.f.root/'installation.tar.gz').read_bytes())
        for compose in (self.out/'deploy/self-host').glob('compose*.yaml'):
            for name in re.findall(r'\./([A-Za-z0-9_.-]+):',compose.read_text()):
                mounted=compose.parent/name
                with self.subTest(compose=compose.name,name=name):
                    self.assertTrue(mounted.is_file(),'online installation is missing a Compose file mount')
                    self.assertEqual(mounted.read_bytes(),frozen['deploy/self-host/'+name])

    def test_exact_five_role_schema_and_offline_manifest_copy(self):
        result = self.package()
        doc = online.validate_online(self.out)
        self.assertEqual(set(doc['images']), {'api', 'web', 'tools'})
        self.assertEqual(set(doc['reference_images']), {'postgres', 'caddy'})
        self.assertEqual(set(doc), {'format', 'version', 'revision', 'platform', 'migration',
            'offline_manifest_sha256', 'images', 'reference_images'})
        self.assertEqual((self.out / 'release-manifest.json').read_bytes(),
            (self.f.root / 'release-manifest.json').read_bytes())
        self.assertLess(result['bytes'], 25 * 1024 * 1024)
        with self.assertRaises(ValueError):
            distribution.validate_release(self.out)

    def test_unknown_keys_formats_roles_and_cross_release_identity_are_rejected(self):
        self.package()
        original = self.document('online-release.json')
        for change in [lambda d: d.update(format=2), lambda d: d.update(format=True),
                lambda d: d.update(unexpected=True), lambda d: d.update(version='0.2.0'),
                lambda d: d.update(revision='b' * 40), lambda d: d['images'].pop('tools'),
                lambda d: d['images'].update(extra=d['images']['api']),
                lambda d: d['images']['api'].update(extra=True),
                lambda d: d['images']['api'].update(local_id='sha256:' + 'f' * 64),
                lambda d: d['images']['api'].update(repository='ghcr.io/other/api')]:
            value = copy.deepcopy(original)
            change(value)
            self.save('online-release.json', value)
            with self.subTest(value=value), self.assertRaises(ValueError): online.validate_online(self.out)

    def test_file_inventory_is_closed_and_rejects_unsafe_paths_links_and_duplicates(self):
        self.package()
        inventory = (self.out / 'online-files.json').read_bytes()
        for name in ['../escape', '/absolute', 'a/../b', 'back\\slash']:
            doc = json.loads(inventory)
            doc['files'][name] = entry(b'')
            (self.out / 'online-files.json').write_text(json.dumps(doc))
            with self.subTest(name=name), self.assertRaises(ValueError): online.validate_online(self.out)
        (self.out / 'online-files.json').write_bytes(inventory)
        (self.out / 'extra').write_bytes(b'extra')
        with self.assertRaises(ValueError): online.validate_online(self.out)
        (self.out / 'extra').unlink()
        path = self.out / 'RELEASE-NOTES.md'
        raw = path.read_bytes()
        path.unlink()
        elsewhere = self.root / 'notes'
        elsewhere.write_bytes(raw)
        path.symlink_to(elsewhere)
        with self.assertRaises(ValueError): online.validate_online(self.out)

    def test_malformed_offline_image_path_is_rejected_as_a_validation_error(self):
        self.package()
        offline = self.document('release-manifest.json')
        offline['images']['api']['file'] = []
        self.save('release-manifest.json', offline)
        doc = self.document('online-release.json')
        doc['offline_manifest_sha256'] = entry((self.out / 'release-manifest.json').read_bytes())['sha256']
        self.save('online-release.json', doc)
        with self.assertRaises(ValueError): online.validate_online(self.out)

    def test_duplicate_json_keys_are_rejected(self):
        self.package()
        (self.out / 'online-files.json').write_text('{"format":1,"format":1,"files":{}}')
        with self.assertRaises(ValueError): online.validate_online(self.out)

    def test_tool_evidence_and_source_index_hashes_are_required(self):
        self.package()
        for name in ['deploy/self-host/ratefreak.py', 'sources-manifest.json',
                'reports.tar.gz', 'api-notices.tar.gz', 'image-configs/api.json']:
            path = self.out / name
            original = path.read_bytes()
            path.write_bytes(original + b'changed')
            with self.subTest(name=name), self.assertRaises(ValueError): online.validate_online(self.out)
            path.write_bytes(original)
        # Rehashing a tool in the online inventory cannot detach it from frozen tooling.
        path = self.out / 'deploy/self-host/ratefreak.py'
        path.write_bytes(b'changed')
        self.save(str(path.relative_to(self.out)), b'changed'.decode())
        with self.assertRaises(ValueError): online.validate_online(self.out)

    def test_deterministic_archive_excludes_images_and_dependency_source_packs(self):
        first = self.package()
        second = self.package(self.root / 'second' / 'online')
        self.assertEqual(first['sha256'], second['sha256'])
        path = self.out.parent / first['name']
        with tarfile.open(path, 'r:gz') as archive:
            names = archive.getnames()
            prefix = 'ratefreak-0.1.0-linux-amd64-online'
            self.assertTrue(all(n == prefix or n.startswith(prefix + '/') for n in names))
            self.assertFalse(any(n.endswith('/api.tar.gz') or 'dependency-sources-' in n for n in names))
            self.assertEqual({(m.uid, m.gid, m.mtime, m.uname, m.gname) for m in archive}, {(0, 0, 0, '', '')})
        with self.assertRaises(FileExistsError): self.package()

    def test_verify_online_cli_is_network_and_docker_free(self):
        self.package()
        import bundle
        with patch('subprocess.run', side_effect=AssertionError('no processes')), \
                patch('urllib.request.urlopen', side_effect=AssertionError('no network')):
            with contextlib.redirect_stdout(io.StringIO()): bundle.main(['verify-online', str(self.out)])

    def test_bundled_verifier_runs_from_an_unrelated_working_directory(self):
        self.package()
        result = subprocess.run([sys.executable, str(self.out / 'deploy/release/bundle.py'),
            'verify-online', str(self.out)], cwd=self.root, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('qualification evidence verified', result.stdout)

    def test_unverified_offline_sources_or_bad_mapping_block_packaging(self):
        self.receipt['images']['api']['local_id'] = 'sha256:' + 'f' * 64
        with self.assertRaises(ValueError): self.package()
        self.assertFalse(self.out.exists())
        self.receipt['images']['api']['local_id'] = self.f.manifest['images']['api']['id']
        (self.f.root / 'dependency-sources-001.tar.gz').unlink()
        with self.assertRaises(ValueError): self.package()
        self.assertFalse(self.out.exists())

    def test_final_publication_gate_requires_online_and_binds_original_inventory(self):
        result = self.package()
        downloads = self.root / 'downloads'
        distribution.prepare_downloads(self.f.root, downloads)
        original = (downloads / 'publication-files.json').read_bytes()
        with self.assertRaises(ValueError):
            distribution.validate_online_publication(self.f.root, downloads, self.out)
        staged = self.root / 'combined'
        distribution.prepare_online_downloads(self.f.root, downloads, self.out, staged)
        checked = distribution.validate_online_publication(self.f.root, staged, self.out)
        combined = json.loads((staged / 'online-publication-files.json').read_text())
        self.assertEqual(combined['offline_inventory_sha256'], entry(original)['sha256'])
        self.assertIn(result['name'], (staged / 'SHA256SUMS').read_text())
        self.assertEqual((staged / 'OFFLINE-SHA256SUMS').read_bytes(), (downloads / 'SHA256SUMS').read_bytes())
        self.assertEqual((downloads / 'publication-files.json').read_bytes(), original)
        self.assertIn(result['name'], checked['files'])
        with self.assertRaises(ValueError): distribution.validate_online_publication(self.f.root, downloads, None)
        (staged / result['name']).unlink()
        with self.assertRaises(ValueError): distribution.validate_online_publication(self.f.root, staged, self.out)


    def test_metadata_packaging_needs_no_image_or_dependency_source_archives(self):
        from image_identity import archive_proof
        proofs={role:archive_proof(self.f.root/image['file'],image,self.f.manifest) for key in self.receipt for role,image in self.f.manifest[key].items()}
        for key in self.receipt:
            for image in self.f.manifest[key].values():(self.f.root/image['file']).unlink()
        for path in self.f.root.glob('dependency-sources-*.tar.gz'):path.unlink()
        with patch.object(online,'validate_release',side_effect=AssertionError('must not revalidate source payloads')):
            result=online.package_online(self.f.root,self.receipt,self.out,archive_proofs=proofs)
        self.assertLess(result['bytes'],25*1024*1024)
        self.assertEqual(online.validate_online(self.out)['version'],self.f.manifest['version'])

    def test_metadata_packaging_rejects_changed_proof_and_evidence(self):
        from image_identity import archive_proof
        proofs={role:archive_proof(self.f.root/image['file'],image,self.f.manifest) for key in self.receipt for role,image in self.f.manifest[key].items()}
        bad=copy.deepcopy(proofs);bad['api']['config']='{}'
        with self.assertRaises(ValueError):online.package_online(self.f.root,self.receipt,self.out,archive_proofs=bad)
        (self.f.root/'RELEASE-NOTES.md').write_text('changed')
        with self.assertRaises(ValueError):online.package_online(self.f.root,self.receipt,self.out,archive_proofs=proofs)


if __name__ == '__main__': unittest.main()
