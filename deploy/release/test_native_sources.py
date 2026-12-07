"""New dependency packs contain the exact native operator and its source."""
import copy
import json
import shutil
import unittest

import delivery_tools
from distribution import package_sources
import source_delivery
import test_online


class NativeSourceMaterialTests(unittest.TestCase):
    def setUp(self):
        fixture = test_online.OnlineTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.package()
        self.root = fixture.root
        self.materials = self.root / 'native-materials'
        with source_delivery.reconstructed_sources(fixture.f.root) as (_, materials):
            shutil.copytree(materials, self.materials)
        self.candidate = copy.deepcopy(fixture.f.manifest)
        self.candidate['version'] = '0.1.3'
        original = delivery_tools.archive_files(
            self.root / 'delivery-tools-source.tar.gz', delivery_tools.ONLINE_FILES)
        self.metadata, self.payload = delivery_tools.online_export(
            original, self.candidate, 'a' * 40)
        self.write_operator()
        self.output = self.root / 'native-source-packs'

    def write_operator(self):
        (self.materials / 'delivery-tools.json').write_text(json.dumps(self.metadata))
        (self.materials / 'delivery-tools-source.tar.gz').write_bytes(
            delivery_tools.deterministic_source(self.payload))

    def package(self):
        images = {role: image['id'] for role, image in self.candidate['images'].items()}
        references = {role: image['id'] for role, image in self.candidate['reference_images'].items()}
        return package_sources(self.materials, self.output, self.candidate, images, references)

    def test_new_release_accepts_exact_native_operator_source_materials(self):
        index = self.package()
        self.assertEqual(source_delivery.validate_sources(self.output), index)
        with source_delivery.reconstructed_sources(self.output) as (_, materials):
            self.assertEqual((materials / 'delivery-tools.json').read_bytes(),
                             (self.materials / 'delivery-tools.json').read_bytes())
            self.assertEqual((materials / 'delivery-tools-source.tar.gz').read_bytes(),
                             (self.materials / 'delivery-tools-source.tar.gz').read_bytes())

    def test_operator_for_another_image_is_rejected(self):
        self.metadata['candidate']['images']['api'] = 'sha256:' + 'f' * 64
        self.write_operator()
        with self.assertRaises(ValueError):
            self.package()

    def test_rehashed_pack_cannot_change_the_indexed_operator_source(self):
        self.payload['deploy/self-host/entrypoint.py'] += b'\n# changed\n'
        self.write_operator()
        with self.assertRaises(ValueError):
            self.package()

    def test_native_source_archive_requires_every_operator_file(self):
        self.payload.pop('deploy/self-host/entrypoint.py')
        self.write_operator()
        with self.assertRaises(ValueError):
            self.package()

    def test_modern_release_requires_the_matching_tooling_source_material(self):
        (self.materials / 'delivery-tools-source.tar.gz').unlink()
        with self.assertRaises(ValueError):
            self.package()
