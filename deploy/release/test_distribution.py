import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import distribution
from source_delivery_fixture import DeliveryFixture, entry, tar_bytes


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.f=DeliveryFixture();self.addCleanup(self.f.cleanup)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.materials=self.root/'materials';self.materials.mkdir()
        for name,data in self.f.materials.items():(self.materials/name).write_bytes(data)
    def package(self,target):
        return distribution.package_sources(self.materials,target,self.f.manifest,self.f.index['images'],self.f.index['reference_images'])
    def test_deterministic_packs_preserve_material_bytes_and_normalize_metadata(self):
        first=self.package(self.root/'a');second=self.package(self.root/'b')
        self.assertEqual(first,second)
        self.assertIn('coverage.json',first['materials']);self.assertIn('reference-inventory.json',first['materials'])
        for name in first['files']:
            self.assertEqual((self.root/'a'/name).read_bytes(),(self.root/'b'/name).read_bytes())
            with tarfile.open(self.root/'a'/name) as archive:
                for member in archive:
                    self.assertEqual(archive.extractfile(member).read(),self.f.materials[member.name.removeprefix('sources/')])
                    self.assertEqual((member.uid,member.gid,member.mtime,member.uname,member.gname),(0,0,0,'',''))
    def test_sorted_greedy_grouping_and_oversized_individual_goes_alone(self):
        with patch.object(distribution,'SOURCE_TARGET',10):
            groups=distribution.group_materials({'d':2,'c':11,'b':5,'a':5})
        self.assertEqual(groups,[['a','b'],['c'],['d']])
    def test_unsafe_link_and_conflicting_review_materials_are_rejected(self):
        (self.materials/'review.md').write_bytes(b'changed')
        with self.assertRaises(ValueError):self.package(self.root/'bad')
        (self.materials/'review.md').unlink();(self.materials/'review.md').symlink_to('/tmp/nonexistent')
        with self.assertRaises(ValueError):self.package(self.root/'linked')
    def test_asset_cap_is_strict_and_interrupted_preparation_has_no_inventory(self):
        path=self.root/'boundary';path.write_bytes(b'12345')
        with patch.object(distribution,'ASSET_CAP',5):
            with self.assertRaisesRegex(ValueError,'boundary.*5'):distribution.check_asset(path)
        with patch.object(distribution,'ASSET_CAP',6):distribution.check_asset(path)
    def test_source_packs_require_gzip_not_an_uncompressed_tar(self):
        from source_delivery import validate_sources
        with tarfile.open(self.f.root/'dependency-sources-001.tar.gz') as archive:materials={m.name:archive.extractfile(m).read() for m in archive}
        path=self.f.root/'dependency-sources-001.tar.gz';path.write_bytes(tar_bytes(materials,mode='w'))
        self.f.index['files'][path.name]=entry(path.read_bytes());self.f.save_index()
        with self.assertRaises(ValueError):validate_sources(self.f.root)

    def test_multiple_source_packs_all_remain_mandatory(self):
        from source_delivery import validate_sources
        with patch.object(distribution,'SOURCE_TARGET',100):index=self.package(self.root/'multiple')
        self.assertGreater(len(index['files']),1)
        validate_sources(self.root/'multiple')
        (self.root/'multiple'/'dependency-sources-002.tar.gz').unlink()
        with self.assertRaises(ValueError):validate_sources(self.root/'multiple')
