import datetime
import json
import time
import unittest
import urllib.error
from unittest.mock import patch
import source_links

class SourceLinkTests(unittest.TestCase):
    def test_expiry_is_required_and_bounded(self):
        expiry=int(time.time())+1200
        stamp=datetime.datetime.fromtimestamp(expiry,datetime.timezone.utc).isoformat().replace('+00:00','Z')
        self.assertEqual(source_links.link_expiry('https://release-assets.githubusercontent.com/file?se='+stamp),expiry)
        for suffix in ['', '?se=2000-01-01T00:00:00Z', '?jwt=invalid']:
            with self.subTest(suffix=suffix),self.assertRaises(ValueError):source_links.link_expiry('https://release-assets.githubusercontent.com/file'+suffix)

    def test_owner_token_is_sent_only_to_fixed_github_api(self):
        headers={'Location':'https://release-assets.githubusercontent.com/file?sig=one-file'}
        error=urllib.error.HTTPError('https://api.github.com',302,'Found',headers,None)
        with patch('source_links.urllib.request.OpenerDirector.open',side_effect=error) as opened:
            self.assertEqual(source_links.capability_url(11,'owner-token'),headers['Location'])
            self.assertEqual(opened.call_args.args[0].full_url,'https://api.github.com/repos/RogelioRomo/ratefreak/releases/assets/11')
            self.assertIn('owner-token',opened.call_args.args[0].get_header('Authorization'))

    def fixture(self):
        part={'name':'reviewed-source-materials-0.1.2.tar.gz','bytes':4,'sha256':'a'*64}
        owner={'id':7,'login':'RogelioRomo'}
        asset={'id':11,'name':part['name'],'size':4,'state':'uploaded','digest':'sha256:'+'a'*64,'uploader':owner}
        release={'id':17,'tag_name':'v0.1.2','draft':True,'author':owner,'assets':[asset]}
        def api(path):
            if path=='user':return owner
            if path=='repos/RogelioRomo/ratefreak':return {'owner':owner}
            return [release]
        return {'version':'0.1.2','parts':[part]},release,api

    def test_secret_contains_only_file_capabilities_and_public_metadata(self):
        manifest,release,api=self.fixture()
        with patch.object(source_links,'gh_json',side_effect=api),patch.object(source_links.subprocess,'check_output',return_value='reusable-owner-token'),patch.object(source_links,'capability_url',return_value='https://release-assets.githubusercontent.com/file?sig=file-only'),patch.object(source_links,'link_expiry',return_value=int(time.time())+1200),patch.object(source_links.subprocess,'run') as setter:
            result=source_links.prepare(manifest,set_secret=True)
        self.assertTrue(result['secret_set']);self.assertEqual(result['asset_ids'],[11])
        self.assertNotIn('reusable-owner-token',setter.call_args.kwargs['input'])
        self.assertNotIn('reusable-owner-token',json.dumps(result))
        self.assertEqual(setter.call_args.args[0],['gh','secret','set','RATEFREAK_REVIEWED_SOURCE_DOWNLOADS','--repo','RogelioRomo/ratefreak'])
        self.assertIn('sig=file-only',setter.call_args.kwargs['input'])

    def test_changed_upload_hash_or_owner_never_sets_a_secret(self):
        for change in ['hash','owner']:
            manifest,release,api=self.fixture()
            if change=='hash':release['assets'][0]['digest']='sha256:'+'b'*64
            if change=='owner':release['author']={'id':8}
            with self.subTest(change=change),patch.object(source_links,'gh_json',side_effect=api),patch.object(source_links.subprocess,'check_output',return_value='owner-token'),patch.object(source_links.subprocess,'run') as setter,self.assertRaises(ValueError):source_links.prepare(manifest,set_secret=True)
            setter.assert_not_called()
