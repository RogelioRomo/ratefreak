"""Deterministic, immutable offline release download preparation and validation."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from source_delivery import ASSET_CAP, NAME, RESERVED, validate_source_index, validate_sources, validate_release
from release_metadata import read_manifest, regular_file
from release_bundle import validate_bundle

SOURCE_TARGET = 512 * 1024 * 1024


def file_entry(path):
    with path.open('rb') as stream:
        return {'sha256':hashlib.file_digest(stream,'sha256').hexdigest(),'bytes':path.stat().st_size}


def check_asset(path):
    size = path.stat().st_size
    if size >= ASSET_CAP:raise ValueError(f'Asset exceeds download cap: {path.name} ({size} bytes)')


def group_materials(sizes):
    groups = []; current = []; total = 0
    for name in sorted(sizes):
        size = sizes[name]
        if current and total + size > SOURCE_TARGET:
            groups.append(current);current=[];total=0
        current.append(name);total+=size
        if total >= SOURCE_TARGET:
            groups.append(current);current=[];total=0
    if current:groups.append(current)
    return groups


def add_file(archive,path,name):
    member=tarfile.TarInfo(name);member.size=path.stat().st_size;member.mode=0o644
    with path.open('rb') as stream:archive.addfile(member,stream)


def write_json(path,value):
    with path.open('x') as stream:json.dump(value,stream,sort_keys=True,indent=2);stream.write('\n')


def package_sources(materials_directory: Path, output_directory: Path, identity: dict, images: dict, reference_images: dict) -> dict:
    if materials_directory.is_symlink():raise ValueError('Linked source materials directory.')
    materials={}
    for path in materials_directory.iterdir():
        if not NAME.fullmatch(path.name):raise ValueError('Unsafe source material name.')
        materials[path.name]=file_entry(regular_file(materials_directory,path.name))
    if not RESERVED <= materials.keys():raise ValueError('Missing coverage and inventory snapshots.')
    output_directory.mkdir(parents=True,exist_ok=False)
    index={'format':1,'kind':'dependency-sources',**{k:identity[k] for k in ('version','revision','platform')},
        'images':images,'reference_images':reference_images,'files':{},'materials':{},
        'coverage_file':'coverage.json','reference_coverage_file':'reference-coverage.json'}
    for number, group in enumerate(group_materials({k:v['bytes'] for k,v in materials.items()}),1):
        name=f'dependency-sources-{number:03d}.tar.gz';path=output_directory/name
        with path.open('xb') as stream, gzip.GzipFile(filename='',mode='wb',fileobj=stream,mtime=0) as zipped:
            with tarfile.open(fileobj=zipped,mode='w|',format=tarfile.PAX_FORMAT) as archive:
                for leaf in group:
                    add_file(archive,materials_directory/leaf,'sources/'+leaf)
                    index['materials'][leaf]={'archive':name,'path':'sources/'+leaf,**materials[leaf]}
        check_asset(path);index['files'][name]=file_entry(path)
    validate_source_index(index,{**identity,'images':{k:{'id':v} for k,v in images.items()},'reference_images':{k:{'id':v} for k,v in reference_images.items()}})
    write_json(output_directory/'sources-manifest.json',index)
    validate_sources(output_directory)
    return index


def installation_name(manifest):return f'ratefreak-{manifest["version"]}-linux-amd64'


def validate_installation_archive(directory,path,manifest):
    try:
        _validate_installation_archive(directory,path,manifest)
    except tarfile.TarError as error:
        raise ValueError('Invalid uncompressed installation tar.') from error


def _validate_installation_archive(directory,path,manifest):
    prefix=installation_name(manifest);names={'release-manifest.json',*manifest['files']}
    expected={prefix}|{prefix+'/'+name for name in names}
    with tempfile.TemporaryDirectory(prefix='ratefreak-installation-') as temporary:
        root=Path(temporary)/prefix;root.mkdir()
        with tarfile.open(path,'r:') as archive:
            seen=set()
            for member in archive:
                if member.name not in expected or member.name in seen:
                    raise ValueError('Unsafe, duplicate or unindexed installation archive member.')
                seen.add(member.name)
                if member.name==prefix:
                    if not member.isdir():raise ValueError('Missing installation archive root directory.')
                    continue
                if not member.isfile():raise ValueError('Installation archive contains linked or special member.')
                leaf=member.name[len(prefix)+1:];original=regular_file(directory,leaf)
                if member.size!=original.stat().st_size:raise ValueError('Installation member size differs.')
                target=root/leaf
                with target.open('xb') as stream, archive.extractfile(member) as source:shutil.copyfileobj(source,stream)
                if file_entry(target)!=file_entry(original):raise ValueError('Installation member differs from staged release.')
            if seen!=expected:raise ValueError('Incomplete installation archive closure.')
        validate_bundle(root)


def package_installation(directory: Path, output: Path) -> Path:
    manifest=validate_bundle(directory)
    if manifest['format']!=2:raise ValueError('Installation download requires format 2.')
    prefix=installation_name(manifest)
    with output.open('xb') as stream, tarfile.open(fileobj=stream,mode='w|',format=tarfile.PAX_FORMAT) as archive:
        root=tarfile.TarInfo(prefix);root.type=tarfile.DIRTYPE;root.mode=0o755;archive.addfile(root)
        for name in sorted({'release-manifest.json',*manifest['files']}):
            add_file(archive,regular_file(directory,name),prefix+'/'+name)
    check_asset(output);validate_installation_archive(directory,output,manifest)
    return output


def source_guide(manifest):
    if 'delivery-tools.json' in manifest['files']:
        return f'''# Sources and installer for RateFreak {manifest['version']}

Download delivery-tools.tar.gz and delivery-tools.json, check their SHA256SUMS,
and extract delivery-tools.tar.gz into a new directory. This is the supported
operator entry point for this release. Its MAINTAINER_REVISION identifies the
corrected host tools; SOURCE_REVISION identifies the unchanged app images.
installation.tar.gz retains the original application source.

Download sources-manifest.json and every dependency-sources-NNN.tar.gz into
one source directory. Each archive opens independently; do not concatenate.
The indexed delivery-tools-source.tar.gz is byte-identical to the operator.
From the extracted delivery tools, run:

    python3 deploy/release/bundle.py verify-sources /path/to/source-downloads
    python3 deploy/release/bundle.py verify-release /path/to/installation --sources-directory /path/to/source-downloads
    python3 deploy/self-host/ratefreak.py --help

Extract ratefreak-{manifest['version']}-linux-amd64.tar into a separate installation
directory before using load-release. Verification does not start the app.
Reviewed source exceptions and accepted security risks remain in the source
materials and release notes.
'''
    return f'''# Dependency sources for RateFreak {manifest['version']}

Download sources-manifest.json and every dependency-sources-NNN.tar.gz from
this same versioned release. Each archive opens independently; do not concatenate.
The source index maps each original material to a canonical sources/ member.
coverage.json and reference-coverage.json map image roles and component versions
to reviewed sources, original notices, build instructions and retained exceptions.
The exact application and reference inventories are included as snapshots.

Download installation.tar.gz separately for the small application/operator tools,
extract it into a different directory, and run its verifier against this directory:

    python3 deploy/release/bundle.py verify-sources /path/to/source-downloads

This verifies coverage against declared inventories, not independent inspection
of image binaries. Reviewed exceptions and rebuild/provenance limitations remain
in the original materials. Full verification also requires the installation files:

    python3 deploy/release/bundle.py verify-release /path/to/installation --sources-directory /path/to/source-downloads

Operators can verify and load the installation offline without these source packs.
'''


def tooling_uploads(manifest):
    return {'delivery-tools.tar.gz','delivery-tools.json'} if 'delivery-tools.json' in manifest['files'] else set()


def expected_uploads(manifest,index):
    return tooling_uploads(manifest)|({'operator-acquisition.json'} if tooling_uploads(manifest) else set())|{installation_name(manifest)+'.tar','sources-manifest.json','DEPENDENCY-SOURCES.md',
        'installation.tar.gz','SHA256SUMS',*index['files']}


def checksums(files):
    return ''.join(row['sha256']+'  '+name+'\n' for name,row in sorted(files.items()) if name!='SHA256SUMS')


def prepare_downloads(directory: Path, output: Path, *, acquisition_receipt: Path | None = None) -> dict:
    manifest=validate_release(directory)
    if manifest['format']!=2:raise ValueError('Download preparation requires format 2.')
    index=read_manifest(directory/'sources-manifest.json')
    output.mkdir(parents=True,exist_ok=False)
    if tooling_uploads(manifest):
        from delivery_tools import validate_acquisition
        if acquisition_receipt is None:raise ValueError('Explicit packaged installer acquisition proof is required.')
        validate_acquisition(directory,acquisition_receipt)
        shutil.copyfile(acquisition_receipt,output/'operator-acquisition.json')
    package_installation(directory,output/(installation_name(manifest)+'.tar'))
    for name in ['sources-manifest.json','installation.tar.gz',*tooling_uploads(manifest),*index['files']]:
        with (output/name).open('xb') as target, regular_file(directory,name).open('rb') as source:shutil.copyfileobj(source,target)
    with (output/'DEPENDENCY-SOURCES.md').open('x') as stream:stream.write(source_guide(manifest))
    files={}
    for name in sorted(expected_uploads(manifest,index)-{'SHA256SUMS'}):
        path=regular_file(output,name);check_asset(path);files[name]=file_entry(path)
    with (output/'SHA256SUMS').open('x') as stream:stream.write(checksums(files))
    check_asset(output/'SHA256SUMS');files['SHA256SUMS']=file_entry(output/'SHA256SUMS')
    # Written last. An interrupted operation never has a completed upload inventory.
    write_json(output/'publication-files.json',{'format':1,'files':files})
    return validate_publication(directory,output)


def validate_publication(directory: Path, downloads_directory: Path, *, online_directory: Path | None = None) -> dict:
    if online_directory is not None:
        return validate_online_publication(directory,downloads_directory,online_directory)
    return _validate_offline_publication(directory,downloads_directory)


def _validate_offline_publication(directory: Path, downloads_directory: Path, *, combined=False) -> dict:
    manifest=validate_release(directory)
    if manifest['format']!=2:raise ValueError('Publication downloads require format 2.')
    index=read_manifest(directory/'sources-manifest.json')
    if downloads_directory.is_symlink():raise ValueError('Linked downloads directory.')
    inventory=read_manifest(downloads_directory/'publication-files.json')
    expected=expected_uploads(manifest,index)
    if inventory.get('format')!=1 or not isinstance(inventory.get('files'),dict) or set(inventory['files'])!=expected:
        raise ValueError('Incomplete publication upload inventory.')
    extras={'online-publication-files.json','OFFLINE-SHA256SUMS',installation_name(manifest)+'-online.tar.gz'} if combined else set()
    if {p.name for p in downloads_directory.iterdir()} != expected|{'publication-files.json'}|extras:
        raise ValueError('Unexpected publication downloads.')
    files={}
    for name in sorted(expected):
        path=regular_file(downloads_directory,'OFFLINE-SHA256SUMS' if combined and name=='SHA256SUMS' else name);check_asset(path);files[name]=file_entry(path)
        if files[name]!=inventory['files'][name]:raise ValueError('Publication file checksum/size differs: '+name)
    if (downloads_directory/('OFFLINE-SHA256SUMS' if combined else 'SHA256SUMS')).read_text()!=checksums(files):raise ValueError('Incomplete or changed public checksums.')
    for name in ['sources-manifest.json','installation.tar.gz',*tooling_uploads(manifest),*index['files']]:
        if files[name]!=file_entry(regular_file(directory,name)):raise ValueError('Publication copy differs: '+name)
    if (downloads_directory/'DEPENDENCY-SOURCES.md').read_text()!=source_guide(manifest):raise ValueError('Source guide differs from release.')
    if tooling_uploads(manifest):
        from delivery_tools import validate_acquisition
        validate_acquisition(directory,downloads_directory/'operator-acquisition.json')
    validate_release(directory,downloads_directory)
    validate_installation_archive(directory,downloads_directory/(installation_name(manifest)+'.tar'),manifest)
    return {'files':files,'installation_bytes':sum(row['bytes'] for row in manifest['files'].values())+(directory/'release-manifest.json').stat().st_size,
        'source_bytes':sum(row['bytes'] for row in index['files'].values()),
        'download_bytes':files[installation_name(manifest)+'.tar']['bytes'],
        'largest_asset':max(row['bytes'] for row in files.values()),'dependency_source_bytes_in_installation':0}


def _match_online_producers(document, frozen):
    if any(document[k] != frozen[k] for k in ('version', 'revision', 'platform', 'migration')):
        raise ValueError('Publication release identities differ.')
    for group in ('images', 'reference_images'):
        if {r:i['qualified_archive_id'] for r,i in document[group].items()} != {r:i['id'] for r,i in frozen[group].items()}:
            raise ValueError('Publication producer identities differ.')


def prepare_online_downloads(directory: Path, downloads_directory: Path, online_directory: Path, output: Path) -> dict:
    """Stage a new combined closure; never alter the approved offline downloads."""
    original=validate_publication(directory,downloads_directory)
    from online import validate_online,validate_online_archive,archive_name
    document=validate_online(online_directory)
    _match_online_producers(document, read_manifest(directory/'release-manifest.json'))
    name=archive_name(document);source=online_directory.parent/name
    validate_online_archive(online_directory,source)
    output.mkdir(parents=True,exist_ok=False)
    for leaf in [*original['files'],'publication-files.json']:
        target='OFFLINE-SHA256SUMS' if leaf=='SHA256SUMS' else leaf
        shutil.copyfile(regular_file(downloads_directory,leaf),output/target)
    shutil.copyfile(source,output/name)
    files={key:row for key,row in original['files'].items() if key!='SHA256SUMS'}
    files.update({name:file_entry(output/name),'OFFLINE-SHA256SUMS':original['files']['SHA256SUMS']})
    with (output/'SHA256SUMS').open('x') as stream:stream.write(checksums(files))
    files['SHA256SUMS']=file_entry(output/'SHA256SUMS')
    write_json(output/'online-publication-files.json',{'format':1,
        'offline_inventory_sha256':file_entry(downloads_directory/'publication-files.json')['sha256'],'files':files})
    return validate_online_publication(directory,output,online_directory)


def validate_online_publication(directory: Path, downloads_directory: Path, online_directory: Path) -> dict:
    if online_directory is None:raise ValueError('Final registry release gate requires an online directory.')
    original=_validate_offline_publication(directory,downloads_directory,combined=True)
    from online import validate_online,validate_online_archive,archive_name
    document=validate_online(online_directory)
    _match_online_producers(document, read_manifest(directory/'release-manifest.json'))
    inventory=read_manifest(downloads_directory/'online-publication-files.json')
    name=archive_name(document)
    expected={*original['files'],name,'OFFLINE-SHA256SUMS'}
    if (set(inventory)!={'format','offline_inventory_sha256','files'}
            or type(inventory['format']) is not int or inventory['format']!=1
            or inventory['offline_inventory_sha256']!=file_entry(downloads_directory/'publication-files.json')['sha256']
            or not isinstance(inventory['files'],dict) or set(inventory['files'])!=expected):
        raise ValueError('Incomplete or substituted combined publication inventory.')
    for leaf,row in inventory['files'].items():
        path=regular_file(downloads_directory,leaf);check_asset(path)
        if file_entry(path)!=row:raise ValueError('Combined publication checksum/size differs.')
    if (downloads_directory/'SHA256SUMS').read_text()!=checksums(inventory['files']):
        raise ValueError('Incomplete online publication checksums.')
    validate_online_archive(online_directory,downloads_directory/name)
    return {**original,'files':inventory['files'],'online_bytes':inventory['files'][name]['bytes'],
        'largest_asset':max(row['bytes'] for row in inventory['files'].values())}
