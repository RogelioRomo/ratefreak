"""Bounded GHCR metadata and streaming blobs using ephemeral job credentials."""
import base64
import hashlib
import http.client
import json
from pathlib import Path
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from registry import DIGEST, INDEX_TYPES, MANIFEST_TYPES, MAX_DEPTH, MAX_DESCRIPTOR, MAX_METADATA, _object

REPOSITORIES={'ghcr.io/rogelioromo/ratefreak-'+role for role in ('review','api','web','tools','postgres','caddy')}


def open_request(opener,request,*,timeout):
    """Retry response-opening disconnects only for idempotent reads.

    Never replay writes or an interrupted response body. Omit query strings and
    credentials from diagnostics because registry upload URLs can contain secrets.
    """
    method=request.get_method()
    attempts=3 if method in {'GET','HEAD'} else 1
    for attempt in range(1,attempts+1):
        try:return opener.open(request,timeout=timeout)
        except http.client.RemoteDisconnected as error:
            if attempt==attempts:
                target=urllib.parse.urlparse(request.full_url)
                raise OSError(f'{method} {target.hostname}{target.path} failed after {attempts} attempts: remote closed connection before response.') from error
            time.sleep(attempt)


class CredentialSafeRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        target=urllib.parse.urlparse(newurl)
        if target.scheme!='https' or target.username or target.password:raise ValueError('Unsafe registry redirect.')
        if req.get_method() not in {'GET','HEAD'}:raise ValueError('Registry writes must not redirect.')
        result=super().redirect_request(req,fp,code,msg,headers,newurl)
        if result is not None and target.netloc!=urllib.parse.urlparse(req.full_url).netloc:result.remove_header('Authorization')
        return result


class GhcrStore:
    def __init__(self,repository,*,username=None,password=None):
        if repository not in REPOSITORIES:raise ValueError('Only fixed project GHCR repositories are supported.')
        if bool(username)!=bool(password):raise ValueError('Incomplete registry credentials.')
        self.repository=repository;self.path=repository.removeprefix('ghcr.io/')
        self.username=username;self.password=password;self.token=None
        self.opener=urllib.request.build_opener(CredentialSafeRedirect())

    def _token(self):
        if self.token is None:
            query=urllib.parse.urlencode({'service':'ghcr.io','scope':'repository:'+self.path+(':pull,push' if self.password else ':pull')})
            headers={'User-Agent':'RateFreak-release-delivery'}
            if self.password:headers['Authorization']='Basic '+base64.b64encode((self.username+':'+self.password).encode()).decode()
            request=urllib.request.Request('https://ghcr.io/token?'+query,headers=headers)
            with open_request(self.opener,request,timeout=60) as response:raw=response.read(MAX_DESCRIPTOR+1)
            if len(raw)>MAX_DESCRIPTOR:raise ValueError('Oversized GHCR authentication response.')
            node=_object(raw);self.token=node.get('token') or node.get('access_token')
            if not isinstance(self.token,str) or not self.token or len(self.token)>16384:raise ValueError('Missing GHCR bearer token.')
        return self.token

    def _request(self,path,*,method='GET',data=None,headers=None):
        url=urllib.parse.urljoin('https://ghcr.io/v2/'+self.path+'/',path)
        parsed=urllib.parse.urlparse(url)
        if parsed.scheme!='https' or parsed.netloc!='ghcr.io' or not parsed.path.startswith('/v2/'+self.path+'/') or parsed.fragment:raise ValueError('Unsafe registry upload location.')
        request=urllib.request.Request(url,method=method,data=data,headers={'Authorization':'Bearer '+self._token(),'User-Agent':'RateFreak-release-delivery',**(headers or {})})
        return open_request(self.opener,request,timeout=120)

    def manifest(self,reference):
        if not isinstance(reference,str) or not (DIGEST.fullmatch(reference) or re.fullmatch('[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}',reference)):raise ValueError('Invalid registry reference.')
        try:
            with self._request('manifests/'+reference,headers={'Accept':', '.join(sorted(INDEX_TYPES|MANIFEST_TYPES))}) as response:
                raw=response.read(MAX_METADATA+1);claimed=response.headers.get('Docker-Content-Digest')
        except urllib.error.HTTPError as error:
            if error.code==404:return None
            raise
        actual='sha256:'+hashlib.sha256(raw).hexdigest()
        if len(raw)>MAX_METADATA or DIGEST.fullmatch(reference) and reference!=actual or claimed is not None and claimed!=actual:raise ValueError('Registry manifest checksum/size mismatch.')
        return raw

    def blob(self,descriptor,target):
        if target.exists() or target.is_symlink():raise FileExistsError('Never replace a retained registry download.')
        identity=descriptor.get('digest');size=descriptor.get('size')
        if not isinstance(identity,str) or not DIGEST.fullmatch(identity) or type(size) is not int or size<0:raise ValueError('Invalid blob descriptor.')
        digest=hashlib.sha256();count=0
        try:
            with self._request('blobs/'+identity) as response,target.open('xb') as output:
                length=response.headers.get('Content-Length')
                if length is not None and int(length)!=size:raise ValueError('Unexpected registry blob length.')
                while True:
                    data=response.read(min(1024*1024,size-count+1))
                    if not data:break
                    count+=len(data)
                    if count>size:raise ValueError('Oversized registry blob.')
                    digest.update(data);output.write(data)
            if count!=size or 'sha256:'+digest.hexdigest()!=identity:raise ValueError('Registry blob checksum/size mismatch.')
        except BaseException:
            target.unlink(missing_ok=True)
            raise

    def put_blob(self,path):
        if not self.password:raise ValueError('Registry writes require an authorized job token.')
        with path.open('rb') as stream:identity='sha256:'+hashlib.file_digest(stream,'sha256').hexdigest()
        try:
            with self._request('blobs/'+identity,method='HEAD'):return identity
        except urllib.error.HTTPError as error:
            if error.code!=404:raise
        with self._request('blobs/uploads/',method='POST',data=b'') as response:location=response.headers.get('Location')
        if not isinstance(location,str) or not location:raise ValueError('Missing registry upload location.')
        # Validate before opening the file or sending authenticated bytes.
        target=urllib.parse.urljoin('https://ghcr.io/',location);parsed=urllib.parse.urlparse(target)
        if parsed.scheme!='https' or parsed.netloc!='ghcr.io' or not parsed.path.startswith('/v2/'+self.path+'/') or parsed.fragment:raise ValueError('Unsafe registry upload location.')
        query=urllib.parse.parse_qsl(parsed.query,keep_blank_values=True)
        if any(key=='digest' for key,value in query):raise ValueError('Unexpected completed upload URL.')
        target=urllib.parse.urlunparse(parsed._replace(query=parsed.query+('&' if parsed.query else '')+urllib.parse.urlencode({'digest':identity})))
        with path.open('rb') as stream,self._request(target,method='PUT',data=stream,headers={'Content-Type':'application/octet-stream','Content-Length':str(path.stat().st_size)}) as response:
            claimed=response.headers.get('Docker-Content-Digest')
            if claimed is not None and claimed!=identity:raise ValueError('Uploaded blob digest mismatch.')
        return identity

    def put_manifest(self,reference,raw):
        if not self.password or not re.fullmatch('[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}',reference):raise ValueError('Invalid authorized manifest write.')
        if not isinstance(raw,bytes) or len(raw)>MAX_METADATA:raise ValueError('Invalid manifest size.')
        identity='sha256:'+hashlib.sha256(raw).hexdigest()
        with self._request('manifests/'+reference,method='PUT',data=raw,headers={'Content-Type':'application/vnd.oci.image.manifest.v1+json'}) as response:
            claimed=response.headers.get('Docker-Content-Digest')
            if claimed is not None and claimed!=identity:raise ValueError('Uploaded manifest digest mismatch.')
        return identity


def remote_image(store,reference,inspect):
    """Fetch bounded metadata; an optional inspector performs a complete digest pull."""
    import tempfile
    raw=store.manifest(reference)
    if raw is None:return None
    node=_object(raw);identity='sha256:'+hashlib.sha256(raw).hexdigest()
    descriptor={'digest':identity,'size':len(raw),'mediaType':node.get('mediaType')}
    blobs={identity:raw}
    from registry import _resolve,_descriptor_bytes
    with tempfile.TemporaryDirectory(prefix='ratefreak-registry-metadata-') as temporary:
        def read(digest,maximum):
            if digest not in blobs:
                data=store.manifest(digest)
                if data is None:raise ValueError('Missing registry child manifest.')
                blobs[digest]=data
            if len(blobs[digest])>maximum:raise ValueError('Oversized registry child manifest.')
            return blobs[digest]
        selected,manifest=_resolve(descriptor,read)
        config=manifest['config']
        if type(config.get('size')) is not int or config['size']>MAX_METADATA:raise ValueError('Oversized registry config.')
        path=Path(temporary)/'config';store.blob(config,path);blobs[config['digest']]=path.read_bytes()
        _descriptor_bytes(config,lambda d,m:blobs[d],MAX_METADATA)
    inspection=inspect(store.repository+'@'+selected['digest']) if inspect is not None else None
    return {'repository':store.repository,'descriptor':descriptor,'blobs':blobs,'inspection':inspection}
