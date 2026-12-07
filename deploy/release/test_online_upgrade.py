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
