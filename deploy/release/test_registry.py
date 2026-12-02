"""Bind remote descriptors and inspected images to frozen archive content."""
import copy
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import registry
except ModuleNotFoundError:
    registry = None


def digest(raw):
    return 'sha256:' + hashlib.sha256(raw).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


class RegistryIdentityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.archive = Path(self.temp.name) / 'api.tar'
        self.release = {'version': '0.1.2', 'revision': 'a' * 40, 'platform': 'linux/amd64'}
        self.layers = [b'first layer', b'second layer']
        self.config = {
            'architecture': 'amd64', 'os': 'linux',
            'rootfs': {'type': 'layers', 'diff_ids': [digest(raw) for raw in self.layers]},
            'config': {'Env': ['APP_ENV=production'], 'Cmd': ['serve'], 'Labels': {
                'org.opencontainers.image.version': '0.1.2',
                'org.opencontainers.image.revision': 'a' * 40}},
        }
        self.raw_config = encoded(self.config)
        self.config_digest = digest(self.raw_config)
        self.image = {'id': self.config_digest, 'tag': 'ratefreak-api:0.1.2', 'file': 'api.tar'}
        self.members = {
            'manifest.json': encoded([{'Config': self.config_digest[7:] + '.json',
                'RepoTags': [self.image['tag']], 'Layers': ['0/layer.tar', '1/layer.tar']}]),
            self.config_digest[7:] + '.json': self.raw_config,
            **{f'{i}/layer.tar': raw for i, raw in enumerate(self.layers)},
        }
        self.write_archive()
        self.remote = {'repository': 'ghcr.io/rogelioromo/ratefreak-api', 'blobs': {},
            'inspection': {'Id': self.image['id'], 'Architecture': 'amd64', 'Os': 'linux',
                'Config': copy.deepcopy(self.config['config']),
                'RootFS': {'Type': 'layers', 'Layers': list(self.config['rootfs']['diff_ids'])}}}
        self.remote['blobs'][self.config_digest] = self.raw_config
        self.remote_manifest = {'schemaVersion': 2,
            'mediaType': 'application/vnd.oci.image.manifest.v1+json',
            'config': {'mediaType': 'application/vnd.oci.image.config.v1+json',
                'digest': self.config_digest, 'size': len(self.raw_config)},
            'layers': [{'mediaType': 'application/vnd.oci.image.layer.v1.tar',
                'digest': digest(raw), 'size': len(raw)} for raw in self.layers]}
        self.remote['descriptor'] = self.blob(self.remote_manifest)

    def test_metadata_gate_preserves_config_checks_without_daemon_pull(self):
        qualified=registry.qualified_identity(self.archive,self.image,self.release)
        remote=copy.deepcopy(self.remote);remote.pop('inspection')
        mapping=registry.validate_registry_metadata(qualified,remote)
        self.assertEqual(mapping['config_digest'],self.config_digest)
        bad=copy.deepcopy(qualified);bad['runtime_config']={'Cmd':['evil']}
        with self.assertRaises(ValueError):registry.validate_registry_metadata(bad,remote)
        with self.assertRaises(ValueError):registry.validate_registry_identity(qualified,remote)

    def blob(self, value):
        raw = encoded(value)
        self.remote['blobs'][digest(raw)] = raw
        return {'digest': digest(raw), 'size': len(raw), 'mediaType': value['mediaType']}

    def write_archive(self):
        with tarfile.open(self.archive, 'w') as archive:
            for name, raw in self.members.items():
                member = tarfile.TarInfo(name)
                member.size = len(raw)
                archive.addfile(member, io.BytesIO(raw))

    def qualified(self):
        self.assertIsNotNone(registry, 'registry identity validation is not implemented')
        return registry.qualified_identity(self.archive, self.image, self.release)

    def validate(self):
        return registry.validate_registry_identity(self.qualified(), self.remote)

    def oci_archive(self, compressed=False):
        config_path = 'blobs/sha256/' + self.config_digest[7:]
        self.members.pop(self.config_digest[7:] + '.json')
        self.members[config_path] = self.raw_config
        saved = json.loads(self.members['manifest.json'])
        saved[0]['Config'] = config_path
        node = copy.deepcopy(self.remote_manifest)
        for i, raw in enumerate(self.layers):
            data = gzip.compress(raw, mtime=0) if compressed else raw
            path = 'blobs/sha256/' + digest(data)[7:]
            self.members[path] = data
            saved[0]['Layers'][i] = path
            node['layers'][i].update(digest=digest(data), size=len(data),
                mediaType='application/vnd.oci.image.layer.v1.tar' + ('+gzip' if compressed else ''))
        raw = encoded(node)
        self.members['blobs/sha256/' + digest(raw)[7:]] = raw
        self.image['id'] = digest(raw)
        self.members['manifest.json'] = encoded(saved)
        self.members['index.json'] = encoded({'schemaVersion': 2, 'manifests': [{
            'digest': self.image['id'], 'size': len(raw), 'mediaType': node['mediaType'],
            'annotations': {'io.containerd.image.name': self.image['tag'],
                'org.opencontainers.image.ref.name': '0.1.2'}}]})
        self.write_archive()
        self.remote['inspection']['Id'] = self.image['id']

    def test_oci_export_with_classic_config_id_passes_both_archive_gates(self):
        self.oci_archive()
        self.image['id'] = self.config_digest
        self.remote['inspection']['Id'] = self.config_digest
        from image_transport import archive_identity
        archive_identity(self.archive, self.image, self.release)
        self.assertEqual(self.validate()['local_id'], self.config_digest)

    def test_oci_archive_rejects_unrelated_local_id_at_both_gates(self):
        self.oci_archive()
        self.image['id'] = 'sha256:' + 'f' * 64
        from image_transport import archive_identity
        for gate in [lambda: archive_identity(self.archive, self.image, self.release), self.qualified]:
            with self.assertRaises(ValueError): gate()

    def test_config_id_still_requires_valid_oci_chain(self):
        from image_transport import archive_identity
        for change in ['checksum', 'config']:
            with self.subTest(change=change):
                self.setUp(); self.oci_archive()
                index = json.loads(self.members['index.json'])
                descriptor = index['manifests'][0]
                path = 'blobs/sha256/' + descriptor['digest'][7:]
                if change == 'checksum':
                    self.members[path] += b' '
                else:
                    node = json.loads(self.members[path])
                    node['config']['digest'] = 'sha256:' + 'f' * 64
                    raw = encoded(node)
                    self.members['blobs/sha256/' + digest(raw)[7:]] = raw
                    descriptor.update(digest=digest(raw), size=len(raw))
                    self.members['index.json'] = encoded(index)
                self.image['id'] = self.config_digest
                self.write_archive()
                for gate in [lambda: archive_identity(self.archive, self.image, self.release), self.qualified]:
                    with self.assertRaises(ValueError): gate()

    def test_registry_observed_descriptor_id_preserves_classic_producer_evidence(self):
        self.remote['inspection']['Id']=self.remote['descriptor']['digest']
        result=self.validate()
        self.assertEqual(result['local_id'],self.image['id'])
        self.assertEqual(result['qualified_archive_id'],self.image['id'])

    def test_registry_observed_config_id_preserves_containerd_producer_evidence(self):
        self.oci_archive();self.remote['inspection']['Id']=self.config_digest
        result=self.validate()
        self.assertEqual(result['local_id'],self.image['id'])
        self.assertNotEqual(result['local_id'],self.config_digest)

    def test_registry_digest_is_not_local_id(self):
        result = self.validate()
        self.assertNotEqual(self.remote['descriptor']['digest'], self.image['id'])
        self.assertEqual(result['manifest_digest'], self.remote['descriptor']['digest'])
        self.assertEqual(result['local_id'], self.image['id'])
        self.assertEqual(result['qualified_archive_id'], self.image['id'])
        self.assertEqual(result['config_digest'], self.config_digest)
        self.assertEqual(result['diff_ids'], [digest(raw) for raw in self.layers])
        self.assertEqual(result['repository'], 'ghcr.io/rogelioromo/ratefreak-api')
        self.assertEqual(result['tag'], 'ratefreak-api:0.1.2')

    def test_manifest_serialization_difference_preserves_identity(self):
        raw = json.dumps(self.remote_manifest, indent=4).encode()
        self.remote['blobs'][digest(raw)] = raw
        self.remote['descriptor'].update(digest=digest(raw), size=len(raw))
        self.assertEqual(self.validate()['local_id'], self.image['id'])

    def test_changed_config_is_rejected(self):
        self.config['config']['Cmd'] = ['other']
        raw = encoded(self.config)
        self.remote['blobs'][digest(raw)] = raw
        self.remote_manifest['config'].update(digest=digest(raw), size=len(raw))
        self.remote['descriptor'] = self.blob(self.remote_manifest)
        with self.assertRaises(ValueError): self.validate()

    def test_reordered_layers_are_rejected(self):
        self.remote['inspection']['RootFS']['Layers'].reverse()
        with self.assertRaises(ValueError): self.validate()

    def test_wrong_platform_or_labels_are_rejected(self):
        original = copy.deepcopy(self.remote)
        for changes in [{'Architecture': 'arm64'}, {'Os': 'windows'}, {'Config': {'Labels': {}}}]:
            self.remote = copy.deepcopy(original)
            self.remote['inspection'].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ValueError): self.validate()

    def test_index_must_resolve_one_linux_amd64_manifest(self):
        selected = {**self.remote['descriptor'], 'platform': {'os': 'linux', 'architecture': 'amd64'}}
        foreign = {**selected, 'platform': {'os': 'linux', 'architecture': 'arm64'}}
        for children, valid in [([selected], True), ([foreign, selected], True),
                ([], False), ([foreign], False), ([selected, selected], False)]:
            self.remote['descriptor'] = self.blob({'schemaVersion': 2,
                'mediaType': 'application/vnd.oci.image.index.v1+json', 'manifests': children})
            with self.subTest(children=children):
                if valid:
                    self.assertEqual(self.validate()['manifest_digest'], selected['digest'])
                else:
                    with self.assertRaises(ValueError): self.validate()

    def test_unproved_local_id_is_rejected(self):
        self.remote['inspection']['Id'] = 'sha256:' + 'f'*64
        with self.assertRaisesRegex(ValueError, 'local|identity'): self.validate()

    def test_runtime_configuration_must_match(self):
        self.remote['inspection']['Config']['Env'] = ['APP_ENV=other']
        with self.assertRaises(ValueError): self.validate()

    def test_oci_archive_layout_preserves_offline_manifest_id(self):
        for compressed in [False, True]:
            with self.subTest(compressed=compressed):
                if compressed:
                    # Recreate the fixture before changing its layout again.
                    self.setUp()
                self.oci_archive(compressed)
                qualified = self.qualified()
                self.assertNotEqual(qualified['qualified_archive_id'], self.config_digest)
                self.assertEqual(self.validate()['local_id'], self.image['id'])

    def test_corrupt_or_wrong_size_remote_descriptors_are_rejected(self):
        original = copy.deepcopy(self.remote)
        for change in ['bytes', 'size', 'config', 'missing']:
            self.remote = copy.deepcopy(original)
            if change == 'bytes': self.remote['blobs'][self.remote['descriptor']['digest']] += b' '
            if change == 'size': self.remote['descriptor']['size'] += 1
            if change == 'config': self.remote['blobs'][self.config_digest] += b' '
            if change == 'missing': self.remote['blobs'].pop(self.config_digest)
            with self.subTest(change=change), self.assertRaises(ValueError): self.validate()

    def test_descriptor_resolution_is_bounded(self):
        for _ in range(10):
            self.remote['descriptor'] = self.blob({'schemaVersion': 2,
                'mediaType': 'application/vnd.oci.image.index.v1+json',
                'manifests': [self.remote['descriptor']]})
        with self.assertRaises(ValueError): self.validate()

    def test_wrong_repository_is_rejected(self):
        for name in ['ghcr.io/other/ratefreak-api', 'ghcr.io/rogelioromo/ratefreak-web',
                'ghcr.io/rogelioromo/ratefreak-api:latest']:
            self.remote['repository'] = name
            with self.subTest(name=name), self.assertRaises(ValueError): self.validate()

    def test_archive_layers_are_hashed_in_order(self):
        self.members['0/layer.tar'] = self.layers[1]
        self.write_archive()
        with self.assertRaises(ValueError): self.qualified()

    def test_wrong_offline_id_is_rejected(self):
        self.image['id'] = 'sha256:' + 'f' * 64
        with self.assertRaises(ValueError): self.qualified()

    def test_unsafe_duplicate_or_linked_archive_members_are_rejected(self):
        for name, kind in [('../escape', tarfile.REGTYPE), ('manifest.json', tarfile.REGTYPE),
                ('linked', tarfile.SYMTYPE)]:
            self.write_archive()
            with tarfile.open(self.archive, 'a') as archive:
                member = tarfile.TarInfo(name)
                member.type = kind
                archive.addfile(member, io.BytesIO(b''))
            with self.subTest(name=name), self.assertRaises(ValueError): self.qualified()

    def test_malformed_oci_archive_is_rejected_as_a_validation_error(self):
        self.oci_archive()
        index = json.loads(self.members['index.json'])
        index['manifests'][0]['annotations'] = []
        self.members['index.json'] = encoded(index)
        self.write_archive()
        with self.assertRaises(ValueError): self.qualified()

    def test_malformed_remote_blob_inventory_is_rejected_as_a_validation_error(self):
        self.remote['blobs'] = []
        with self.assertRaises(ValueError): self.validate()

    def test_duplicate_json_keys_are_rejected(self):
        raw = b'{"schemaVersion":2,"schemaVersion":2}'
        self.remote['blobs'][digest(raw)] = raw
        self.remote['descriptor'].update(digest=digest(raw), size=len(raw))
        with self.assertRaises(ValueError): self.validate()


if __name__ == '__main__':
    unittest.main()
