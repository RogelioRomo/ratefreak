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

    def execution_fixture(self):
        proof=self.proof(True);producer=self.f.image['id'];observed=self.f.config_digest
        roles=['api','web','tools','postgres','caddy']
        manifest={**self.f.release,'images':{},'reference_images':{}}
        metadata=copy.deepcopy(self.f.remote['inspection']);metadata['Id']=observed
        metadata['RepoTags']=['ratefreak-'+r+':0.1.2' for r in roles]
        for role in roles:manifest['images' if role in roles[:3] else 'reference_images'][role]={'id':producer,'tag':'ratefreak-'+role+':0.1.2','file':role+'.tar.gz'}
        record=identity.execution_selection(manifest,{r:proof for r in roles},{r:metadata for r in roles})
        return manifest,record,metadata

    def test_execution_record_keeps_producer_evidence_and_rejects_unproved_runtime_claim(self):
        manifest,record,metadata=self.execution_fixture()
        identity.verify_execution_record(record,manifest)
        bad=copy.deepcopy(record);bad['images']['api']['id']='sha256:'+'f'*64;bad['identity_bindings']['api']['observed_id']=bad['images']['api']['id']
        with self.assertRaises(ValueError):identity.verify_execution_record(bad,manifest)
        bad['identity_bindings']['api']['additional_ids']=[bad['images']['api']['id']]
        with self.assertRaises(ValueError):identity.verify_execution_record(bad,manifest)

    def test_acceptance_uses_observed_ids_and_keeps_the_frozen_producer_binding(self):
        import importlib.util
        from pathlib import Path
        from unittest.mock import patch
        spec=importlib.util.spec_from_file_location('portable_acceptance',Path(__file__).with_name('acceptance.py'))
        acceptance=importlib.util.module_from_spec(spec);spec.loader.exec_module(acceptance)
        manifest,record,metadata=self.execution_fixture()
        images={r:v['id'] for r,v in record['images'].items()};refs={r:v['id'] for r,v in record['reference_images'].items()}
        with patch.object(acceptance.operator,'execute',return_value=json.dumps([metadata])):
            selection=acceptance.image_selection(images,reference_images=refs,execution_record=record)
        self.assertEqual(selection['producer_images'],record['producer_images'])
        self.assertEqual({r:v['id'] for r,v in selection['images'].items()},images)

    def test_acceptance_cli_resolves_frozen_inputs_from_bound_execution_file(self):
        import importlib.util,tempfile
        from pathlib import Path
        spec=importlib.util.spec_from_file_location('portable_acceptance_cli',Path(__file__).with_name('acceptance.py'))
        acceptance=importlib.util.module_from_spec(spec);spec.loader.exec_module(acceptance)
        manifest,record,_=self.execution_fixture()
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'execution.json';path.write_text(json.dumps({'format':1,'candidate':record,'baseline':record}))
            values=acceptance.execution_inputs(path,record['producer_images'],record['producer_reference_images'])
            self.assertEqual(values['images'],{r:v['id'] for r,v in record['images'].items()})
            self.assertIsNone(values['baseline'])
            self.assertEqual(len(values['execution_sha256']),64)
            bad=record['producer_images'].copy();bad['api']='sha256:'+'f'*64
            with self.assertRaises(ValueError):acceptance.execution_inputs(path,bad,record['producer_reference_images'])
            args=acceptance.argument_parser().parse_args(['--confirm-disposable','--report-directory',str(Path(temporary)/'reports'),'--images-json',str(path),'--execution-identities-json',str(path)])
            self.assertEqual(args.execution_identities_json,path)

    def test_baseline_selection_retains_verified_producer_and_execution_records(self):
        import prepare
        from pathlib import Path
        from unittest.mock import patch
        manifest,record,_=self.execution_fixture()
        with patch.object(prepare,'validate_bundle',return_value=manifest),patch.object(prepare,'load_bundle',return_value=record):
            result=prepare.baseline_selection(Path('.'),{'version':'0.1.2'},Path('baseline'))
        self.assertEqual(result['images'],record['producer_images'])
        self.assertEqual(result['execution_selection'],record)

    def test_final_receipts_bind_observed_ids_and_the_exact_execution_file(self):
        import tempfile,hashlib
        from pathlib import Path
        from release_manifest import validate_execution_evidence
        manifest,record,_=self.execution_fixture()
        records={'format':1,'candidate':record,'baseline':record}
        fresh={'observedCandidateImages':{r:v['id'] for r,v in record['images'].items()},'observedReferenceImages':{r:v['id'] for r,v in record['reference_images'].items()}}
        upgrade={**fresh,'observedBaselineImages':fresh['observedCandidateImages'],'observedBaselineReferenceImages':fresh['observedReferenceImages']}
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);raw=json.dumps(records).encode();(root/'execution-identities.json').write_bytes(raw)
            fresh['execution_identities_sha256']=hashlib.sha256(raw).hexdigest();upgrade['execution_identities_sha256']=fresh['execution_identities_sha256']
            validate_execution_evidence(root,manifest,manifest,fresh,upgrade)
            upgrade['observedBaselineImages']={}
            with self.assertRaises(ValueError):validate_execution_evidence(root,manifest,manifest,fresh,upgrade)
            upgrade['observedBaselineImages']=fresh['observedCandidateImages'];fresh['execution_identities_sha256']='f'*64
            with self.assertRaises(ValueError):validate_execution_evidence(root,manifest,manifest,fresh,upgrade)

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

    def test_older_api_empty_fields_match_omission_without_hiding_nondefaults(self):
        base={'Labels':{'release':'fixed'}}
        old={**base,'Cmd':None,'Entrypoint':[],'Env':None,'Volumes':{},'OnBuild':None,'Image':''}
        self.assertEqual(identity.runtime_config(base),identity.runtime_config(old))
        for key,value in [('Cmd',['unexpected']),('Entrypoint',['shell']),('Env',['X=1']),('Volumes',{'/data':{}}),('OnBuild',['RUN echo x']),('Image','unexpected')]:
            self.assertNotEqual(identity.runtime_config(base),identity.runtime_config({**old,key:value}))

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
