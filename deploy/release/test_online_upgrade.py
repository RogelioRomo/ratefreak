"""The operational baseline is the published exact installer, never mutable source."""
import copy
import unittest


class BaselineTests(unittest.TestCase):
    def test_exact_published_baseline_asset_is_selected(self):
        from online_upgrade import baseline_asset
        row={'id':17,'name':'ratefreak-0.1.2-linux-amd64-online.tar.gz',
             'size':3821120,'digest':'sha256:ba953ce85d78ebc3e4d63ccc1b4fae0e3b8221173b2613c2dc26faa7759c1998'}
        release={'tag_name':'v0.1.2','draft':False,'prerelease':False,'assets':[row]}
        self.assertEqual(baseline_asset(release),row)
        for mutate in [lambda r:r.update(draft=True),lambda r:r.update(tag_name='v0.1.3'),
                       lambda r:r['assets'][0].update(digest='sha256:'+'f'*64),
                       lambda r:r['assets'].append(copy.deepcopy(row))]:
            changed=copy.deepcopy(release);mutate(changed)
            with self.subTest(release=changed),self.assertRaises(ValueError):baseline_asset(changed)


class QualificationTests(unittest.TestCase):
    def test_upgrade_passes_registry_proof_from_verified_baseline_document(self):
        import hashlib,json,tempfile
        from pathlib import Path
        from unittest.mock import MagicMock,patch
        import online_upgrade as q
        with tempfile.TemporaryDirectory() as temporary:
            work=Path(temporary);raw=b'fixture installer'
            prior={'version':q.BASELINE_VERSION,'revision':q.BASELINE_REVISION,
                'images':{r:{'manifest_digest':'sha256:'+str(i)*64} for i,r in enumerate(('api','web','tools'),1)},
                'reference_images':{r:{'manifest_digest':'sha256:'+str(i)*64} for i,r in enumerate(('postgres','caddy'),4)}}
            old={'images':{'api':'old'},'reference_images':{'postgres':'old'},'selection':{'version':'0.1.2'}}
            current={'selection':{'version':'0.1.3'}}
            acceptance=MagicMock();acceptance.acquire_online.side_effect=[old,current]
            def run(directory,reports,**kwargs):
                reports.mkdir()
                receipt={'https':True,'dataPreserved':True,'upgrade':True,
                    'upgradePreservation':{'original_column_rows_preserved':True,'originalArtworkAndKeysPreserved':True}}
                (reports/'acceptance.json').write_text(json.dumps(receipt))
            acceptance.run_online.side_effect=run
            github=MagicMock();github.download.side_effect=lambda asset,path,maximum:path.write_bytes(raw)
            with patch.object(q,'baseline_asset',return_value={}),patch.object(q,'BASELINE_BYTES',len(raw)), \
                 patch.object(q,'BASELINE_SHA256',hashlib.sha256(raw).hexdigest()), \
                 patch('registry_workflow.extract_materials'),patch('online.validate_online',return_value=prior):
                q.qualify_upgrade(work,work/'online',{},acceptance,github)
            kwargs=acceptance.run_online.call_args_list[1].kwargs
            expected={r:i['manifest_digest'] for g in ('images','reference_images') for r,i in prior[g].items()}
            self.assertEqual(kwargs['baseline_registry_digests'],expected)
