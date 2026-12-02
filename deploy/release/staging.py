"""Content-addressed OCI review envelopes, without rebuilding frozen images."""
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import tempfile
from prepare import safe_source
from registry import DIGEST, _object
from runner_storage import check_capacity
from versioning import validate_version

MEDIA='application/vnd.oci.image.manifest.v1+json'
CONFIG='application/vnd.ratefreak.review.config.v1+json'
ARTIFACT='application/vnd.ratefreak.review.v1'
LAYER='application/octet-stream'
MAX_METADATA=4*1024*1024
MAX_FILES=10000


def _encoded(value):return json.dumps(value,sort_keys=True,separators=(',',':')).encode()
def _digest(raw):return 'sha256:'+hashlib.sha256(raw).hexdigest()
def _file(path):
    with path.open('rb') as stream:digest='sha256:'+hashlib.file_digest(stream,'sha256').hexdigest()
    return {'digest':digest,'size':path.stat().st_size}


def _path(name):
    if not isinstance(name,str) or not name or len(name)>512 or str(PurePosixPath(name))!=name or not safe_source(name) or any(p in {'.',''} for p in name.split('/')):
        raise ValueError('Unsafe staging file path.')
    return name


def validate_provenance(value):
    fields={'repository','repository_id','run_id','run_attempt','actor_id','workflow_revision','revision','version','kind'}
    if not isinstance(value,dict) or set(value)!=fields or value['repository']!='RogelioRomo/ratefreak' or value['kind'] not in {'candidate','sources','qualified','publication'}:
        raise ValueError('Invalid staging provenance.')
    for key in ('repository_id','run_id','run_attempt','actor_id'):
        if not isinstance(value[key],str) or not re.fullmatch('[1-9][0-9]*',value[key]):raise ValueError('Invalid staging run identity.')
    for key in ('workflow_revision','revision'):
        if not isinstance(value[key],str) or not re.fullmatch('[a-f0-9]{40}',value[key]):raise ValueError('Invalid staging source identity.')
    validate_version(value['version'])
    return value


def stage_directory(directory: Path, provenance: dict, store) -> dict:
    validate_provenance(provenance)
    if directory.is_symlink() or not directory.is_dir():raise ValueError('Invalid staging directory.')
    files={}
    for path in sorted(directory.rglob('*')):
        name=_path(path.relative_to(directory).as_posix())
        if path.is_symlink() or not(path.is_dir() or path.is_file()):raise ValueError('Staging refuses links and special files.')
        if path.is_file():files[name]=_file(path)
    if not files or len(files)>MAX_FILES:raise ValueError('Invalid staging file count.')
    raw_config=_encoded({'format':1,'provenance':provenance,'files':files})
    if len(raw_config)>MAX_METADATA:raise ValueError('Oversized staging inventory.')
    node={'schemaVersion':2,'mediaType':MEDIA,'artifactType':ARTIFACT,
          'config':{'mediaType':CONFIG,'digest':_digest(raw_config),'size':len(raw_config)},
          'layers':[{'mediaType':LAYER,**row,'annotations':{'org.opencontainers.image.title':name}} for name,row in files.items()]}
    raw=_encoded(node)
    if len(raw)>MAX_METADATA:raise ValueError('Oversized staging manifest.')
    reference=provenance['kind']+'-'+provenance['run_id']+'-'+provenance['run_attempt']
    receipt={'reference':reference,'digest':_digest(raw),'provenance':provenance,'files':files}
    existing=store.manifest(reference)
    if existing is not None:
        if existing!=raw:raise ValueError('Staging reference conflict; never replace retained bytes.')
        return receipt
    # Each existing file is its own blob; no additional multi-gigabyte wrapper tar.
    with tempfile.TemporaryDirectory(prefix='ratefreak-staging-config-') as temporary:
        config=Path(temporary)/'config.json';config.write_bytes(raw_config)
        if store.put_blob(config)!=node['config']['digest']:raise ValueError('Staging config upload changed.')
    for name,row in files.items():
        if store.put_blob(directory/name)!=row['digest']:raise ValueError('Staging file upload changed.')
    # Recheck after blob transfer; workflow-level concurrency serializes our writes.
    existing=store.manifest(reference)
    if existing is not None and existing!=raw:raise ValueError('Staging reference conflict during upload.')
    if store.put_manifest(reference,raw)!=receipt['digest']:raise ValueError('Staging manifest upload changed.')
    return receipt


def _descriptor(row,maximum=None):
    if not isinstance(row,dict) or not isinstance(row.get('digest'),str) or not DIGEST.fullmatch(row['digest']) or type(row.get('size')) is not int or row['size']<0 or maximum is not None and row['size']>maximum:
        raise ValueError('Invalid staging descriptor.')


def _verified_blob(store,row,target):
    store.blob(row,target)
    if not target.is_file() or target.is_symlink() or _file(target)!={k:row[k] for k in ('digest','size')}:
        raise ValueError('Staged blob checksum or size mismatch.')


def read_inventory(identity: str, store) -> dict:
    """Verify the complete envelope index without restoring its payloads."""
    if not isinstance(identity,str) or not DIGEST.fullmatch(identity):raise ValueError('Staging requires an immutable manifest digest.')
    raw=store.manifest(identity)
    if not isinstance(raw,bytes) or len(raw)>MAX_METADATA or _digest(raw)!=identity:raise ValueError('Staging manifest checksum mismatch.')
    node=_object(raw)
    if set(node)!={'schemaVersion','mediaType','artifactType','config','layers'} or type(node['schemaVersion']) is not int or node['schemaVersion']!=2 or node['mediaType']!=MEDIA or node['artifactType']!=ARTIFACT:
        raise ValueError('Unsupported staging manifest.')
    _descriptor(node['config'],MAX_METADATA)
    if node['config'].get('mediaType')!=CONFIG or not isinstance(node['layers'],list) or not 0<len(node['layers'])<=MAX_FILES:raise ValueError('Invalid staging closure.')
    files={}
    for layer in node['layers']:
        _descriptor(layer)
        if set(layer)!={'mediaType','digest','size','annotations'} or layer['mediaType']!=LAYER or not isinstance(layer['annotations'],dict) or set(layer['annotations'])!={'org.opencontainers.image.title'}:raise ValueError('Unsupported staging layer.')
        name=_path(layer['annotations']['org.opencontainers.image.title'])
        if name in files or any(name.startswith(old+'/') or old.startswith(name+'/') for old in files):raise ValueError('Conflicting staging paths.')
        files[name]={k:layer[k] for k in ('digest','size')}
    with tempfile.TemporaryDirectory(prefix='ratefreak-staging-read-') as temporary:
        config=Path(temporary)/'config.json';_verified_blob(store,node['config'],config);metadata=_object(config.read_bytes())
        if set(metadata)!={'format','provenance','files'} or type(metadata['format']) is not int or metadata['format']!=1 or metadata['files']!=files:raise ValueError('Staging inventory differs from manifest.')
        validate_provenance(metadata['provenance'])
    return metadata


def restore_selected(identity: str, output: Path, store, names, *, maximum=64*1024*1024) -> dict:
    """Restore an explicit bounded subset of an independently hash-bound envelope."""
    if output.exists() or output.is_symlink():raise FileExistsError('Never replace retained candidate bytes.')
    metadata=read_inventory(identity,store);files=metadata['files'];names=set(names)
    if not names or any(_path(name) not in files for name in names):raise ValueError('Unknown selected envelope file.')
    size=sum(files[name]['size'] for name in names)
    if type(maximum) is not int or maximum<1 or size>maximum:raise ValueError('Selected envelope exceeds transfer budget.')
    check_capacity(output.parent,max(1,(size*6+4)//5+MAX_METADATA))
    output.mkdir()
    try:
        for name in sorted(names):
            path=output/name;path.parent.mkdir(parents=True,exist_ok=True);_verified_blob(store,files[name],path)
    except BaseException:
        shutil.rmtree(output)
        raise
    return metadata['provenance']


def restore_directory(identity: str, output: Path, store) -> dict:
    if output.exists() or output.is_symlink():raise FileExistsError('Never replace retained candidate bytes.')
    metadata=read_inventory(identity,store)
    return restore_selected(identity,output,store,metadata['files'],maximum=max(1,sum(row['size'] for row in metadata['files'].values())))


if __name__=='__main__':
    import argparse
    from ghcr import GhcrStore
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--digest',required=True,help='Immutable sha256 review manifest digest')
    parser.add_argument('--output',required=True,type=Path)
    args=parser.parse_args()
    try:
        proof=restore_directory(args.digest,args.output,GhcrStore('ghcr.io/rogelioromo/ratefreak-review'))
        print(json.dumps({'digest':args.digest,'provenance':proof},sort_keys=True,indent=2))
    except (ValueError,OSError) as error:parser.exit(1,str(error)+'\n')
