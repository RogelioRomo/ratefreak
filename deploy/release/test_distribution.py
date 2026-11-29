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
    def test_outer_archive_is_exact_installation_closure_and_revalidates(self):
        (self.f.root/'private').mkdir();(self.f.root/'private/secret').write_text('private')
        target=self.root/'install.tar';distribution.package_installation(self.f.root,target)
        with tarfile.open(target) as archive:
            prefix='ratefreak-0.1.0-linux-amd64'
            self.assertEqual(set(archive.getnames()),{prefix}|{prefix+'/'+name for name in ['release-manifest.json',*self.f.manifest['files']]})
        self.assertNotIn('dependency-sources-001.tar.gz',self.f.manifest['files'])
        with self.assertRaises(FileExistsError):distribution.package_installation(self.f.root,target)
    def test_asset_cap_is_strict_and_interrupted_preparation_has_no_inventory(self):
        path=self.root/'boundary';path.write_bytes(b'12345')
        with patch.object(distribution,'ASSET_CAP',5):
            with self.assertRaisesRegex(ValueError,'boundary.*5'):distribution.check_asset(path)
        with patch.object(distribution,'ASSET_CAP',6):distribution.check_asset(path)
        with patch.object(distribution,'ASSET_CAP',1):
            with self.assertRaises(ValueError):distribution.prepare_downloads(self.f.root,self.root/'downloads')
        self.assertFalse((self.root/'downloads/publication-files.json').exists())
    def test_publication_checks_complete_uploads_checksums_sources_and_outer_tar(self):
        downloads=self.root/'downloads';distribution.prepare_downloads(self.f.root,downloads)
        result=distribution.validate_publication(self.f.root,downloads)
        self.assertEqual(set(result['files']),{'ratefreak-0.1.0-linux-amd64.tar','sources-manifest.json','dependency-sources-001.tar.gz','DEPENDENCY-SOURCES.md','installation.tar.gz','SHA256SUMS'})
        self.assertEqual(result['dependency_source_bytes_in_installation'],0)
        self.assertNotIn('publication-files.json',result['files'])
        self.assertNotIn('SHA256SUMS',(downloads/'SHA256SUMS').read_text())
        with self.assertRaises(FileExistsError):distribution.prepare_downloads(self.f.root,downloads)
        for name in ['dependency-sources-001.tar.gz','sources-manifest.json','installation.tar.gz','SHA256SUMS','ratefreak-0.1.0-linux-amd64.tar','publication-files.json']:
            data=(downloads/name).read_bytes();(downloads/name).write_bytes(b'changed')
            with self.subTest(name=name),self.assertRaises(ValueError):distribution.validate_publication(self.f.root,downloads)
            (downloads/name).write_bytes(data)
    def test_rehashed_outer_archive_with_unindexed_or_unsafe_members_is_rejected(self):
        downloads=self.root/'downloads';distribution.prepare_downloads(self.f.root,downloads)
        path=downloads/'ratefreak-0.1.0-linux-amd64.tar'
        with tarfile.open(path) as archive:members={m.name:archive.extractfile(m).read() for m in archive if m.isfile()}
        members['../escape']=b'bad';path.write_bytes(tar_bytes(members,mode="w"))
        inventory=json.loads((downloads/'publication-files.json').read_text());inventory['files'][path.name]=entry(path.read_bytes())
        checks=''.join(value['sha256']+'  '+name+'\n' for name,value in sorted(inventory['files'].items()) if name!='SHA256SUMS')
        (downloads/'SHA256SUMS').write_text(checks);inventory['files']['SHA256SUMS']=entry(checks.encode())
        (downloads/'publication-files.json').write_text(json.dumps(inventory))
        with self.assertRaises(ValueError):distribution.validate_publication(self.f.root,downloads)

    def test_installation_and_source_archives_enforce_the_documented_formats(self):
        target=self.root/'install.tar';distribution.package_installation(self.f.root,target)
        with tarfile.open(target) as archive:members={m.name:archive.extractfile(m).read() for m in archive if m.isfile()}
        # Include the root, so only the unexpected compression makes this invalid.
        import gzip
        target.write_bytes(gzip.compress(target.read_bytes(),mtime=0))
        with self.assertRaises(ValueError):distribution.validate_installation_archive(self.f.root,target,self.f.manifest)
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
