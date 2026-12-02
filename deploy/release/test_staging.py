"""Frozen review data travels by content digest; downloaded code is never run."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
try:
    import staging
except ModuleNotFoundError:
    staging=None

PROVENANCE={'repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','actor_id':'7','workflow_revision':'a'*40,'revision':'b'*40,'version':'0.1.2','kind':'candidate'}

class MemoryStore:
    def __init__(self):self.blobs={};self.manifests={};self.writes=[]
    def put_blob(self,path):
        raw=path.read_bytes();digest='sha256:'+hashlib.sha256(raw).hexdigest();self.blobs[digest]=raw;self.writes.append(digest);return digest
    def put_manifest(self,tag,raw):
        digest='sha256:'+hashlib.sha256(raw).hexdigest();self.manifests[tag]=raw;self.manifests[digest]=raw;self.writes.append(tag);return digest
    def manifest(self,ref):return self.manifests.get(ref)
    def blob(self,descriptor,target):target.write_bytes(self.blobs[descriptor['digest']])

class StagingTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(staging,'GHCR staging is missing')
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup);self.root=Path(self.temp.name)
        self.source=self.root/'candidate';self.source.mkdir();(self.source/'frozen-image.tar.gz').write_bytes(b'opaque exact image archive');(self.source/'metadata').mkdir();(self.source/'metadata/evidence.json').write_text('{}\n');self.store=MemoryStore()

    def stage(self):return staging.stage_directory(self.source,PROVENANCE,self.store)

    def test_roundtrip_keeps_every_byte_and_records_immutable_identity(self):
        receipt=self.stage();target=self.root/'restored'
        proof=staging.restore_directory(receipt['digest'],target,self.store)
        self.assertEqual(proof,PROVENANCE)
        self.assertEqual((target/'frozen-image.tar.gz').read_bytes(),b'opaque exact image archive')
        self.assertEqual((target/'metadata/evidence.json').read_bytes(),b'{}\n')
        self.assertEqual(receipt['reference'],'candidate-123-1')
        self.assertNotIn(str(self.root),json.dumps(self.store.manifests['candidate-123-1'].decode()))

    def test_same_reference_retry_is_idempotent_but_conflict_never_overwrites(self):
        first=self.stage();self.store.writes.clear();self.assertEqual(self.stage(),first);self.assertEqual(self.store.writes,[])
        (self.source/'frozen-image.tar.gz').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError,'conflict'):self.stage()
        self.assertEqual(self.store.writes,[])

    def test_symlink_or_private_path_is_not_uploaded(self):
        for name in ['credentials.env','.git/config','private.pem']:
            path=self.source/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_text('secret')
            with self.subTest(name=name),self.assertRaises(ValueError):self.stage()
            path.unlink()
        (self.source/'link').symlink_to(self.source/'frozen-image.tar.gz')
        with self.assertRaises(ValueError):self.stage()
        self.assertEqual(self.store.writes,[])

    def test_corrupt_download_is_removed_and_cannot_be_selected(self):
        receipt=self.stage();key=next(iter(self.store.blobs));self.store.blobs[key]=b'changed'
        target=self.root/'restored'
        with self.assertRaises(ValueError):staging.restore_directory(receipt['digest'],target,self.store)
        self.assertFalse(target.exists())

    def test_manifest_substitution_is_rejected_before_writing_files(self):
        receipt=self.stage();self.store.manifests[receipt['digest']]=b'{}'
        with self.assertRaises(ValueError):staging.restore_directory(receipt['digest'],self.root/'restored',self.store)
        self.assertFalse((self.root/'restored').exists())

    def test_mutable_refs_and_existing_destination_are_refused(self):
        receipt=self.stage()
        with self.assertRaises(ValueError):staging.restore_directory(receipt['reference'],self.root/'restored',self.store)
        with self.assertRaises(FileExistsError):staging.restore_directory(receipt['digest'],self.source,self.store)

    def test_paths_duplicate_layers_and_oversized_metadata_are_rejected(self):
        receipt=self.stage();node=json.loads(self.store.manifests[receipt['digest']]);original=copy.deepcopy(node)
        for mutate in [lambda n:n['layers'][0]['annotations'].update({'org.opencontainers.image.title':'../escape'}),lambda n:n['layers'].append(n['layers'][0]),lambda n:n['config'].update(size=5*1024*1024)]:
            node=copy.deepcopy(original);mutate(node);raw=json.dumps(node).encode();digest='sha256:'+hashlib.sha256(raw).hexdigest();self.store.manifests[digest]=raw
            with self.subTest(node=node),self.assertRaises(ValueError):staging.restore_directory(digest,self.root/'restored',self.store)
            self.assertFalse((self.root/'escape').exists());self.assertFalse((self.root/'restored').exists())

    def test_missing_or_wrong_provenance_is_not_staged(self):
        for value in [{}, {**PROVENANCE,'run_id':'$(bad)'},{**PROVENANCE,'kind':'anything'},{**PROVENANCE,'revision':'v0.1.2'}]:
            with self.subTest(value=value),self.assertRaises(ValueError):staging.stage_directory(self.source,value,self.store)
        self.assertEqual(self.store.writes,[])

    def test_provenance_preserves_canonical_build_metadata_and_rejects_prerelease_zeroes(self):
        self.assertEqual(staging.validate_provenance({**PROVENANCE,'version':'0.1.2+source-01'})['version'],'0.1.2+source-01')
        with self.assertRaises(ValueError):staging.validate_provenance({**PROVENANCE,'version':'0.1.2-01'})

    def test_selected_restore_reads_only_requested_payload_and_checks_budget(self):
        receipt=self.stage();calls=[];original=self.store.blob
        def blob(row,path):calls.append(row['digest']);original(row,path)
        self.store.blob=blob
        target=self.root/'selected'
        proof=staging.restore_selected(receipt['digest'],target,self.store,{'metadata/evidence.json'},maximum=10)
        self.assertEqual(proof,PROVENANCE)
        self.assertEqual((target/'metadata/evidence.json').read_bytes(),b'{}\n')
        self.assertFalse((target/'frozen-image.tar.gz').exists())
        self.assertNotIn(receipt['files']['frozen-image.tar.gz']['digest'],calls)
        for names,maximum in [({'../escape'},100),({'absent'},100),({'frozen-image.tar.gz'},1)]:
            with self.subTest(names=names),self.assertRaises(ValueError):staging.restore_selected(receipt['digest'],self.root/'bad',self.store,names,maximum=maximum)
        self.assertFalse((self.root/'bad').exists())

    def test_selected_restore_rejects_corrupt_payload(self):
        receipt=self.stage();self.store.blobs[receipt['files']['metadata/evidence.json']['digest']]=b'bad'
        with self.assertRaises(ValueError):staging.restore_selected(receipt['digest'],self.root/'bad',self.store,{'metadata/evidence.json'})
        self.assertFalse((self.root/'bad').exists())
