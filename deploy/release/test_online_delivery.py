import copy
import json
from pathlib import Path
import unittest
import test_online
from online import archive_name
from test_staging import PROVENANCE
from distribution import file_entry
try:
    import online_delivery as delivery
except ModuleNotFoundError:
    delivery=None

class OnlineDeliveryTests(unittest.TestCase):
    def setUp(self):
        self.fixture=test_online.OnlineTests();self.fixture.setUp();self.addCleanup(self.fixture.doCleanups)
        self.fixture.package();self.root=self.fixture.root
        self.offline=self.root/'offline-publication-files.json'
        self.offline.write_text(json.dumps({'format':1,'files':{'sources-manifest.json':file_entry(self.fixture.f.root/'sources-manifest.json')}}))
        self.qual={'format':1,'digest':'sha256:'+'a'*64,'provenance':{**PROVENANCE,'kind':'qualified','version':self.fixture.f.manifest['version'],'revision':self.fixture.f.manifest['revision']}}
        self.out=self.root/'delivery'
    def build(self):
        self.assertIsNotNone(delivery)
        return delivery.prepare(self.fixture.out,self.fixture.root/archive_name(self.fixture.f.manifest),self.out,
            qualification=self.qual,offline_inventory=self.offline,approved=file_entry(self.offline)['sha256'],mappings=self.fixture.receipt)
    def test_small_closed_delivery_retains_separate_download_binding(self):
        result=self.build();self.assertLess(result['bytes'],25*1024*1024)
        self.assertEqual(delivery.validate(self.out)['version'],'0.1.0')
        reference=json.loads((self.out/'source-downloads.json').read_text())
        self.assertEqual(reference['qualified_digest'],self.qual['digest'])
        self.assertEqual(reference['approved_inventory_sha256'],file_entry(self.offline)['sha256'])
        self.assertFalse(any(p.name.startswith('dependency-sources-') for p in self.out.rglob('*')))
        (self.out/'unindexed').write_text('bad')
        with self.assertRaises(ValueError):delivery.validate(self.out)
        (self.out/'unindexed').unlink();(self.out/'extra-dir').mkdir()
        with self.assertRaises(ValueError):delivery.validate(self.out)
    def test_changed_approval_or_source_manifest_is_rejected(self):
        self.offline.write_text(json.dumps({'format':1,'files':{'sources-manifest.json':{'sha256':'f'*64,'bytes':1}}}))
        with self.assertRaises(ValueError):self.build()
    def test_substituted_source_reference_fails_even_with_updated_local_inventory(self):
        self.build();path=self.out/'source-downloads.json';r=json.loads(path.read_text());r['approved_inventory_sha256']='f'*64;path.write_text(json.dumps(r))
        index=self.out/'online-publication.json';value=json.loads(index.read_text());value['files'][path.name]=file_entry(path);index.write_text(json.dumps(value))
        with self.assertRaises(ValueError):delivery.validate(self.out)


class LazyRuntimePublicationTests(unittest.TestCase):
    def setUp(self):
        import hashlib
        from image_identity import archive_proof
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


class OnlineDriverApprovalTests(unittest.TestCase):
    def test_changed_inventory_stops_before_packaging_or_runtime_access(self):
        import os,tempfile
        from unittest.mock import patch
        from test_staging import MemoryStore
        from staging import stage_directory
        import registry_workflow as driver
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);source=root/'source';(source/'release').mkdir(parents=True);(source/'downloads').mkdir()
            (source/'release/release-manifest.json').write_text('{}')
            (source/'downloads/publication-files.json').write_text('{}')
            store=MemoryStore();proof={**PROVENANCE,'kind':'qualified'};receipt=stage_directory(source,proof,store)
            environment={'CANDIDATE_DIGEST':receipt['digest'],'APPROVED_INVENTORY_SHA256':'f'*64}
            work=root/'work';work.mkdir()
            with patch.dict(os.environ,environment),patch.object(driver,'origin') as origin,patch.object(driver,'package_online',side_effect=AssertionError('package before approval')):
                with self.assertRaisesRegex(ValueError,'owner approval'):driver.publish_online_delivery(work,root,store,None,{},None,None,proof)
                origin.assert_called_once()
