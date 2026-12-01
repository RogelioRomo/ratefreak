import io
import json
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
try:
    from source_downloads import SourceDownloads
except ModuleNotFoundError:
    SourceDownloads=None

class SourceDownloadTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(SourceDownloads, 'bounded draft source download adapter missing')
        self.doc={'format':1,'repository':'RogelioRomo/ratefreak','version':'0.1.2','expires_at':int(time.time())+1800,
                  'release':{'id':17,'tag_name':'v0.1.2','draft':True,'author':{'id':7}},
                  'assets':[{'id':11,'name':'reviewed-source-materials-0.1.2.tar.gz','size':4,'state':'uploaded','uploader':{'id':7},'url':'https://release-assets.githubusercontent.com/github-production-release-asset/1/file?sig=short-lived'}]}
    def client(self):return SourceDownloads(json.dumps(self.doc),'0.1.2',{'id':7})
    def test_exact_asset_metadata_and_bounded_download_without_github_authorization(self):
        client=self.client();asset=client.get('/repos/RogelioRomo/ratefreak/releases/assets/11')
        with tempfile.TemporaryDirectory() as temporary,patch.object(client.opener,'open',return_value=io.BytesIO(b'data')) as opened:
            path=Path(temporary)/'part';client.download(asset,path,10)
            self.assertEqual(path.read_bytes(),b'data')
            self.assertFalse(opened.call_args.args[0].has_header('Authorization'))
        self.assertTrue(client.draft_release('0.1.2')['draft'])
    def test_expired_wrong_repository_version_owner_or_duplicate_input_rejected(self):
        for change in ['expiry','long_expiry','repository','version','author','uploader','duplicate']:
            self.setUp()
            if change=='expiry':self.doc['expires_at']=int(time.time())-1
            if change=='long_expiry':self.doc['expires_at']=int(time.time())+10000
            if change=='repository':self.doc['repository']='other/project'
            if change=='version':self.doc['version']='0.1.3'
            if change=='author':self.doc['release']['author']={'id':8}
            if change=='uploader':self.doc['assets'][0]['uploader']={'id':8}
            if change=='duplicate':self.doc['assets']*=2
            with self.subTest(change=change),self.assertRaises(ValueError):self.client()
    def test_unsafe_urls_and_redirects_rejected_without_exposing_link(self):
        for url in ['http://release-assets.githubusercontent.com/file','https://attacker.test/file','https://localhost/file','https://user:pass@release-assets.githubusercontent.com/file','https://release-assets.githubusercontent.com:8443/file','https://release-assets.githubusercontent.com/file\nsecret']:
            self.setUp();self.doc['assets'][0]['url']=url
            with self.subTest(url=url),self.assertRaises(ValueError):self.client()
        self.setUp();client=self.client()
        import urllib.request
        redirect=next(h for h in client.opener.handlers if isinstance(h,urllib.request.HTTPRedirectHandler))
        with self.assertRaises(ValueError):redirect.redirect_request(None,None,302,'',{},'https://attacker.test/file')
    def test_oversized_response_or_existing_target_is_preserved_safely(self):
        client=self.client();asset=client.get('/repos/RogelioRomo/ratefreak/releases/assets/11')
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'part';path.write_bytes(b'preserve')
            with self.assertRaises(FileExistsError):client.download(asset,path,10)
            self.assertEqual(path.read_bytes(),b'preserve');path.unlink()
            with patch.object(client.opener,'open',return_value=io.BytesIO(b'too-long')),self.assertRaises(ValueError):client.download(asset,path,10)
            self.assertFalse(path.exists())
        for route in ['/repos/other/repo/releases/assets/11','/repos/RogelioRomo/ratefreak/releases/assets/12']:
            with self.assertRaises(ValueError):client.get(route)
