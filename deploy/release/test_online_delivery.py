import copy
import json
from pathlib import Path
import unittest
import test_online
from online import archive_name
from test_staging import PROVENANCE
from distribution import file_entry
try:
    import registry as delivery
except ModuleNotFoundError:
    delivery=None

class LazyRuntimePublicationTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        from image_transport import archive_proof
        self.fixture=test_online.OnlineTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.manifest=self.fixture.f.manifest
        self.proofs={role:archive_proof(self.fixture.f.root/image['file'],image,self.manifest) for group in ('images','reference_images') for role,image in self.manifest[group].items()}
        self.remotes={};self.pushed=[]
        for role,proof in self.proofs.items():
            raw=proof['config'].encode();config='sha256:'+hashlib.sha256(raw).hexdigest();diffs=json.loads(raw)['rootfs']['diff_ids']
            node={'schemaVersion':2,'mediaType':'application/vnd.oci.image.manifest.v1+json','config':{'digest':config,'size':len(raw)},'layers':[{'digest':d,'size':1,'mediaType':'application/vnd.oci.image.layer.v1.tar'} for d in diffs]}
            blob=json.dumps(node).encode();digest='sha256:'+hashlib.sha256(blob).hexdigest()
            self.remotes[role]={'repository':'ghcr.io/rogelioromo/ratefreak-'+role,'descriptor':{'digest':digest,'size':len(blob),'mediaType':node['mediaType']},'blobs':{config:raw,digest:blob}}
    def test_existing_images_need_no_archive_fetch_or_push(self):
        mappings=delivery.publish_images(self.manifest,self.proofs,lambda r:self.remotes[r],lambda *args:self.fail('existing image fetched'))
        self.assertEqual(set(mappings['images']),{'api','web','tools'})
    def test_only_absent_role_is_fetched_and_published(self):
        original=self.remotes.pop('postgres')
        def push(role,image):self.pushed.append(role);self.remotes[role]=original
        delivery.publish_images(self.manifest,self.proofs,lambda r:self.remotes.get(r),push)
        self.assertEqual(self.pushed,['postgres'])
    def test_fifth_role_conflict_stops_before_any_missing_role_write(self):
        self.remotes.pop('api');self.remotes['caddy']['repository']='ghcr.io/other/caddy'
        with self.assertRaises(ValueError):delivery.publish_images(self.manifest,self.proofs,lambda r:self.remotes.get(r),lambda *args:self.fail('write before conflict check'))
