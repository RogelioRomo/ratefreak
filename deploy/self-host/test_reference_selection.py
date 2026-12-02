"""Import preflight and immutable reference selection contracts."""
import copy,hashlib,io,json,tarfile,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import ratefreak as cli
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'release'))
import versioning


class ReferenceSelectionTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)/'instance';self.config=cli.initialize(self.root,'https://reader.example',False)
        self.apps={n:{'tag':'ratefreak-'+n+':0.1.0','id':'sha256:'+str(i)*64} for i,n in enumerate(['api','web','tools'])}
        self.refs={n:{'tag':'ratefreak-'+n+':0.1.0','id':'sha256:'+str(i)*64} for i,n in enumerate(['postgres','caddy'],3)}
        cli.write_state(self.root/'release-selection.json',{'images':self.apps,'reference_images':self.refs})
    def tearDown(self):self.temp.cleanup()
    def resolved(self):return {'services':{**{s:{'image':self.apps[k]['id']} for s,k in {'api':'api','web':'web','tools':'tools','migrate':'tools','storage-init':'tools'}.items()},**{n:{'image':v['id']} for n,v in self.refs.items()}}}
    def test_selected_references_are_immutable_and_override_inherited_env(self):
        self.assertTrue(hasattr(cli,'selected_reference_images'),'reference selection API missing')
        self.assertEqual(cli.selected_reference_images(self.root),{'postgres':'sha256:'+'3'*64,'caddy':'sha256:'+'4'*64})
        with patch.dict(cli.os.environ,{'RATEFREAK_POSTGRES_IMAGE':'untrusted','RATEFREAK_CADDY_IMAGE':'untrusted'}),patch.object(cli,'execute',return_value=json.dumps(self.resolved())):
            _,env=cli.compose(self.root,self.config,'caddy')
        self.assertEqual(env['RATEFREAK_POSTGRES_IMAGE'],'sha256:'+'3'*64);self.assertEqual(env['RATEFREAK_CADDY_IMAGE'],'sha256:'+'4'*64)
    def test_malformed_selected_reference_metadata_is_rejected_as_operator_error(self):
        for key in ['id','tag']:
            for value in [None,42,[],{}]:
                refs=copy.deepcopy(self.refs);refs['postgres'][key]=value
                cli.write_state(self.root/'release-selection.json',{'images':self.apps,'reference_images':refs})
                with self.subTest(key=key,value=value),self.assertRaises(cli.OperatorError):cli.selected_reference_images(self.root)

    def test_reference_compose_override_is_rejected_for_both_bundle_and_source(self):
        for mode in ('bundle','source'):
            cli.write_state(self.root/'release-selection.json',{'mode':mode,'images':self.apps,'reference_images':self.refs})
            for role in ('postgres','caddy'):
                resolved=self.resolved();resolved['services'][role]['image']='untrusted'
                with patch.object(cli,'execute',return_value=json.dumps(resolved)),self.subTest(mode=mode,role=role),self.assertRaises(cli.OperatorError):cli.compose(self.root,self.config,'caddy')
    def test_source_selection_captures_both_reference_ids_before_replacing_receipt(self):
        cli.write_state(self.root/'migrated.json',{'old':True})
        with patch.object(cli,'release_images',return_value={n:x['id'] for n,x in self.apps.items()}),patch.object(cli,'execute',return_value='sha256:'+'3'*64+'\nsha256:'+'4'*64+'\n'):cli.select_source(self.root)
        self.assertEqual(cli.selected_images(self.root),{n:x['id'] for n,x in self.apps.items()})
        saved=json.loads((self.root/'release-selection.json').read_text());self.assertEqual(set(saved.get('reference_images',{})),{'postgres','caddy'});self.assertEqual(saved['reference_images']['postgres']['id'],'sha256:'+'3'*64);self.assertFalse((self.root/'migrated.json').exists())
    def test_failed_reference_inspection_preserves_old_selection_and_acceptance(self):
        cli.write_state(self.root/'migrated.json',{'old':True});before=(self.root/'release-selection.json').read_bytes()
        with patch.object(cli,'release_images',return_value={n:x['id'] for n,x in self.apps.items()}),patch.object(cli,'execute',return_value='missing'),self.assertRaises(cli.OperatorError):cli.select_source(self.root)
        self.assertEqual((self.root/'release-selection.json').read_bytes(),before);self.assertTrue((self.root/'migrated.json').exists())

    def test_legacy_source_without_references_keeps_local_tag_selection(self):
        cli.write_state(self.root/'release-selection.json',{'mode':'source','images':{n:{'id':x['id'],'tag':'ratefreak-'+n+':local'} for n,x in self.apps.items()}})
        self.assertEqual(cli.selected_images(self.root),{n:'ratefreak-'+n+':local' for n in self.apps})
    def test_source_build_refreshes_every_runtime_before_selection(self):
        from argparse import Namespace
        calls=[]
        package=Path(self.temp.name)/'source/deploy/self-host';package.mkdir(parents=True)
        def execute(command,env=None,capture=False):
            calls.append(command)
            if command[:3]==['docker','image','inspect']:
                return '\n'.join(['sha256:'+'1'*64]*len(command[5:]))
        with patch.object(cli,'stopped_writers'),patch.object(cli,'execute',side_effect=execute),patch('versioning.read_identity',return_value={'version':'0.1.0','revision':'a'*40}),patch.object(cli,'PACKAGE',package):
            cli.dispatch(Namespace(command='build'),self.root,self.config,['compose'],{})
        builds=[x for x in calls if x[:2]==['docker','build']]
        self.assertEqual(len(builds),5)
        for command in builds:
            self.assertIn('--pull',command)
            self.assertEqual(command[command.index('--no-cache-filter')+1],'runtime')
        saved=json.loads((self.root/'release-selection.json').read_text())
        self.assertEqual(set(saved['images']),{'api','web','tools'});self.assertEqual(set(saved['reference_images']),{'postgres','caddy'})
