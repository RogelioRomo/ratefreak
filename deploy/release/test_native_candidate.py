"""New online installers bind staged image bytes without legacy qualification."""
import copy
import json
import unittest

from delivery_tools import deterministic_source, online_export
from image_transport import archive_proof
from release_manifest import BASE_FILES, REFERENCE_FILES
from source_delivery_fixture import unpack
import test_online


class NativeCandidateTests(unittest.TestCase):
    def setUp(self):
        self.f = test_online.OnlineTests()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.candidate = copy.deepcopy(self.f.f.manifest)
        self.candidate['stage'] = 'review'
        required = BASE_FILES | REFERENCE_FILES | {
            image['file'] for group in ('images', 'reference_images')
            for image in self.candidate[group].values()}
        self.candidate['files'] = {n: r for n, r in self.candidate['files'].items() if n in required}
        (self.f.f.root/'candidate-manifest.json').write_text(json.dumps(self.candidate))
        self.proofs = {role: archive_proof(self.f.f.root/image['file'], image, self.candidate)
            for group in ('images', 'reference_images') for role, image in self.candidate[group].items()}
        self.operator = self.f.root/'operator'
        self.operator.mkdir()
        metadata, payload = online_export(
            unpack((self.f.f.root/'installation.tar.gz').read_bytes()), self.candidate, 'a'*40)
        for name, raw in payload.items():
            p = self.operator/name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(raw)
        (self.operator/'delivery-tools.json').write_text(json.dumps(metadata))
        self.tooling = self.f.root/'tooling-source.tar.gz'
        self.tooling.write_bytes(deterministic_source(payload))
        self.output = self.f.root/'new-online'

    def prepare(self):
        from native_candidate import prepare_native
        return prepare_native(self.f.f.root, self.f.receipt, self.f.f.root,
            self.operator, self.tooling, self.proofs, self.output)

    def test_new_candidate_constructs_valid_native_tree_without_claiming_acceptance(self):
        from online import validate_online
        document = self.prepare()
        self.assertEqual(validate_online(self.output), document)
        self.assertEqual(document['acceptance'], {'provenance': [], 'packaging': []})
        self.assertEqual(document['images'], self.f.receipt['images'])
        for name in ('installation.tar.gz', 'candidate-manifest.json', 'release-manifest.json',
                     'dependency-sources-001.tar.gz', 'api.tar.gz', 'fresh-acceptance.tar.gz'):
            self.assertFalse((self.output/name).exists(), name)
        self.assertEqual((self.output/'reports.tar.gz').read_bytes(),
                         (self.f.f.root/'reports.tar.gz').read_bytes())

    def test_other_image_mapping_fails_before_creating_output(self):
        self.f.receipt['images']['web']['config_digest'] = 'sha256:'+'f'*64
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_valid_proof_from_another_role_fails_before_creating_output(self):
        self.proofs['web'] = self.proofs['api']
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_changed_candidate_inventory_fails_before_creating_output(self):
        (self.f.f.root/'RELEASE-NOTES.md').write_text('changed after staging')
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_source_inventory_hash_must_match_candidate_inventory(self):
        p = self.f.f.root/'sources-manifest.json'
        index = json.loads(p.read_text())
        index['materials']['source-inventory.json']['sha256'] = 'f'*64
        p.write_text(json.dumps(index))
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_source_identity_must_match_candidate(self):
        p = self.f.f.root/'sources-manifest.json'
        index = json.loads(p.read_text()); index['revision'] = 'b'*40
        p.write_text(json.dumps(index))
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_tooling_source_must_equal_exact_operator_export(self):
        self.tooling.write_bytes(b'changed source')
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_runtime_mounts_cannot_be_changed_by_a_rebound_operator(self):
        from delivery_tools import ONLINE_FILES
        payload = {n: (self.operator/n).read_bytes() for n in ONLINE_FILES}
        payload['deploy/self-host/maintenance.py'] += b'\n# changed runtime\n'
        metadata, payload = online_export(payload, self.candidate, 'a'*40)
        (self.operator/'deploy/self-host/maintenance.py').write_bytes(payload['deploy/self-host/maintenance.py'])
        (self.operator/'delivery-tools.json').write_text(json.dumps(metadata))
        self.tooling.write_bytes(deterministic_source(payload))
        with self.assertRaises(ValueError): self.prepare()
        self.assertFalse(self.output.exists())

    def test_existing_output_is_preserved(self):
        self.output.mkdir(); (self.output/'keep').write_text('retained')
        with self.assertRaises(FileExistsError): self.prepare()
        self.assertEqual((self.output/'keep').read_text(), 'retained')


if __name__ == '__main__':
    unittest.main()
