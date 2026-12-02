"""Exercise registry HTTP boundaries without credentials or network access."""
import hashlib
import http.client
import io
import json
from pathlib import Path
import tempfile
import unittest
import urllib.error
from unittest.mock import patch
try:
    import ghcr
except ModuleNotFoundError:
    ghcr=None

class Response(io.BytesIO):
    def __init__(self,raw=b'',headers=None):super().__init__(raw);self.headers=headers or {}

class GhcrTests(unittest.TestCase):
    def setUp(self):self.assertIsNotNone(ghcr,'GHCR transport adapter missing')

    def test_only_project_ghcr_repositories_can_receive_credentials(self):
        for repository in ['evil.test/rogelioromo/ratefreak-review','ghcr.io/other/project','ghcr.io/rogelioromo/ratefreak-review/../escape','ghcr.io/rogelioromo/ratefreak-anything']:
            with self.subTest(repository=repository),self.assertRaises(ValueError):ghcr.GhcrStore(repository,username='owner',password='secret')

    def test_anonymous_manifest_digest_and_download_size_are_checked(self):
        raw=b'opaque manifest';identity='sha256:'+hashlib.sha256(raw).hexdigest();calls=[]
        def open_request(request,**kwargs):
            calls.append(request)
            if '/token?' in request.full_url:return Response(b'{"token":"anonymous-token"}')
            return Response(raw,{'Docker-Content-Digest':identity})
        store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review')
        with patch.object(store.opener,'open',side_effect=open_request):self.assertEqual(store.manifest(identity),raw)
        self.assertNotIn('Authorization',calls[0].headers)
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'blob'
            with patch.object(store.opener,'open',return_value=Response(b'12345')):
                with self.assertRaises(ValueError):store.blob({'digest':identity,'size':4},path)
            self.assertFalse(path.exists())

    def test_manifest_retries_disconnected_token_and_metadata_reads(self):
        raw=b'exact manifest';identity='sha256:'+hashlib.sha256(raw).hexdigest()
        store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review')
        with patch.object(store.opener,'open',side_effect=[http.client.RemoteDisconnected(),Response(b'{"token":"token"}'),http.client.RemoteDisconnected(),Response(raw)]) as opened,patch('time.sleep') as sleep:
            self.assertEqual(store.manifest(identity),raw)
        self.assertEqual(opened.call_count,4)
        self.assertEqual(sleep.call_count,2)

    def test_disconnected_read_has_bounded_retries_and_safe_context(self):
        store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review')
        with patch.object(store.opener,'open',side_effect=http.client.RemoteDisconnected()) as opened,patch('time.sleep') as sleep:
            with self.assertRaisesRegex(OSError,'GET ghcr.io/token failed after 3 attempts') as caught:store.manifest('candidate')
        self.assertEqual(opened.call_count,3)
        self.assertEqual(sleep.call_count,2)
        self.assertNotIn('scope=',str(caught.exception))

    def test_disconnect_never_retries_registry_writes(self):
        store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review');store.token='token'
        for method in ['POST','PUT']:
            with self.subTest(method=method),patch.object(store.opener,'open',side_effect=http.client.RemoteDisconnected()) as opened,patch('time.sleep') as sleep:
                with self.assertRaisesRegex(OSError,method+' ghcr.io/v2/rogelioromo/ratefreak-review/blobs/uploads/session failed after 1 attempt') as caught:
                    store._request('blobs/uploads/session?state=secret',method=method,data=b'')
                opened.assert_called_once();sleep.assert_not_called()
                self.assertNotIn('secret',str(caught.exception))

    def test_http_errors_are_not_retried(self):
        store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review');store.token='token'
        with patch.object(store.opener,'open',side_effect=urllib.error.HTTPError('https://ghcr.io',403,'denied',{},None)) as opened,patch('time.sleep') as sleep:
            with self.assertRaises(urllib.error.HTTPError):store.manifest('candidate')
            opened.assert_called_once();sleep.assert_not_called()

    def test_upload_streams_file_and_rejects_cross_host_upload_location(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'image';path.write_bytes(b'opaque frozen image');calls=[]
            store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review',username='owner',password='secret')
            def open_request(request,**kwargs):
                calls.append(request)
                if '/token?' in request.full_url:return Response(b'{"token":"write-token"}')
                if request.method=='HEAD':raise urllib.error.HTTPError(request.full_url,404,'missing',{},None)
                if request.method=='POST':return Response(headers={'Location':'https://evil.test/uploads/123'})
                raise AssertionError(request.method)
            with patch.object(store.opener,'open',side_effect=open_request),self.assertRaises(ValueError):store.put_blob(path)
            self.assertFalse(any(c.full_url.startswith('https://evil.test') for c in calls))

    def test_blob_upload_sends_exact_file_bytes_and_retries_existing_blob(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'image';path.write_bytes(b'exact image');expected='sha256:'+hashlib.sha256(b'exact image').hexdigest();uploaded=[]
            store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review',username='owner',password='secret')
            def open_request(request,**kwargs):
                if '/token?' in request.full_url:return Response(b'{"token":"write-token"}')
                if request.method=='HEAD':raise urllib.error.HTTPError(request.full_url,404,'missing',{},None)
                if request.method=='POST':return Response(headers={'Location':'/v2/rogelioromo/ratefreak-review/blobs/uploads/123'})
                if request.method=='PUT':
                    uploaded.append(request.data.read());self.assertEqual(request.get_header('Content-length'),'11');return Response(headers={'Docker-Content-Digest':expected})
                raise AssertionError(request.method)
            with patch.object(store.opener,'open',side_effect=open_request):self.assertEqual(store.put_blob(path),expected)
            self.assertEqual(uploaded,[b'exact image'])
            with patch.object(store.opener,'open',return_value=Response()):self.assertEqual(store.put_blob(path),expected)

    def test_ghcr_upload_session_location_and_opaque_query_are_preserved(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'image';path.write_bytes(b'exact image')
            expected='sha256:'+hashlib.sha256(path.read_bytes()).hexdigest()
            location='/v2/rogelioromo/ratefreak-review/blobs/upload/session-id?state=opaque%2ftoken&empty=&part=one&part=two'
            uploaded=[]
            store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review',username='owner',password='secret')
            def open_request(request,**kwargs):
                if '/token?' in request.full_url:return Response(b'{"token":"write-token"}')
                if request.method=='HEAD':raise urllib.error.HTTPError(request.full_url,404,'missing',{},None)
                if request.method=='POST':return Response(headers={'Location':location})
                if request.method=='PUT':
                    self.assertTrue(request.full_url.startswith('https://ghcr.io'+location+'&digest='),request.full_url)
                    uploaded.append(request.data.read())
                    return Response(headers={'Docker-Content-Digest':expected})
                raise AssertionError(request.method)
            with patch.object(store.opener,'open',side_effect=open_request):self.assertEqual(store.put_blob(path),expected)
            self.assertEqual(uploaded,[b'exact image'])

    def test_redirect_strips_authorization_on_blob_download(self):
        import urllib.request
        redirect=ghcr.CredentialSafeRedirect()
        request=urllib.request.Request('https://ghcr.io/blob',headers={'Authorization':'Bearer secret'})
        redirected=redirect.redirect_request(request,None,307,'redirect',{},'https://storage.example/blob')
        self.assertIsNone(redirected.get_header('Authorization'))
        with self.assertRaises(ValueError):redirect.redirect_request(request,None,307,'redirect',{},'http://storage.example/blob')

class ExistingDownloadTests(unittest.TestCase):
    def test_failed_download_never_removes_an_existing_file(self):
        self.assertIsNotNone(ghcr)
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'retained';path.write_bytes(b'retained')
            store=ghcr.GhcrStore('ghcr.io/rogelioromo/ratefreak-review');store.token='anonymous-token'
            with patch.object(store.opener,'open',return_value=Response(b'other')):
                with self.assertRaises(FileExistsError):store.blob({'digest':'sha256:'+'a'*64,'size':5},path)
            self.assertEqual(path.read_bytes(),b'retained')
