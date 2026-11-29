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
