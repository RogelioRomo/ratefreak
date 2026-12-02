"""Small online release closure with separately retained source/offline downloads."""
from pathlib import Path
import shutil
from distribution import file_entry,write_json,checksums
from online import archive_name,validate_online,validate_online_archive
from release_metadata import read_manifest
from staging import DIGEST,validate_provenance

REPOSITORY='ghcr.io/rogelioromo/ratefreak-review'
BASE={'registry-receipt.json','source-downloads.json','offline-publication-files.json','SHA256SUMS'}


def prepare(online,archive,output,*,qualification,offline_inventory,approved,mappings):
    document=validate_online(online);validate_online_archive(online,archive)
    proof=validate_provenance(qualification['provenance'])
    if (qualification.get('format')!=1 or not DIGEST.fullmatch(qualification.get('digest','')) or proof.get('kind')!='qualified'
            or any(proof.get(k)!=document[k] for k in ('version','revision'))):raise ValueError('Online release requires matching qualified provenance.')
    if file_entry(offline_inventory)['sha256']!=approved:raise ValueError('Changed approved offline inventory.')
    offline=read_manifest(offline_inventory)
    if offline.get('format')!=1 or offline.get('files',{}).get('sources-manifest.json')!=file_entry(online/'sources-manifest.json'):
        raise ValueError('Separate source inventory differs from qualified online metadata.')
    if any(mappings.get(group)!=document[group] for group in ('images','reference_images')):raise ValueError('Runtime receipt differs from online images.')
    output.mkdir(parents=True,exist_ok=False)
    shutil.copytree(online,output/'online')
    shutil.copyfile(archive,output/archive_name(document))
    shutil.copyfile(offline_inventory,output/'offline-publication-files.json')
    write_json(output/'registry-receipt.json',{'format':1,'complete':True,'version':document['version'],'revision':document['revision'],
        'inventory_sha256':approved,**{g:mappings[g] for g in ('images','reference_images')}})
    write_json(output/'source-downloads.json',{'format':1,'kind':'separate-source-and-offline-downloads',
        'repository':REPOSITORY,'qualified_digest':qualification['digest'],'approved_inventory_sha256':approved,
        'version':document['version'],'revision':document['revision'],
        'inventory_path':'downloads/publication-files.json','qualification':proof})
    public={name:file_entry(output/name) for name in [archive_name(document),'source-downloads.json']}
    (output/'SHA256SUMS').write_text(checksums(public))
    files={p.relative_to(output).as_posix():file_entry(p) for p in sorted(output.rglob('*')) if p.is_file()}
    write_json(output/'online-publication.json',{'format':1,'files':files})
    validate(output)
    return {'bytes':sum(r['bytes'] for r in files.values()),'installer':public[archive_name(document)],'source_downloads':'separately retained; not restored or repackaged'}


def validate(root):
    root=Path(root)
    if root.is_symlink():raise ValueError('Linked online publication.')
    document=validate_online(root/'online');name=archive_name(document)
    online_files=read_manifest(root/'online/online-files.json')
    expected=BASE|{name}
    expected|={'online/'+n for n in online_files['files']}|{'online/online-files.json'}
    index=read_manifest(root/'online-publication.json')
    if set(index)!={'format','files'} or type(index['format']) is not int or index['format']!=1 or set(index['files'])!=expected:
        raise ValueError('Incomplete online publication inventory.')
    directories={str(parent) for leaf in expected for parent in Path(leaf).parents if str(parent)!='.'}
    actual=set()
    for path in root.rglob('*'):
        if path.is_symlink() or not(path.is_file() or path.is_dir() and path.relative_to(root).as_posix() in directories):raise ValueError('Linked or special online publication member.')
        if path.is_file():actual.add(path.relative_to(root).as_posix())
    if actual!=expected|{'online-publication.json'}:raise ValueError('Unexpected online publication member.')
    for leaf,row in index['files'].items():
        if file_entry(root/leaf)!=row:raise ValueError('Online publication checksum mismatch.')
    reference=read_manifest(root/'source-downloads.json');receipt=read_manifest(root/'registry-receipt.json')
    keys={'format','kind','repository','qualified_digest','approved_inventory_sha256','version','revision','inventory_path','qualification'}
    if (set(reference)!=keys or type(reference['format']) is not int or reference['format']!=1
            or reference['kind']!='separate-source-and-offline-downloads' or reference['repository']!=REPOSITORY
            or not DIGEST.fullmatch(reference['qualified_digest']) or reference['inventory_path']!='downloads/publication-files.json'
            or reference['approved_inventory_sha256']!=file_entry(root/'offline-publication-files.json')['sha256']
            or any(reference[k]!=document[k] for k in ('version','revision'))
            or reference['qualification'].get('kind')!='qualified'
            or any(reference['qualification'].get(k)!=document[k] for k in ('version','revision'))):raise ValueError('Unbound separate source/offline distribution.')
    validate_provenance(reference['qualification'])
    offline=read_manifest(root/'offline-publication-files.json')
    if offline.get('format')!=1 or offline.get('files',{}).get('sources-manifest.json')!=file_entry(root/'online/sources-manifest.json'):
        raise ValueError('Source download index differs from online release.')
    if (set(receipt)!={'format','complete','version','revision','inventory_sha256','images','reference_images'} or type(receipt.get('format')) is not int or receipt.get('format')!=1 or receipt.get('complete') is not True
            or receipt.get('inventory_sha256')!=reference['approved_inventory_sha256']
            or any(receipt.get(k)!=document[k] for k in ('version','revision','images','reference_images'))):raise ValueError('Invalid online runtime receipt.')
    public={n:file_entry(root/n) for n in [name,'source-downloads.json']}
    if (root/'SHA256SUMS').read_text()!=checksums(public):raise ValueError('Online public checksums differ.')
    validate_online_archive(root/'online',root/name)
    return document


def qualified_inputs(directory):
    """Recheck selected qualification bytes and their five archived identities."""
    from online import _metadata_files,_path
    from release_manifest import validate_online_evidence
    from image_identity import verify_execution_record,validate_proof
    manifest=read_manifest(directory/'release-manifest.json')
    for name in _metadata_files(manifest):
        if file_entry(_path(directory,name))!=manifest['files'][name]:raise ValueError('Qualified metadata changed: '+name)
    validate_online_evidence(manifest,directory,read_manifest)
    record=verify_execution_record(read_manifest(directory/'execution-identities.json')['candidate'],manifest)
    proofs={role:binding['archive'] for role,binding in record['identity_bindings'].items()}
    for group in ('images','reference_images'):
        for role,image in manifest[group].items():validate_proof(proofs[role],manifest,image['id'])
    return manifest,proofs


def publish_images(manifest,proofs,inspect,push):
    """Check all remote roles before fetching/writing only absent image archives."""
    from image_identity import validate_proof
    from registry import validate_registry_metadata
    expected={};existing={};roles=('api','web','tools','postgres','caddy')
    images=manifest['images']|manifest['reference_images']
    if set(proofs)!=set(roles) or set(images)!=set(roles):raise ValueError('Incomplete qualified image role map.')
    for role in roles:
        image=images[role]
        expected[role]={**validate_proof(proofs[role],manifest,image['id']),
            'tag':image['tag'],'repository':'ghcr.io/rogelioromo/ratefreak-'+role}
        remote=inspect(role)
        existing[role]=validate_registry_metadata(expected[role],remote) if remote is not None else None
    mappings={'images':{},'reference_images':{}}
    for role in roles:
        mapping=existing[role]
        if mapping is None:
            remote=inspect(role)
            if remote is None:
                push(role,images[role]);remote=inspect(role)
            if remote is None:raise ValueError('Published runtime manifest is absent: '+role)
            mapping=validate_registry_metadata(expected[role],remote)
        mappings['images' if role in manifest['images'] else 'reference_images'][role]=mapping
    return mappings


if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('directory',type=Path);args=parser.parse_args()
    try:print(json.dumps(validate(args.directory),sort_keys=True,indent=2))
    except (ValueError,OSError) as error:parser.exit(1,str(error)+'\n')
