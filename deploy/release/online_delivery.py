"""Small online publication bound to a separately completed source operation."""
from pathlib import Path
import shutil
from online import file_entry, write_json
from release_metadata import checksums, validate_provenance
import re
from online import archive_name, validate_online, validate_online_archive
from release_metadata import read_manifest
DIGEST=re.compile(r'sha256:[a-f0-9]{64}')
from source_delivery import validate_source_receipt

SOURCE_METADATA = {'source-reference.json','sources-manifest.json','delivery-tools.json',
                   'source-delivery-receipt.json','DEPENDENCY-SOURCES.md'}
BASE = SOURCE_METADATA | {'registry-receipt.json','packaging-qualification.json','SHA256SUMS'}


def _proof(value, kind, document):
    if (not isinstance(value,dict) or set(value)!={'format','digest','provenance'}
            or type(value.get('format')) is not int or value['format']!=1
            or not isinstance(value.get('digest'),str) or not DIGEST.fullmatch(value['digest'])):
        raise ValueError('Invalid immutable '+kind+' proof.')
    provenance=validate_provenance(value['provenance'])
    if provenance['kind']!=kind or any(provenance[k]!=document[k] for k in ('version','revision')):
        raise ValueError('Publication '+kind+' proof belongs to another release.')
    return value


def packaging_receipt(document, online, sources, qualification, source_proof):
    # New native releases retain their authenticated build proof. App acceptance
    # follows against the final installer; never relabel a candidate as qualified.
    build_kind='candidate' if (isinstance(qualification,dict)
        and isinstance(qualification.get('provenance'),dict)
        and qualification['provenance'].get('kind')=='candidate') else 'qualified'
    _proof(qualification,build_kind,document); _proof(source_proof,'sources',document)
    if read_manifest(online/'delivery-tools.json')['maintainer_revision']!=source_proof['provenance']['workflow_revision']:
        raise ValueError('Source producer operator commit differs from the exported tooling.')
    return {'format':1,'kind':'online-packaging-qualification',
        'version':document['version'],'revision':document['revision'],'platform':document['platform'],
        'online_release_sha256':file_entry(online/'online-release.json')['sha256'],
        'operator_sha256':document['operator']['sha256'],
        'source_reference_sha256':document['sources']['sha256'],
        'dependency_index_sha256':file_entry(online/'sources-manifest.json')['sha256'],
        'source_receipt_sha256':file_entry(sources/'source-delivery-receipt.json')['sha256'],
        **{g:document[g] for g in ('images','reference_images')},
        'original_qualification':qualification,'source_proof':source_proof,
        'verified_scope':'online metadata, exact tooling and completed source receipt',
        'hosted_acceptance':'pending separate exact-installer qualification'}


def prepare(online, archive, output, *, qualification, sources, source_proof,
            approved_source_sha256, mappings):
    online=Path(online);sources=Path(sources);output=Path(output)
    document=validate_online(online);validate_online_archive(online,archive)
    validate_source_receipt(sources,online)
    if file_entry(sources/'source-delivery-receipt.json')['sha256']!=approved_source_sha256:
        raise ValueError('Source receipt differs from owner approval.')
    receipt=packaging_receipt(document,online,sources,qualification,source_proof)
    if any(mappings.get(group)!=document[group] for group in ('images','reference_images')):
        raise ValueError('Runtime receipt differs from prepared online images.')
    output.mkdir(parents=True,exist_ok=False)
    shutil.copytree(online,output/'online');shutil.copyfile(archive,output/archive_name(document))
    for name in SOURCE_METADATA:shutil.copyfile(sources/name,output/name)
    write_json(output/'packaging-qualification.json',receipt)
    write_json(output/'registry-receipt.json',{'format':2,'complete':True,
        'version':document['version'],'revision':document['revision'],
        **{g:mappings[g] for g in ('images','reference_images')}})
    public={name:file_entry(output/name) for name in [archive_name(document),*sorted(SOURCE_METADATA), 'packaging-qualification.json']}
    (output/'SHA256SUMS').write_text(checksums(public))
    files={p.relative_to(output).as_posix():file_entry(p) for p in sorted(output.rglob('*')) if p.is_file()}
    write_json(output/'online-publication.json',{'format':2,'files':files})
    validate(output)
    return {'bytes':sum(r['bytes'] for r in files.values()),'installer':public[archive_name(document)],
        'source_payloads_processed':False,'hosted_acceptance':'pending'}


def validate(root):
    root=Path(root)
    if root.is_symlink():raise ValueError('Linked online publication.')
    document=validate_online(root/'online');name=archive_name(document)
    online_files=read_manifest(root/'online/online-files.json')
    expected=BASE|{name}|{'online/'+n for n in online_files['files']}|{'online/online-files.json'}
    index=read_manifest(root/'online-publication.json')
    if (set(index)!={'format','files'} or type(index['format']) is not int or index['format']!=2
            or not isinstance(index['files'],dict) or set(index['files'])!=expected):
        raise ValueError('Incomplete online publication inventory.')
    directories={str(parent) for leaf in expected for parent in Path(leaf).parents if str(parent)!='.'}
    actual=set()
    for path in root.rglob('*'):
        if path.is_symlink() or not(path.is_file() or path.is_dir() and path.relative_to(root).as_posix() in directories):
            raise ValueError('Linked, special or unexpected online publication member.')
        if path.is_file():actual.add(path.relative_to(root).as_posix())
    if actual!=expected|{'online-publication.json'}:raise ValueError('Unexpected online publication member.')
    for leaf,row in index['files'].items():
        if file_entry(root/leaf)!=row:raise ValueError('Online publication checksum mismatch.')
    validate_source_receipt(root,root/'online')
    receipt=read_manifest(root/'packaging-qualification.json')
    if receipt!=packaging_receipt(document,root/'online',root,
            receipt.get('original_qualification'),receipt.get('source_proof')):
        raise ValueError('Packaging qualification does not bind current operator/source bytes.')
    runtime=read_manifest(root/'registry-receipt.json')
    if (runtime!={'format':2,'complete':True,'version':document['version'],'revision':document['revision'],
                  **{g:document[g] for g in ('images','reference_images')}}
            or type(runtime.get('format')) is not int or runtime.get('complete') is not True):
        raise ValueError('Invalid online runtime receipt.')
    public={n:file_entry(root/n) for n in [name,*sorted(SOURCE_METADATA),'packaging-qualification.json']}
    if (root/'SHA256SUMS').read_text()!=checksums(public):raise ValueError('Online public checksums differ.')
    validate_online_archive(root/'online',root/name)
    return document


if __name__=='__main__':
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('directory',type=Path);args=parser.parse_args()
    try:print(json.dumps(validate(args.directory),sort_keys=True,indent=2))
    except (ValueError,OSError) as error:parser.exit(1,str(error)+'\n')
