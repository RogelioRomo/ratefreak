#!/usr/bin/env python3
"""Stream/hash final release URLs without account credentials or a payload cache."""
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime,timezone
from versioning import validate_version

class PublicRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        if urllib.parse.urlsplit(newurl).scheme!='https':raise ValueError('Non-HTTPS public redirect.')
        if req.has_header('Authorization') or req.has_header('Cookie'):raise ValueError('Credentials in public request.')
        return super().redirect_request(req,fp,code,msg,headers,newurl)


def verify(inventory,*,opener=None):
    version=validate_version(inventory.get('version'))
    names=inventory.get('contract_assets');assets=inventory.get('assets')
    if (type(inventory.get('format')) is not int or inventory['format']!=1
            or not isinstance(names,list) or not names or any(not isinstance(n,str) for n in names)
            or names!=sorted(set(names)) or not isinstance(assets,dict)):
        raise ValueError('Invalid public asset inventory.')
    for name in names:
        row=assets.get(name)
        if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,180}',name)
                or not isinstance(row,dict) or type(row.get('bytes')) is not int or row['bytes']<=0
                or not isinstance(row.get('sha256'),str) or not re.fullmatch('[a-f0-9]{64}',row['sha256'])):
            raise ValueError('Invalid public asset identity.')
    opener=opener or urllib.request.build_opener(PublicRedirect())
    verified={};started=time.monotonic()
    for name in names:
        row=assets[name];url='https://github.com/RogelioRomo/ratefreak/releases/download/v'+version+'/'+name
        request=urllib.request.Request(url,headers={'User-Agent':'RateFreak-anonymous-release-verification'})
        digest=hashlib.sha256();count=0;t0=time.monotonic()
        with opener.open(request,timeout=120) as response:
            while True:
                raw=response.read(min(1024*1024,row['bytes']-count+1))
                if not raw:break
                count+=len(raw)
                if count>row['bytes']:raise ValueError('Public asset exceeds qualified size: '+name)
                digest.update(raw)
        if count!=row['bytes'] or digest.hexdigest()!=row['sha256']:
            raise ValueError('Public asset hash/size differs: '+name)
        verified[name]={'bytes':count,'sha256':digest.hexdigest(),'url':url,'seconds':round(time.monotonic()-t0,3)}
        print(json.dumps({'verified':name,'bytes':count}),flush=True)
    return {'format':1,'kind':'anonymous-public-release-verification','version':version,'complete':True,
            'account_credentials_used':False,'verified_at_utc':datetime.now(timezone.utc).isoformat(),
            'assets':verified,'total_bytes':sum(r['bytes'] for r in verified.values()),
            'elapsed_seconds':round(time.monotonic()-started,3)}


def main():
    import argparse,os
    from registry_workflow import GitHub,context,summary
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',required=True,type=Path);args=parser.parse_args()
    github=GitHub(os.environ['GITHUB_TOKEN'])
    context(github,workflow_path='.github/workflows/release-public-downloads.yml')
    root=Path(__file__).resolve().parents[2]
    inventory=json.loads((root/'docs/release-evidence/2026-12-02-online-only-packaging/final-draft-assets.json').read_text())
    release=github.get('/repos/RogelioRomo/ratefreak/releases/tags/v'+inventory['version'])
    if release.get('draft') is not False or release.get('id')!=inventory['release_id']:
        raise ValueError('Expected the published qualified release.')
    result=verify(inventory)
    args.output.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')
    summary(result)

if __name__=='__main__':main()
