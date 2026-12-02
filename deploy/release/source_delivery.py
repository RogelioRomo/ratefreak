"""Offline validation of separately delivered, image-bound dependency sources."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'self-host'))
from release_metadata import VERSION

IDENTITY_KEYS = ('version', 'revision', 'platform', 'images', 'reference_images')
RESERVED = {'coverage.json', 'reference-coverage.json', 'source-inventory.json', 'reference-inventory.json'}
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,180}')
PACK = re.compile(r'dependency-sources-[0-9]{3,}\.tar\.gz')
ASSET_CAP = 1_900_000_000


def file_identity(value):
    if (not isinstance(value, dict) or not isinstance(value.get('sha256'), str)
            or not re.fullmatch('[a-f0-9]{64}', value['sha256'])
            or type(value.get('bytes')) is not int or value['bytes'] < 0):
        raise ValueError('Invalid source file size/hash.')


def validate_source_index(index: dict, installation_manifest: dict) -> None:
    if (not isinstance(index, dict) or type(index.get('format')) is not int or index['format'] != 1
            or index.get('kind') != 'dependency-sources'):
        raise ValueError('Unsupported dependency source index.')
    version = index.get('version')
    if (not isinstance(version, str) or not VERSION.fullmatch(version) or len(version) > 128
            or not isinstance(index.get('revision'), str) or not re.fullmatch('[a-f0-9]{40}', index['revision'])
            or index.get('platform') != 'linux/amd64'):
        raise ValueError('Invalid source release identity.')
    for key, roles in [('images', {'api', 'web', 'tools'}), ('reference_images', {'postgres', 'caddy'})]:
        images = index.get(key)
        if (not isinstance(images, dict) or set(images) != roles
                or any(not isinstance(v, str) or not re.fullmatch('sha256:[a-f0-9]{64}', v) for v in images.values())):
            raise ValueError('Incomplete source image identities.')
        expected = installation_manifest.get(key, {})
        if images != {k: v['id'] for k, v in expected.items()}:
            raise ValueError('Source index differs from installation images.')
    if any(index.get(k) != installation_manifest.get(k) for k in ('version', 'revision', 'platform')):
        raise ValueError('Source index differs from installation identity.')
    if index.get('coverage_file') != 'coverage.json' or index.get('reference_coverage_file') != 'reference-coverage.json':
        raise ValueError('Missing canonical source coverage records.')
    files, materials = index.get('files'), index.get('materials')
    if not isinstance(files, dict) or not files or not isinstance(materials, dict) or not RESERVED <= materials.keys():
        raise ValueError('Incomplete source archive/material inventory.')
    for name, value in files.items():
        if not PACK.fullmatch(name):raise ValueError('Unsafe source archive name.')
        file_identity(value)
        if value['bytes'] >= ASSET_CAP:raise ValueError('Source archive exceeds asset cap: '+name)
    if set(files)!={f'dependency-sources-{number:03d}.tar.gz' for number in range(1,len(files)+1)}:
        raise ValueError('Source archives must be numbered consecutively from 001.')
    from delivery_tools import modern
    if modern(index):
        if not {'delivery-tools-source.tar.gz','delivery-tools.json'}<=materials.keys():raise ValueError('Missing corresponding operator supplement source.')
        if 'delivery-tools.json' in installation_manifest.get('files',{}):
            for source,delivered in [('delivery-tools-source.tar.gz','delivery-tools.tar.gz'),('delivery-tools.json','delivery-tools.json')]:
                row=materials[source]
                if {key:row[key] for key in ('sha256','bytes')}!=installation_manifest['files'][delivered]:raise ValueError('Indexed first-party source differs from operator supplement.')
    used = set()
    for name, value in materials.items():
        if not NAME.fullmatch(name):raise ValueError('Unsafe source material name.')
        file_identity(value)
        if value.get('archive') not in files or value.get('path') != 'sources/' + name:
            raise ValueError('Invalid source material archive/member mapping.')
        used.add(value['archive'])
    if used != set(files):raise ValueError('Empty or unreferenced source archive.')

import hashlib
import json
import shutil
import tarfile
import tempfile
from contextlib import contextmanager
from release_metadata import read_manifest, regular_file


def installation_identity(index):
    return {**{k:index.get(k) for k in ('version','revision','platform')},
        **{key:{role:{'id':image} for role,image in index.get(key,{}).items()} for key in ('images','reference_images')}}


def check_file(path, expected):
    file_identity(expected)
    if path.stat().st_size != expected['bytes']:
        raise ValueError('Source archive size mismatch: '+path.name)
    with path.open('rb') as stream:
        if hashlib.file_digest(stream,'sha256').hexdigest() != expected['sha256']:
            raise ValueError('Source archive checksum mismatch: '+path.name)


@contextmanager
def reconstructed_sources(directory):
    """Copy only canonical regular members into a private, disposable directory."""
    if directory.is_symlink():raise ValueError('Linked source directory.')
    index = read_manifest(directory/'sources-manifest.json')
    validate_source_index(index, installation_identity(index))
    with tempfile.TemporaryDirectory(prefix='ratefreak-sources-') as temporary:
        root = Path(temporary)
        for name, expected in index['files'].items():
            path = regular_file(directory,name); check_file(path,expected)
            required = {row['path']: (leaf,row) for leaf,row in index['materials'].items() if row['archive']==name}
            seen = set()
            with tarfile.open(path,'r:gz') as archive:
                for member in archive:
                    if member.name in seen:raise ValueError('Duplicate source archive member.')
                    seen.add(member.name)
                    if member.isdir() and member.name=='sources':continue
                    if not member.isfile() or member.name not in required:
                        raise ValueError('Unsafe or unindexed source archive member.')
                    leaf, row = required[member.name]
                    if member.size != row['bytes']:raise ValueError('Source member size mismatch.')
                    target = root/leaf
                    with target.open('xb') as output, archive.extractfile(member) as stream:
                        shutil.copyfileobj(stream,output)
                    check_file(target,row)
            if seen-{'sources'} != set(required):raise ValueError('Missing source archive members.')
        yield index, root


def validate_materials(index, root):
    from source_inventory import validate_coverage, validate_native
    from reference_sources import validate_inventory, validate_coverage as validate_references
    inventory = read_manifest(root/'source-inventory.json')
    references = read_manifest(root/'reference-inventory.json')
    if {role:row['image_id'] for role,row in inventory.get('images',{}).items()} != index['images']:
        raise ValueError('Source inventory differs from declared images.')
    validate_inventory(references,index['reference_images'])
    coverage = read_manifest(root/'coverage.json'); reference_coverage = read_manifest(root/'reference-coverage.json')
    validate_coverage(coverage,inventory); validate_references(reference_coverage,references)
    for row in [*coverage['images'].values(), *reference_coverage['images'].values()]:
        for name, digest in row['files'].items():
            if name not in index['materials'] or index['materials'][name]['sha256'] != digest:
                raise ValueError('Missing or changed corresponding source/notice material.')
    tool_materials={'delivery-tools-source.tar.gz','delivery-tools.json'}
    if tool_materials & index['materials'].keys():
        if not tool_materials<=index['materials'].keys():raise ValueError('Incomplete tooling source supplement.')
        from delivery_tools import read_json,validate_payload,identity
        metadata=read_json(root/'delivery-tools.json')
        validate_payload(metadata,root/'delivery-tools-source.tar.gz')
        if metadata['candidate']!=identity(installation_identity(index)):raise ValueError('Tool source belongs to another candidate.')
    native = coverage['images']['web'].get('native_sidecar')
    if native not in coverage['images']['web']['files']:
        raise ValueError('Missing image-bound native source sidecar.')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'compliance'))
    from source_bundle import verify
    validate_native(verify(root/native),inventory)


def validate_sources(sources_directory: Path) -> dict:
    """Check source coverage against declared inventories, not image binaries."""
    try:
        with reconstructed_sources(sources_directory) as (index, root):
            validate_materials(index,root)
            return index
    except (KeyError, TypeError, AttributeError, tarfile.TarError) as error:
        raise ValueError('Malformed or incomplete dependency source evidence.') from error


def validate_source_delivery(installation_directory: Path, sources_directory: Path) -> dict:
    from release_bundle import validate_bundle
    manifest = validate_bundle(installation_directory)
    if manifest['format'] != 2:raise ValueError('Separate source delivery requires installation format 2.')
    try:
        with reconstructed_sources(sources_directory) as (index, root):
            validate_source_index(index,manifest); validate_materials(index,root)
            if (installation_directory/'sources-manifest.json').read_bytes() != (sources_directory/'sources-manifest.json').read_bytes():
                raise ValueError('Source index bytes differ from installation.')
            for name in ('source-inventory.json','reference-inventory.json'):
                if (installation_directory/name).read_bytes() != (root/name).read_bytes():
                    raise ValueError('Source inventory snapshot differs from installation: '+name)
            if 'delivery-tools.json' in manifest['files']:
                for delivered,source in [('delivery-tools.json','delivery-tools.json'),('delivery-tools.tar.gz','delivery-tools-source.tar.gz')]:
                    if (installation_directory/delivered).read_bytes()!=(root/source).read_bytes():raise ValueError('Delivered operator differs from indexed first-party source.')
            return index
    except (KeyError, TypeError, AttributeError, tarfile.TarError) as error:
        raise ValueError('Malformed or incomplete dependency source evidence.') from error


def validate_release(directory: Path, sources_directory: Path | None = None) -> dict:
    from release_bundle import validate_bundle
    manifest = validate_bundle(directory)
    if manifest['format'] == 2:
        validate_source_delivery(directory, sources_directory if sources_directory is not None else directory)
    return manifest
