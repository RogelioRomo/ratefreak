"""Only fully verified, explicitly approved bytes may reach version refs."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
import distribution
import registry
from source_delivery_fixture import DeliveryFixture,unpack

class Client:
    def __init__(self,release,manifest):
        self.available={};self.remotes={};self.calls=[];self.receipts=[];self.fail=None
        for group in ('images','reference_images'):
            for role,image in manifest[group].items():
                qualified=registry.qualified_identity(release/image['file'],image,manifest)
                raw=unpack((release/image['file']).read_bytes())[image['id'][7:]+'.json']
                config={'mediaType':'application/vnd.oci.image.config.v1+json','digest':image['id'],'size':len(raw)}
                node={'schemaVersion':2,'mediaType':'application/vnd.oci.image.manifest.v1+json','config':config,'layers':[]}
                encoded=json.dumps(node).encode();identity='sha256:'+hashlib.sha256(encoded).hexdigest()
                self.remotes[role]={'repository':qualified['repository'],'descriptor':{'mediaType':node['mediaType'],'digest':identity,'size':len(encoded)},'blobs':{identity:encoded,image['id']:raw},'inspection':{'Id':image['id'],'Os':'linux','Architecture':'amd64','RootFS':{'Type':'layers','Layers':[]},'Config':qualified['runtime_config']}}
    def inspect(self,role,tag):self.calls.append(('inspect',role));return self.available.get(role)
    def load(self,directory):self.calls.append(('load',str(directory)))
    def push(self,role,image,target):
        self.calls.append(('push',role))
        if role==self.fail:raise OSError('push interrupted')
        self.available[role]=copy.deepcopy(self.remotes[role])
    def record(self,receipt):self.receipts.append(copy.deepcopy(receipt))

class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.f=DeliveryFixture();self.addCleanup(self.f.cleanup)
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.downloads=self.root/'downloads';distribution.prepare_downloads(self.f.root,self.downloads)
        self.approved=hashlib.sha256((self.downloads/'publication-files.json').read_bytes()).hexdigest()
        self.approval={'actor':'RogelioRomo','triggering_actor':'RogelioRomo','actor_id':'7','repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','workflow_revision':'b'*40,'candidate_digest':'sha256:'+'c'*64,'approved_inventory_sha256':self.approved,'revision':self.f.manifest['revision'],'version':self.f.manifest['version']}
        self.client=Client(self.f.root,self.f.manifest)

    def publish(self,**changes):
        self.assertTrue(hasattr(registry,'publish_candidate'),'approved publication orchestration missing')
        return registry.publish_candidate(self.f.root,self.approved,self.client,downloads_directory=self.downloads,approval={**self.approval,**changes})

    def test_complete_publication_returns_five_mappings_and_bound_approval(self):
        receipt=self.publish()
        self.assertTrue(receipt['complete']);self.assertEqual(set(receipt['images']),{'api','web','tools'});self.assertEqual(set(receipt['reference_images']),{'postgres','caddy'})
        self.assertEqual(receipt['approval'],self.approval)
        self.assertEqual([c[1] for c in self.client.calls if c[0]=='push'],['api','web','tools','postgres','caddy'])
        self.assertEqual(self.client.receipts[-1],receipt)

    def test_missing_sources_and_inventory_substitution_block_every_client_call(self):
        source=next(self.f.root.glob('sources-*.tar.gz'),None)
        if source is None:source=self.f.root/next(iter(self.f.index['files']))
        source.unlink()
        with self.assertRaises((ValueError,OSError)):self.publish()
        self.assertEqual(self.client.calls,[])

    def test_owner_rerun_hash_and_release_substitutions_are_rejected(self):
        for changes in [{'actor':'someone'},{'triggering_actor':'someone'},{'approved_inventory_sha256':'d'*64},{'revision':'f'*40},{'version':'99.0.0'},{'repository':'someone/ratefreak'},{'candidate_digest':'latest'}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):self.publish(**changes)
        self.assertEqual(self.client.calls,[])

    def test_existing_matching_tags_retry_without_load_or_push(self):
        self.client.available=copy.deepcopy(self.client.remotes)
        self.assertTrue(self.publish()['complete'])
        self.assertFalse(any(c[0] in {'load','push'} for c in self.client.calls))

    def test_existing_fifth_conflict_aborts_before_any_load_or_push(self):
        self.client.available['caddy']=copy.deepcopy(self.client.remotes['caddy']);self.client.available['caddy']['inspection']['Id']='sha256:'+'f'*64
        with self.assertRaises(ValueError):self.publish()
        self.assertFalse(any(c[0] in {'load','push'} for c in self.client.calls))

    def test_interrupted_fifth_push_retains_receipt_and_resumes_exactly(self):
        self.client.fail='caddy'
        with self.assertRaises(OSError):self.publish()
        partial=self.client.receipts[-1];self.assertFalse(partial['complete']);self.assertEqual(set(partial['reference_images']),{'postgres'})
        self.client.fail=None;self.client.calls=[]
        self.assertTrue(self.publish()['complete'])
        self.assertEqual([c[1] for c in self.client.calls if c[0]=='push'],['caddy'])

    def test_mutated_approved_inventory_is_rejected_before_registry_access(self):
        path=self.downloads/'publication-files.json';path.write_bytes(path.read_bytes()+b'\n')
        with self.assertRaises(ValueError):self.publish()
        self.assertEqual(self.client.calls,[])
