"""Read-only, expiring capabilities for owner-reviewed private draft assets.

The owner CLI obtains these file-specific links. They are supplied through an
Actions secret, never through public dispatch inputs or a reusable owner token.
"""
import json
from pathlib import Path
import re
import time
import sys
import urllib.error
import urllib.parse
import urllib.request
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'self-host'))
from release_metadata import unique_object

HOSTS = {'release-assets.githubusercontent.com', 'objects.githubusercontent.com'}


def checked_url(value):
    if not isinstance(value, str) or len(value) > 8192 or any(ord(c) < 33 for c in value):
        raise ValueError('Invalid approved source download URL.')
    parsed = urllib.parse.urlsplit(value)
    if (parsed.scheme != 'https' or parsed.hostname not in HOSTS or parsed.username
            or parsed.password or parsed.port not in (None,443) or parsed.fragment):
        raise ValueError('Unapproved source download endpoint.')
    return value


class ReleaseRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        checked_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class SourceDownloads:
    def __init__(self, raw, version, owner):
        if not isinstance(raw, str) or len(raw.encode()) > 32768: raise ValueError('Oversized source download capability input.')
        data = json.loads(raw, object_pairs_hook=unique_object)
        if (not isinstance(data,dict) or set(data) != {'format','repository','version','expires_at','release','assets'}
                or type(data.get('format')) is not int or data['format'] != 1
                or data.get('repository') != 'RogelioRomo/ratefreak' or data.get('version') != version
                or type(data.get('expires_at')) is not int or not time.time() < data['expires_at'] <= time.time()+7200
                or not isinstance(data.get('release'),dict) or data['release'].get('draft') is not True
                or data['release'].get('tag_name') != 'v'+version
                or data['release'].get('author',{}).get('id') != owner.get('id')
                or not isinstance(data.get('assets'),list) or not 1 <= len(data['assets']) <= 32):
            raise ValueError('Invalid or expired owner source download capabilities.')
        self.assets={};self.release=data['release'];self.version=version
        for row in data['assets']:
            if (not isinstance(row,dict) or type(row.get('id')) is not int or row['id'] <= 0
                    or row.get('state') != 'uploaded' or row.get('uploader',{}).get('id') != owner.get('id')
                    or type(row.get('size')) is not int or not 0 < row['size'] < 1_900_000_000
                    or not isinstance(row.get('name'),str) or row['id'] in self.assets):
                raise ValueError('Invalid approved source download asset metadata.')
            checked_url(row.get('url'));self.assets[row['id']]=row
        self.opener=urllib.request.build_opener(ReleaseRedirect())

    def get(self,path):
        match=re.fullmatch('/repos/RogelioRomo/ratefreak/releases/assets/([1-9][0-9]*)',path)
        if match is None or int(match[1]) not in self.assets: raise ValueError('Unapproved source asset request.')
        return {k:v for k,v in self.assets[int(match[1])].items() if k!='url'}

    def draft_release(self,version):
        if version != self.version: raise ValueError('Source download version mismatch.')
        return {**self.release,'assets':[self.get('/repos/RogelioRomo/ratefreak/releases/assets/'+str(key)) for key in self.assets]}

    def download(self,asset,path,maximum):
        row=self.assets.get(asset.get('id'))
        if row is None or asset != self.get('/repos/RogelioRomo/ratefreak/releases/assets/'+str(row['id'])) or row['size'] > maximum:
            raise ValueError('Unapproved or oversized source download.')
        path=Path(path)
        # Exclusive creation before any network request preserves prior inputs.
        with path.open('xb') as output:
            try:
                request=urllib.request.Request(checked_url(row['url']),headers={'User-Agent':'RateFreak-reviewed-source-download'})
                with self.opener.open(request,timeout=120) as response:
                    length=getattr(response,'headers',{}).get('Content-Length')
                    if length is not None and int(length) != row['size']:raise ValueError('Approved source length mismatch.')
                    count=0
                    while chunk:=response.read(min(1024*1024,row['size']-count+1)):
                        count+=len(chunk)
                        if count>row['size']:raise ValueError('Approved source download exceeded size.')
                        output.write(chunk)
                if count != row['size']:raise ValueError('Incomplete approved source download.')
            except BaseException:
                path.unlink(missing_ok=True)
                raise
