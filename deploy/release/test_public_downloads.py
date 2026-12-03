"""Public release verification uses final URLs, no credentials or payload cache."""
import contextlib,hashlib,io
from pathlib import Path
import unittest
from unittest.mock import patch
try:
    import public_downloads as public
except ModuleNotFoundError:
    public=None

class PublicDownloadTests(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(public)
        self.payloads={'sources-manifest.json':b'index','dependency-sources-001.tar.gz':b'qualified source bytes'}
        self.inventory={'format':1,'version':'0.1.2','contract_assets':sorted(self.payloads),
            'assets':{name:{'bytes':len(raw),'sha256':hashlib.sha256(raw).hexdigest(),'url':'https://invalid.example/ignored-draft-url'} for name,raw in self.payloads.items()}}
        self.requests=[]
        outer=self
        class Opener:
            def open(self,request,timeout):
                outer.requests.append(request)
                return io.BytesIO(outer.payloads[request.full_url.rsplit('/',1)[1]])
        self.opener=Opener()
    def test_exact_public_hash_closure_uses_permanent_urls_without_credentials(self):
        with contextlib.redirect_stdout(io.StringIO()),patch('subprocess.run',side_effect=AssertionError('no processes')):
            result=public.verify(self.inventory,opener=self.opener)
        self.assertTrue(result['complete']);self.assertFalse(result['account_credentials_used'])
        self.assertEqual(set(result['assets']),set(self.payloads))
        for request in self.requests:
            self.assertTrue(request.full_url.startswith('https://github.com/RogelioRomo/ratefreak/releases/download/v0.1.2/'))
            self.assertFalse(request.has_header('Authorization'));self.assertFalse(request.has_header('Cookie'))
    def test_wrong_hash_or_size_never_returns_a_complete_receipt(self):
        for raw in (b'changed bytes',b''):
            self.payloads['dependency-sources-001.tar.gz']=raw
            with self.assertRaises(ValueError):public.verify(self.inventory,opener=self.opener)
    def test_unsafe_duplicate_or_unindexed_names_refuse_before_network(self):
        for names in (['../escape'],['sources-manifest.json']*2,['missing.tar.gz']):
            self.inventory['contract_assets']=names
            with self.assertRaises(ValueError):public.verify(self.inventory,opener=self.opener)
            self.assertEqual(self.requests,[])
