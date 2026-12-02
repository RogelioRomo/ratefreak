"""Fail-closed inputs for disposable hosted application qualification."""
import importlib.util
from pathlib import Path
import tempfile
import unittest


def driver():
    spec=importlib.util.spec_from_file_location('live_acceptance',Path(__file__).with_name('live_acceptance.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


class LiveAcceptanceTests(unittest.TestCase):


    def test_summary_contains_only_allowlisted_receipts_not_private_fixture(self):
        a=driver()
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'startup.json').write_text('{"https":true}')
            (root/'browser-fixture.json').write_text('{"password":"private"}')
            (root/'source-download-verification.json').write_text('{"complete":true}')
            result=a.public_results(root)
            self.assertEqual(set(result),{'startup.json','source-download-verification.json'})
            self.assertNotIn('private',str(result))

    def test_acceptance_dispatch_is_bound_to_its_own_workflow(self):
        from test_workflows import RegistryTrustTests
        from workflow_checks import validate_registry_dispatch
        fixture=RegistryTrustTests();fixture.setUp()
        path='.github/workflows/release-acceptance.yml'
        ctx={**fixture.context,'workflow_ref':'RogelioRomo/ratefreak/'+path+'@refs/heads/main'}
        run={**fixture.run,'path':path}
        validate_registry_dispatch(ctx,fixture.repository,fixture.owner,run,'a'*40,today='2026-11-30',workflow_path=path)
        with self.assertRaises(ValueError):
            validate_registry_dispatch(ctx,fixture.repository,fixture.owner,fixture.run,'a'*40,today='2026-11-30',workflow_path=path)

    def test_hosted_workflow_separates_draft_reads_from_readonly_startup(self):
        import workflow_checks
        path=Path(__file__).resolve().parents[2]/'.github/workflows/release-acceptance.yml'
        workflow_checks.check(path,policy='acceptance')
        text=path.read_text()
        for forbidden in ('packages: write','docker build','docker push','upload-artifact','actions/cache','self-hosted'):
            self.assertNotIn(forbidden,text)
        self.assertIn('runs-on: ubuntu-24.04',text)
        self.assertIn('if: always()',text)

    def test_exported_policies_keep_service_owner_and_journal_uses_runner_owner(self):
        from unittest.mock import patch
        a=driver()
        with patch('shutil.copyfile'),patch('os.chmod') as mode,patch('os.chown') as owner:
            exec(a.export_record_script(1001,1001),{})
        self.assertEqual(owner.call_args_list[0].args,('/audit/current-journal.jsonl',1001,1001))
        self.assertEqual(owner.call_args_list[1].args,('/audit/current-tmdb-policy.json',10001,10001))
        self.assertEqual(owner.call_args_list[2].args,('/audit/current-igdb-policy.json',10001,10001))
        self.assertEqual([c.args[1] for c in mode.call_args_list],[0o600]*3)

class NativeDeliveryAcceptanceTests(unittest.TestCase):
    def test_dispatch_requires_exact_installer_and_source_receipt_approval(self):
        import os
        from unittest.mock import patch
        a=driver()
        for env in [{},{'PUBLICATION_DIGEST':'sha256:'+'a'*64},
                    {'PUBLICATION_DIGEST':'sha256:'+'a'*64,'APPROVED_INSTALLER_SHA256':'b'*64}]:
            with patch.dict(os.environ,env,clear=True),patch.object(a,'read_inventory',side_effect=AssertionError('read before approval')):
                with self.assertRaises(ValueError):a.restore_online(Path('/unused'),None,{},None,None)

    def test_source_download_verification_hashes_each_draft_asset_and_removes_payload(self):
        import json
        import test_online
        import source_delivery
        from distribution import file_entry
        a=driver();fixture=test_online.OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.package()
        source=fixture.root/'sources'
        source_delivery.prepare_online_sources(fixture.f.root,fixture.out,fixture.root/'delivery-tools-source.tar.gz',source,access_mode='authenticated-draft')
        receipt=json.loads((source/'source-delivery-receipt.json').read_text());assets=[]
        for i,(name,row) in enumerate(receipt['assets'].items()):assets.append({'id':i+1,'name':name,'size':row['bytes']})
        downloaded=[]
        class GitHub:
            def draft_release(self,version):return {'id':17,'draft':True,'tag_name':'v'+version,'assets':assets}
            def download(self,asset,path,maximum):
                downloaded.append(asset['name']);path.write_bytes((source/asset['name']).read_bytes())
        work=fixture.root/'download-check';work.mkdir()
        result=a.verify_source_downloads(work,GitHub(),receipt)
        self.assertEqual(set(downloaded),set(receipt['assets']))
        self.assertEqual(list(work.iterdir()),[])
        self.assertEqual(result['access_mode'],'authenticated-draft')
        (source/'delivery-tools-source.tar.gz').write_bytes(b'changed')
        with self.assertRaises(ValueError):a.verify_source_downloads(work,GitHub(),receipt)
        self.assertEqual(list(work.iterdir()),[])

    def test_restore_executes_only_extracted_owner_approved_installer(self):
        import json,os
        from unittest.mock import patch,Mock
        import staging
        from test_staging import MemoryStore
        from test_online_pipeline import NativePublicationTests
        from distribution import file_entry
        from online import archive_name
        fixture=NativePublicationTests();fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.prepare()
        store=MemoryStore()
        envelope=staging.stage_directory(fixture.output,{**fixture.source_proof['provenance'],'kind':'publication'},store)
        a=driver();acceptance=Mock()
        env={'PUBLICATION_DIGEST':envelope['digest'],
             'APPROVED_INSTALLER_SHA256':file_entry(fixture.output/archive_name(fixture.f.f.manifest))['sha256'],
             'APPROVED_SOURCE_RECEIPT_SHA256':file_entry(fixture.sources/'source-delivery-receipt.json')['sha256']}
        work=fixture.f.root/'hosted';work.mkdir()
        with patch.dict(os.environ,env),patch.object(a,'FROZEN_VERSION','0.1.0'),patch.object(a,'REVISION','a'*40), \
                patch.object(a,'GhcrStore',return_value=store),patch.object(a,'origin'), \
                patch.object(a,'acceptance_module',return_value=acceptance):
            selected,downloaded,document=a.restore_online(work,None,{},None,None)
            self.assertEqual(downloaded,work/'downloaded')
            self.assertEqual((downloaded/'online-release.json').read_bytes(),(fixture.f.out/'online-release.json').read_bytes())
            acceptance.configure_operator.assert_called_once_with(work/'operator',downloaded/'delivery-tools.json')
            # Reapproval cannot be bypassed using the unchanged outer envelope.
            other=fixture.f.root/'wrong-approval';other.mkdir();os.environ['APPROVED_INSTALLER_SHA256']='f'*64
            acceptance.configure_operator.reset_mock()
            with self.assertRaises(ValueError):a.restore_online(other,None,{},None,None)
            acceptance.configure_operator.assert_not_called()

class StartupIngressTests(unittest.TestCase):
    def test_disposable_ingress_obeys_selected_immutable_image_contract(self):
        import json
        from unittest.mock import patch
        import ratefreak as operator
        a=driver()
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)/'instance'
            config=operator.initialize(root,'https://localhost:9443',True)
            selection={'mode':'online','images':{},'reference_images':{}}
            for i,role in enumerate(('api','web','tools','postgres','caddy'),1):
                group='images' if role in {'api','web','tools'} else 'reference_images'
                selection[group][role]={'id':'sha256:'+str(i)*64,'tag':'ratefreak-'+role+':online-'+'a'*64}
            operator.write_state(root/'release-selection.json',selection)
            override=a.startup_ingress(root,Path('/verified/online'),selection,9443)
            operator.write_state(root/'compose.override.yaml',override)
            services={role:{'image':image['id']} for group in ('images','reference_images') for role,image in selection[group].items()}
            services.update(migrate={'image':selection['images']['tools']['id']},**{'storage-init':{'image':selection['images']['tools']['id']}})
            services['caddy']['image']=override['services']['caddy']['image']
            with patch.object(operator,'execute',return_value=json.dumps({'services':services})):
                _,environment=operator.compose(root,config)
            self.assertEqual(environment['RATEFREAK_CADDY_IMAGE'],selection['reference_images']['caddy']['id'])

class SplitSourceCheckTests(unittest.TestCase):
    def test_source_check_never_starts_application_or_uses_docker_credentials(self):
        import json,os
        from unittest.mock import patch,Mock
        import test_online
        import online
        fixture=test_online.OnlineTests();fixture.setUp();self.addCleanup(fixture.doCleanups);fixture.package()
        a=driver();publication=fixture.root/'ratefreak-live-acceptance/publication'
        def restore(*args):
            publication.mkdir()
            (publication/'source-delivery-receipt.json').write_text('{}')
            return Mock(),fixture.out,online.validate_online(fixture.out)
        env={'RUNNER_TEMP':str(fixture.root),'GITHUB_TOKEN':'fixture',
             'PUBLICATION_DIGEST':'sha256:'+'a'*64,'APPROVED_INSTALLER_SHA256':'b'*64,
             'APPROVED_SOURCE_RECEIPT_SHA256':'c'*64}
        with patch.dict(os.environ,env),patch.object(tempfile,'tempdir',None), \
                patch.object(a,'GitHub'),patch.object(a,'context',return_value=({},None,None)), \
                patch('runner_storage.check_capacity',return_value={'available_bytes':40*1024**3}), \
                patch.object(a,'restore_online',side_effect=restore), \
                patch.object(a,'verify_source_downloads',return_value={'complete':True,'access_mode':'authenticated-draft','assets':{}}), \
                patch.object(a,'startup',side_effect=AssertionError('source check started application')), \
                patch.object(a,'docker_credentials',side_effect=AssertionError('source check accessed Docker credentials')), \
                patch.object(a,'summary'):
            a.main('sources')
        work=publication.parent
        self.assertFalse((work/'startup.json').exists())
        receipt=json.loads((work/'source-download-verification.json').read_text())
        self.assertEqual(receipt['publication_digest'],env['PUBLICATION_DIGEST'])
        self.assertEqual(receipt['source_receipt_sha256'],env['APPROVED_SOURCE_RECEIPT_SHA256'])
