import copy
import json
import unittest
import test_registry as fixtures
try:
    import image_identity as identity
except ModuleNotFoundError:
    identity=None

class ImageIdentityTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(identity, 'shared portable identity resolver missing')
        self.f=fixtures.RegistryIdentityTests();self.f.setUp();self.addCleanup(self.f.doCleanups)

    def proof(self,oci=False,classic=False):
        if oci:self.f.oci_archive()
        if classic:self.f.image['id']=self.f.config_digest
        return identity.archive_proof(self.f.archive,self.f.image,self.f.release)

    def test_plain_docker_and_both_oci_producer_id_forms_roundtrip(self):
        for oci,classic in [(False,False),(True,False),(True,True)]:
            with self.subTest(oci=oci,classic=classic):
                self.setUp();proof=self.proof(oci,classic)
                parsed=identity.validate_proof(json.loads(json.dumps(proof)),self.f.release,self.f.image['id'])
                self.assertEqual(parsed['config_digest'],self.f.config_digest)
                self.assertIn(self.f.image['id'],parsed['archive_ids'])
                self.assertEqual(parsed['diff_ids'],self.f.config['rootfs']['diff_ids'])

    def test_archive_resolver_imports_standalone_from_delivered_release_folder(self):
        import subprocess,sys,os
        from pathlib import Path
        script='from image_identity import archive_proof; import json,sys; archive_proof(sys.argv[1],json.loads(sys.argv[2]),json.loads(sys.argv[3]))'
        subprocess.run([sys.executable,'-c',script,str(self.f.archive),json.dumps(self.f.image),json.dumps(self.f.release)],env={**os.environ,'PYTHONPATH':str(Path(__file__).resolve().parent)},check=True,capture_output=True,text=True)

    def test_observed_config_and_descriptor_ids_resolve_same_content(self):
        proof=self.proof(True)
        parsed=identity.validate_proof(proof,self.f.release,self.f.image['id'])
        for value in parsed['archive_ids']:
            metadata=copy.deepcopy(self.f.remote['inspection']);metadata['Id']=value
            self.assertEqual(identity.resolve_local(parsed,metadata),value)

    def test_unproved_ids_and_content_changes_are_rejected(self):
        parsed=identity.validate_proof(self.proof(True),self.f.release,self.f.image['id'])
        original=copy.deepcopy(self.f.remote['inspection'])
        for change in ['id','layers','config','platform']:
            metadata=copy.deepcopy(original)
            if change=='id':metadata['Id']='sha256:'+'f'*64
            if change=='layers':metadata['RootFS']['Layers'].reverse()
            if change=='config':metadata['Config']['Env']=['INJECTED=true']
            if change=='platform':metadata['Architecture']='arm64'
            with self.subTest(change=change),self.assertRaises(ValueError):identity.resolve_local(parsed,metadata)

    def test_known_empty_docker_defaults_are_equivalent_but_controls_remain_exact(self):
        parsed=identity.validate_proof(self.proof(True),self.f.release,self.f.image['id'])
        metadata=copy.deepcopy(self.f.remote['inspection']);metadata['Config'].update(User='',WorkingDir='',AttachStdin=False)
        identity.resolve_local(parsed,metadata)
        metadata['Config']['StopTimeout']=0
        with self.assertRaises(ValueError):identity.resolve_local(parsed,metadata)

    def test_proof_substitution_and_corruption_are_rejected(self):
        original=self.proof(True)
        for change in ['producer','config','node','node_config','extra','depth']:
            proof=copy.deepcopy(original)
            if change=='producer':proof['producer_id']='sha256:'+'f'*64
            if change=='config':proof['config']+=' '
            if change=='node':proof['nodes'][proof['root']['digest']]+=' '
            if change=='node_config':
                node=json.loads(proof['nodes'][proof['root']['digest']]);node['config']['digest']='sha256:'+'f'*64
                raw=json.dumps(node);digest=fixtures.digest(raw.encode());proof['nodes'][digest]=raw
                proof['root'].update(digest=digest,size=len(raw.encode()))
            if change=='extra':proof['unexpected']=True
            if change=='depth':
                for _ in range(10):
                    raw=json.dumps({'schemaVersion':2,'manifests':[proof['root']]});digest=fixtures.digest(raw.encode());proof['nodes'][digest]=raw
                    proof['root']={'digest':digest,'size':len(raw.encode()),'mediaType':'application/vnd.oci.image.index.v1+json'}
            with self.subTest(change=change),self.assertRaises(ValueError):identity.validate_proof(proof,self.f.release,self.f.image['id'])
