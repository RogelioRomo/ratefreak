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
    def test_baseline_uses_only_installation_and_manifest_with_published_checksum(self):
        a=driver()
        assets=[{'id':1,'name':'ratefreak-0.1.1-linux-amd64.tar','size':946391040},
                {'id':2,'name':'SHA256SUMS','size':1032},
                {'id':3,'name':'sources-manifest.json','size':117377},
                {'id':4,'name':'dependency-sources-001.tar.gz','size':529894532}]
        chosen=a.baseline_assets({'tag_name':'v0.1.1','draft':False,'prerelease':False,'assets':assets})
        self.assertEqual(set(chosen),{'ratefreak-0.1.1-linux-amd64.tar','SHA256SUMS','sources-manifest.json'})
        for changed in [{'draft':True},{'prerelease':True},{'tag_name':'v0.1.0'},
                        {'assets':assets+assets[:1]},{'assets':assets[1:]}]:
            with self.subTest(changed=changed),self.assertRaises(ValueError):
                a.baseline_assets({'tag_name':'v0.1.1','draft':False,'prerelease':False,'assets':assets,**changed})

    def test_checksum_parser_rejects_duplicate_or_missing_selected_assets(self):
        a=driver()
        text='a'*64+'  installation.tar\n'+'b'*64+'  ignored-source.tar.gz\n'
        self.assertEqual(a.selected_checksums(text,{'installation.tar'}),{'installation.tar':'a'*64})
        for invalid in [text+text,text.replace('installation.tar','missing.tar'),'oops']:
            with self.subTest(invalid=invalid),self.assertRaises(ValueError):a.selected_checksums(invalid,{'installation.tar'})

    def test_summary_contains_only_allowlisted_receipts_not_private_fixture(self):
        a=driver()
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'fresh').mkdir();(root/'fresh/acceptance.json').write_text('{"https":true}')
            (root/'browser-fixture.json').write_text('{"password":"private"}')
            (root/'maintenance-acceptance.json').write_text('{"complete":true}')
            result=a.public_results(root)
            self.assertEqual(set(result),{'fresh/acceptance.json','maintenance-acceptance.json'})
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

    def test_hosted_workflow_has_no_registry_writes_builds_or_large_artifacts(self):
        import workflow_checks
        path=Path(__file__).resolve().parents[2]/'.github/workflows/release-acceptance.yml'
        workflow_checks.check(path)
        text=path.read_text()
        for forbidden in ('packages: write','contents: write','docker build','docker push','upload-artifact','actions/cache','self-hosted'):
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
