#!/usr/bin/env python3
"""Prepare file-only draft download capabilities with the owner's GitHub CLI."""
import argparse
import base64
import datetime
import json
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from source_downloads import SourceDownloads, checked_url
from versioning import validate_version

REPO='RogelioRomo/ratefreak'
SECRET='RATEFREAK_REVIEWED_SOURCE_DOWNLOADS'


def gh_json(path):
    return json.loads(subprocess.check_output(['gh','api',path],text=True))


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl): return None


def capability_url(asset_id,token):
    request=urllib.request.Request('https://api.github.com/repos/'+REPO+'/releases/assets/'+str(asset_id),
        headers={'Authorization':'Bearer '+token,'Accept':'application/octet-stream','User-Agent':'RateFreak-source-intake'})
    try:
        with urllib.request.build_opener(NoRedirect()).open(request,timeout=60):
            raise ValueError('GitHub did not issue a file-specific source redirect.')
    except urllib.error.HTTPError as error:
        if error.code!=302:raise ValueError('GitHub source-link request failed (HTTP '+str(error.code)+').') from None
        return checked_url(error.headers.get('Location'))
    except urllib.error.URLError:
        raise ValueError('GitHub source-link request failed.') from None


def link_expiry(url):
    query=urllib.parse.parse_qs(urllib.parse.urlsplit(url).query);values=[]
    if 'se' in query:
        values.append(int(datetime.datetime.fromisoformat(query['se'][0].replace('Z','+00:00')).timestamp()))
    if 'jwt' in query:
        pieces=query['jwt'][0].split('.')
        if len(pieces)!=3:raise ValueError('Invalid source-link expiry metadata.')
        raw=base64.urlsafe_b64decode(pieces[1]+'='*((-len(pieces[1]))%4));value=json.loads(raw).get('exp')
        if type(value) is not int:raise ValueError('Missing source-link expiry.')
        values.append(value)
    if not values:raise ValueError('Source link has no bounded expiry.')
    expiry=min(values)
    if not time.time()+60 < expiry <= time.time()+7200:raise ValueError('Source link expiry is outside the allowed window.')
    return expiry


def prepare(manifest,*,set_secret=False):
    version=validate_version(manifest.get('version'))
    account=gh_json('user');repo=gh_json('repos/'+REPO);owner=repo['owner']
    if account.get('id')!=owner.get('id') or account.get('login')!='RogelioRomo':
        raise ValueError('Source links require the authenticated repository owner.')
    releases=gh_json('repos/'+REPO+'/releases?per_page=100')
    matches=[r for r in releases if r.get('tag_name')=='v'+version and r.get('draft') is True]
    if len(matches)!=1 or matches[0].get('author',{}).get('id')!=owner['id']:
        raise ValueError('A unique owner-created unpublished version draft is required.')
    release=matches[0];parts=manifest.get('parts')
    if not isinstance(parts,list) or not 1<=len(parts)<=32:raise ValueError('Invalid approved upload part list.')
    # Kept in process memory, used only for GitHub API redirect requests. Never
    # printed, written to the capability manifest, or passed to the workflow.
    token=subprocess.check_output(['gh','auth','token','--hostname','github.com'],text=True).strip()
    assets=[];expiries=[]
    for number,part in enumerate(parts,1):
        name='reviewed-source-materials-'+version+'.tar.gz'+('' if len(parts)==1 else f'.part{number:03d}')
        matches=[a for a in release['assets'] if a.get('name')==name]
        if len(matches)!=1 or part.get('name')!=name:raise ValueError('A unique exact reviewed source part is required.')
        asset=matches[0]
        if (asset.get('state')!='uploaded' or asset.get('uploader',{}).get('id')!=owner['id']
                or asset.get('size')!=part.get('bytes') or asset.get('digest')!='sha256:'+part.get('sha256','')):
            raise ValueError('Uploaded source metadata differs from approved input.')
        url=capability_url(asset['id'],token);expiries.append(link_expiry(url))
        assets.append({**{k:asset[k] for k in ('id','name','size','state','uploader')},'url':url})
    data={'format':1,'repository':REPO,'version':version,'expires_at':min(expiries),
          'release':{k:release[k] for k in ('id','tag_name','draft','author')},'assets':assets}
    raw=json.dumps(data,separators=(',',':'));SourceDownloads(raw,version,owner)
    if set_secret:
        subprocess.run(['gh','secret','set',SECRET,'--repo',REPO],input=raw,text=True,check=True)
    return {'repository':REPO,'version':version,'secret':SECRET,'secret_set':set_secret,
            'asset_ids':[a['id'] for a in assets],'expires_at':data['expires_at']}


if __name__=='__main__':
    from pathlib import Path
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--upload-manifest',type=Path,required=True)
    parser.add_argument('--set-secret',action='store_true',help='Store only the expiring file capabilities as an Actions secret.')
    args=parser.parse_args()
    try:print(json.dumps(prepare(json.loads(args.upload_manifest.read_text()),set_secret=args.set_secret),indent=2))
    except (ValueError,OSError,subprocess.CalledProcessError) as error:parser.exit(1,str(error)+'\n')
