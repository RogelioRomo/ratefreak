import copy
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))
from release_bundle import validate_bundle, load_bundle
from source_delivery_fixture import DeliveryFixture


class RuntimeDeliveryTests(unittest.TestCase):
    def setUp(self):self.f = DeliveryFixture();self.addCleanup(self.f.cleanup)
    def test_format_two_runtime_bundle_needs_no_source_archives(self):
        (self.f.root/'dependency-sources-001.tar.gz').unlink()
        self.assertEqual(validate_bundle(self.f.root)['format'],2)
    def test_format_one_still_requires_sources(self):
        self.f.manifest['format']=1;self.f.save()
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_source_index_is_required_and_hash_bound(self):
        (self.f.root/'sources-manifest.json').write_text('{}')
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
        self.f.manifest['files'].pop('sources-manifest.json');self.f.save()
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_source_index_identity_and_schema_are_checked(self):
        original=copy.deepcopy(self.f.index)
        for key,value in [('version','0.2.0'),('revision','b'*40),('platform','linux/arm64'),('images',{}),('reference_images',{}),('format',2),('materials',{}),('coverage_file','../coverage.json')]:
            self.f.index=copy.deepcopy(original);self.f.index[key]=value;self.f.save_index()
            with self.subTest(key=key),self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_format_two_requires_five_images(self):
        self.f.manifest.pop('reference_images');self.f.save()
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_unknown_format_is_rejected(self):
        self.f.manifest['format']=3;self.f.save()
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_format_two_review_candidate_is_not_installable(self):
        self.f.manifest['stage']='review';self.f.save()
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_loader_imports_five_images_and_rejects_tampering_before_imports(self):
        loaded=[]
        def inspect(tag):
            image=next(v for v in (self.f.manifest['images']|self.f.manifest['reference_images']).values() if v['tag']==tag)
            return {'Id':image['id'],'Architecture':'amd64','Os':'linux','Config':{'Labels':{'org.opencontainers.image.version':'0.1.0','org.opencontainers.image.revision':'a'*40}}}
        load_bundle(self.f.root,inspect,lambda p:loaded.append(p.name))
        self.assertEqual(set(loaded),{'api.tar.gz','web.tar.gz','tools.tar.gz','postgres.tar.gz','caddy.tar.gz'})
        loaded.clear();(self.f.root/'sources-manifest.json').write_text('{}')
        with self.assertRaises(ValueError):load_bundle(self.f.root,inspect,lambda p:loaded.append(p.name))
        self.assertEqual(loaded,[])
    def test_verify_cli_describes_installation_boundary(self):
        result=subprocess.run([sys.executable,str(Path(__file__).with_name('bundle.py')),'verify',str(self.f.root)],capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn('Installation',result.stdout)

class FullDeliveryTests(unittest.TestCase):
    def setUp(self):
        import source_delivery
        self.delivery=source_delivery;self.f=DeliveryFixture();self.addCleanup(self.f.cleanup)
    def test_full_verification_requires_all_sources_while_runtime_does_not(self):
        (self.f.root/'dependency-sources-001.tar.gz').unlink()
        validate_bundle(self.f.root)
        with self.assertRaises(ValueError):self.delivery.validate_release(self.f.root)
    def test_sources_verify_without_runtime_and_bind_to_separate_installation(self):
        with tempfile.TemporaryDirectory() as temporary:
            sources=Path(temporary)
            for name in ['sources-manifest.json','dependency-sources-001.tar.gz']:shutil.copyfile(self.f.root/name,sources/name)
            self.assertEqual(self.delivery.validate_sources(sources)['kind'],'dependency-sources')
            self.assertEqual(self.delivery.validate_release(self.f.root,sources)['format'],2)
    def test_snapshot_and_index_bytes_must_equal_installation(self):
        with tempfile.TemporaryDirectory() as temporary:
            sources=Path(temporary)
            for name in ['sources-manifest.json','dependency-sources-001.tar.gz']:shutil.copyfile(self.f.root/name,sources/name)
            (sources/'sources-manifest.json').write_text(json.dumps(self.f.index,indent=2))
            with self.assertRaises(ValueError):self.delivery.validate_source_delivery(self.f.root,sources)
        inventory=json.loads(self.f.materials['source-inventory.json'])
        inventory['extra']='different snapshot';self.f.materials['source-inventory.json']=json.dumps(inventory).encode();self.f.pack()
        self.delivery.validate_sources(self.f.root)
        with self.assertRaises(ValueError):self.delivery.validate_release(self.f.root)
    def test_changed_material_coverage_and_native_sidecar_fail(self):
        original=dict(self.f.materials)
        for name,data in [('review.md',b'wrong'),('coverage.json',b'{}'),('reference-coverage.json',b'{}'),('native.tar.gz',b'wrong')]:
            self.f.materials=dict(original);self.f.materials[name]=data;self.f.pack()
            with self.subTest(name=name),self.assertRaises(ValueError):self.delivery.validate_sources(self.f.root)
    def test_unsafe_duplicate_extra_and_link_members_fail(self):
        import io,tarfile
        from source_delivery_fixture import entry
        for name,kind in [('../escape','file'),('sources/review.md','duplicate'),('sources/extra','file'),('sources/link','link')]:
            self.f.pack();path=self.f.root/'dependency-sources-001.tar.gz'
            with tarfile.open(path,'w:gz') as archive:
                for leaf,data in self.f.materials.items():
                    member=tarfile.TarInfo('sources/'+leaf);member.size=len(data);archive.addfile(member,io.BytesIO(data))
                member=tarfile.TarInfo(name)
                if kind=='link':member.type=tarfile.SYMTYPE;member.linkname='/tmp/escape'
                archive.addfile(member,io.BytesIO(b''))
            self.f.index['files'][path.name]=entry(path.read_bytes());self.f.save_index()
            with self.subTest(name=name),self.assertRaises(ValueError):self.delivery.validate_sources(self.f.root)
    def test_duplicate_json_properties_and_missing_coverage_rejected(self):
        self.f.materials['coverage.json']=b'{"images":{},"images":{}}';self.f.pack()
        with self.assertRaises(ValueError):self.delivery.validate_sources(self.f.root)
        self.f.index['materials'].pop('coverage.json');self.f.save_index()
        with self.assertRaises(ValueError):self.delivery.validate_sources(self.f.root)
    def test_temporary_reconstruction_cleaned_after_success_and_failure(self):
        from unittest.mock import patch
        real=tempfile.TemporaryDirectory
        with tempfile.TemporaryDirectory() as parent:
            paths=[]
            def temporary(**kw):
                result=real(dir=parent,**kw);paths.append(Path(result.name));return result
            with patch.object(self.delivery.tempfile,'TemporaryDirectory',side_effect=temporary):
                self.delivery.validate_sources(self.f.root)
                self.f.materials['coverage.json']=b'{}';self.f.pack()
                with self.assertRaises(ValueError):self.delivery.validate_sources(self.f.root)
            self.assertTrue(paths);self.assertTrue(all(not p.exists() for p in paths))
    def test_source_only_cli_and_full_cli(self):
        script=Path(__file__).with_name('bundle.py')
        for command,text in [('verify-sources','declared inventories'),('verify-release','Full release')]:
            result=subprocess.run([sys.executable,str(script),command,str(self.f.root)],capture_output=True,text=True)
            self.assertEqual(result.returncode,0,result.stderr);self.assertIn(text,result.stdout)

class BaselineReceiptTests(unittest.TestCase):
    def setUp(self):self.f=DeliveryFixture();self.addCleanup(self.f.cleanup)
    def test_format_two_rejects_legacy_three_image_upgrade_evidence(self):
        from source_delivery_fixture import unpack,tar_bytes
        path=self.f.root/'acceptance.tar.gz';members=unpack(path.read_bytes());receipt=json.loads(members['acceptance/acceptance.json'])
        for key in ['baselineVersion','baselineRevision','baselineReferenceImages','upgradePreservation']:receipt.pop(key)
        members['acceptance/acceptance.json']=json.dumps(receipt).encode();self.f.artifact(path.name,tar_bytes(members));self.f.save()
        with self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_format_two_binds_baseline_identity_references_and_preservation(self):
        from source_delivery_fixture import unpack,tar_bytes
        path=self.f.root/'acceptance.tar.gz';original=unpack(path.read_bytes())
        for key,value in [('baselineVersion','0.2.0'),('baselineRevision','c'*40),('baselineReferenceImages',{}),('upgradePreservation',{})]:
            members=dict(original);receipt=json.loads(members['acceptance/acceptance.json']);receipt[key]=value
            members['acceptance/acceptance.json']=json.dumps(receipt).encode();self.f.artifact(path.name,tar_bytes(members));self.f.save()
            with self.subTest(key=key),self.assertRaises(ValueError):validate_bundle(self.f.root)


class StrictRuntimeSchemaTests(unittest.TestCase):
    def setUp(self):self.f=DeliveryFixture();self.addCleanup(self.f.cleanup)
    def test_format_two_rejects_indexed_private_and_legacy_source_payloads(self):
        for name in ['diagnostics.txt','sources.tar.gz.part-001','dependency-sources-001-tar-gz']:
            self.f.artifact(name,b'private or source data');self.f.save()
            with self.subTest(name=name),self.assertRaises(ValueError):validate_bundle(self.f.root)
            self.f.manifest['files'].pop(name)
    def test_source_index_requires_safe_canonical_numbered_pack_names(self):
        original=copy.deepcopy(self.f.index)
        for name in ['dependency-sources-001/tar.gz','dependency-sources-001-tar-gz','dependency-sources-000.tar.gz','dependency-sources-002.tar.gz']:
            self.f.index=copy.deepcopy(original);self.f.index['files']={name:next(iter(original['files'].values()))}
            for row in self.f.index['materials'].values():row['archive']=name
            self.f.save_index()
            with self.subTest(name=name),self.assertRaises(ValueError):validate_bundle(self.f.root)
    def test_malformed_reference_maps_fail_as_validation_errors(self):
        for refs in [None,[],42]:
            self.f.manifest['reference_images']=refs;self.f.save()
            with self.subTest(refs=refs),self.assertRaises(ValueError):validate_bundle(self.f.root)
