"""Bounded JSON, version and safe artifact readers shared by release tools.

This module has no dependency on image archives, Docker or installation modes.
"""
import json
from pathlib import Path
import re

VERSION=re.compile(r'(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?')

def unique_object(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate manifest property.')
        result[key]=value
    return result

def read_manifest(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>1024*1024:raise ValueError('Missing or oversized release manifest.')
    value=json.loads(path.read_text(),object_pairs_hook=unique_object)
    if not isinstance(value,dict):raise ValueError('Expected a manifest object.')
    return value

def regular_file(root,name):
    if not isinstance(name,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,180}',name):raise ValueError('Unsafe artifact filename.')
    file=root/name
    if file.is_symlink() or not file.is_file():raise ValueError('Missing or linked artifact.')
    return file



def checksums(files):
    return ''.join(row['sha256']+'  '+name+'\n' for name,row in sorted(files.items()) if name!='SHA256SUMS')


def validate_provenance(value):
    """Check the bounded owner-run identity shared by delivery receipts/envelopes."""
    fields={'repository','repository_id','run_id','run_attempt','actor_id','workflow_revision','revision','version','kind'}
    if not isinstance(value,dict) or set(value)!=fields or value['repository']!='RogelioRomo/ratefreak' or value['kind'] not in {'candidate','sources','qualified','publication'}:
        raise ValueError('Invalid staging provenance.')
    for key in ('repository_id','run_id','run_attempt','actor_id'):
        if not isinstance(value[key],str) or not re.fullmatch('[1-9][0-9]*',value[key]):raise ValueError('Invalid staging run identity.')
    for key in ('workflow_revision','revision'):
        if not isinstance(value[key],str) or not re.fullmatch('[a-f0-9]{40}',value[key]):raise ValueError('Invalid staging source identity.')
    version=value['version']
    if (not isinstance(version,str) or len(version)>128 or not VERSION.fullmatch(version)
            or any(p.isdigit() and len(p)>1 and p[0]=='0' for p in version.split('+',1)[0].partition('-')[2].split('.'))):
        raise ValueError('Expected canonical SemVer (at most 128 characters).')
    return value
