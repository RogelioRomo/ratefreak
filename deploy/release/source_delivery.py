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
        from delivery_tools import read_json,validate_payload,identity,archive_files,ONLINE_FILES,validate_online_export
        metadata=read_json(root/'delivery-tools.json')
        if metadata.get('format')==2:
            payload=archive_files(root/'delivery-tools-source.tar.gz',ONLINE_FILES)
            with tempfile.TemporaryDirectory(prefix='ratefreak-native-tool-source-') as temporary:
                operator=Path(temporary)
                for name,raw in payload.items():
                    path=operator/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
                validate_online_export(metadata,operator,installation_identity(index))
        else:
            validate_payload(metadata,root/'delivery-tools-source.tar.gz')
        if metadata['candidate']!=identity(installation_identity(index)):raise ValueError('Tool source belongs to another candidate.')
    native = coverage['images']['web'].get('native_sidecar')
    if native not in coverage['images']['web']['files']:
        raise ValueError('Missing image-bound native source sidecar.')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'compliance'))
    from source_bundle import verify
    validate_native(verify(root/native),inventory)


def _validate_dependency_sources(sources_directory: Path) -> dict:
    """Check source coverage against declared inventories, not image binaries."""
    try:
        with reconstructed_sources(sources_directory) as (index, root):
            validate_materials(index,root)
            return index
    except (KeyError, TypeError, AttributeError, tarfile.TarError) as error:
        raise ValueError('Malformed or incomplete dependency source evidence.') from error


def _online_source_metadata(directory):
    """Read small declarations only; never open source payloads."""
    from urllib.parse import urlsplit
    reference = read_manifest(directory/'source-reference.json')
    index = read_manifest(directory/'sources-manifest.json')
    candidate = installation_identity(index)
    validate_source_index(index, candidate)
    from delivery_tools import identity
    if (set(reference) != {'format', 'kind', 'candidate', 'dependency_index', 'packs', 'tooling'}
            or type(reference.get('format')) is not int or reference['format'] != 1
            or reference.get('kind') != 'online-sources' or reference.get('candidate') != identity(candidate)):
        raise ValueError('Invalid source reference or mismatched source/image identity.')
    def asset(value, name, row=None):
        if not isinstance(value, dict) or set(value) != {'name', 'sha256', 'bytes', 'url'}:
            raise ValueError('Invalid source asset reference.')
        file_identity(value)
        url = urlsplit(value['url'])
        if (value['name'] != name or url.scheme != 'https' or url.netloc != 'github.com'
                or url.path != '/RogelioRomo/ratefreak/releases/download/v'+index['version']+'/'+name
                or url.query or url.fragment or row is not None and any(value[k] != row[k] for k in ('sha256', 'bytes'))):
            raise ValueError('Source asset hash, size or permanent URL differs.')
    from delivery_tools import entry
    asset(reference['dependency_index'], 'sources-manifest.json', entry((directory/'sources-manifest.json').read_bytes()))
    if not isinstance(reference['packs'], dict) or set(reference['packs']) != set(index['files']):
        raise ValueError('Missing or changed retained dependency packs.')
    for name, row in index['files'].items(): asset(reference['packs'][name], name, row)
    tooling = reference['tooling']
    if not isinstance(tooling, dict) or set(tooling) != {'metadata', 'source'}:
        raise ValueError('Missing corresponding first-party tooling source.')
    asset(tooling['metadata'], 'delivery-tools.json', entry((directory/'delivery-tools.json').read_bytes()))
    asset(tooling['source'], 'delivery-tools-source.tar.gz')
    return reference, index, candidate


def _validate_online_tool_source(directory, reference, candidate):
    from delivery_tools import ONLINE_FILES, archive_files, read_json, validate_online_export
    source = regular_file(directory, 'delivery-tools-source.tar.gz')
    check_file(source, reference['tooling']['source'])
    payload = archive_files(source, ONLINE_FILES)
    with tempfile.TemporaryDirectory(prefix='ratefreak-online-tool-source-') as temporary:
        root = Path(temporary)
        for name, raw in payload.items():
            path=root/name; path.parent.mkdir(parents=True, exist_ok=True); path.write_bytes(raw)
        validate_online_export(read_json(directory/'delivery-tools.json'), root, candidate)


def validate_sources(sources_directory: Path) -> dict:
    """Verify dependency materials and separately indexed current operator source."""
    directory = Path(sources_directory)
    index = _validate_dependency_sources(directory)
    if (directory/'source-reference.json').exists():
        reference, declared, candidate = _online_source_metadata(directory)
        if declared != index: raise ValueError('Source declarations changed during validation.')
        _validate_online_tool_source(directory, reference, candidate)
    return index


def validate_source_receipt(directory: Path, online_directory: Path) -> dict:
    """Check a trusted receipt's exact small hash closure without reading payloads.

    The caller must authenticate the immutable envelope containing this receipt.
    This function cannot establish producer authenticity from local files alone.
    """
    from delivery_tools import entry, identity
    directory = Path(directory); online_directory = Path(online_directory)
    reference, index, candidate = _online_source_metadata(directory)
    document = read_manifest(online_directory/'online-release.json')
    if (document.get('format') != 2 or document.get('kind') != 'online-release'
            or any(document.get(k) != candidate[k] for k in ('version','revision','platform'))):
        raise ValueError('Source receipt belongs to another online release.')
    for group in ('images','reference_images'):
        if {r:i['qualified_archive_id'] for r,i in document[group].items()} != index[group]:
            raise ValueError('Source receipt image identities differ.')
    for name in ('source-reference.json', 'sources-manifest.json', 'delivery-tools.json'):
        if (directory/name).read_bytes() != (online_directory/name).read_bytes():
            raise ValueError('Source receipt metadata differs from installer: '+name)
    receipt = read_manifest(directory/'source-delivery-receipt.json')
    assets = {'sources-manifest.json': reference['dependency_index'], **reference['packs'],
              'delivery-tools.json': reference['tooling']['metadata'],
              'delivery-tools-source.tar.gz': reference['tooling']['source']}
    expected = {'format': 1, 'kind': 'online-source-delivery', 'candidate': identity(candidate),
        'source_reference_sha256': entry((directory/'source-reference.json').read_bytes())['sha256'],
        'dependency_index_sha256': reference['dependency_index']['sha256'],
        'operator_sha256': reference['tooling']['metadata']['sha256'],
        'assets': assets, 'complete': True, 'access_mode': receipt.get('access_mode')}
    if (receipt != expected or type(receipt.get('format')) is not int or receipt.get('complete') is not True
            or receipt.get('access_mode') not in {'authenticated-draft', 'anonymous-public'}):
        raise ValueError('Missing, incomplete or mismatched online source receipt.')
    return receipt


def prepare_online_sources(retained_directory: Path, online_directory: Path,
                           tooling_source: Path, output: Path, *, access_mode: str) -> dict:
    """Explicit full source operation: unchanged packs plus current tooling source.

    The caller uploads only this operation's completed output to the version draft.
    No dependency pack is rebuilt, repacked, filtered or reacquired here.
    """
    from online import validate_online, file_entry, write_json
    from delivery_tools import identity
    if access_mode not in {'authenticated-draft', 'anonymous-public'}:
        raise ValueError('Source acquisition mode must be explicit.')
    retained_directory=Path(retained_directory);online_directory=Path(online_directory);output=Path(output)
    document = validate_online(online_directory)
    index = read_manifest(online_directory/'sources-manifest.json')
    if (retained_directory/'sources-manifest.json').read_bytes() != (online_directory/'sources-manifest.json').read_bytes():
        raise ValueError('Retained source index differs from installer.')
    output.mkdir(parents=True, exist_ok=False)
    for name in ['sources-manifest.json', *index['files']]:
        shutil.copyfile(regular_file(retained_directory, name), output/name)
    for name in ('delivery-tools.json','source-reference.json'):
        shutil.copyfile(regular_file(online_directory, name), output/name)
    if tooling_source.is_symlink() or not tooling_source.is_file():
        raise ValueError('Missing or linked current tooling source.')
    shutil.copyfile(tooling_source, output/'delivery-tools-source.tar.gz')
    validate_sources(output)
    reference, _, candidate = _online_source_metadata(output)
    assets={'sources-manifest.json':reference['dependency_index'], **reference['packs'],
        'delivery-tools.json':reference['tooling']['metadata'],
        'delivery-tools-source.tar.gz':reference['tooling']['source']}
    guide = ['# Dependency and operator sources', '',
        'Version '+document['version']+'; application revision '+document['revision']+'.',
        'Dependency packs retain their original bytes. Current operator source is delivered separately.',
        'During draft testing use the authenticated release-assets API; permanent public URLs are checked after publication.', '']
    guide += [name+' — '+row['url']+' — SHA-256 '+row['sha256'] for name,row in sorted(assets.items())]
    (output/'DEPENDENCY-SOURCES.md').write_text('\n'.join(guide)+'\n')
    receipt={'format':1,'kind':'online-source-delivery','candidate':identity(candidate),
        'source_reference_sha256':file_entry(output/'source-reference.json')['sha256'],
        'dependency_index_sha256':reference['dependency_index']['sha256'],
        'operator_sha256':reference['tooling']['metadata']['sha256'],
        'assets':assets,'complete':True,'access_mode':access_mode}
    write_json(output/'source-delivery-receipt.json',receipt)
    names=[*assets,'source-reference.json','source-delivery-receipt.json','DEPENDENCY-SOURCES.md']
    (output/'SOURCE-SHA256SUMS').write_text(''.join(file_entry(output/name)['sha256']+'  '+name+'\n' for name in sorted(names)))
    validate_source_receipt(output, online_directory)
    return receipt


def upload_online_sources(github, directory: Path, online_directory: Path) -> dict:
    """Explicit draft-only upload; preflight every asset before the first write.

    Matching retained assets are reused. Conflicts are never overwritten and
    historical assets outside this operation are never removed.
    """
    from online import validate_online, file_entry
    directory=Path(directory);online_directory=Path(online_directory)
    document=validate_online(online_directory)
    receipt=validate_source_receipt(directory,online_directory)
    if receipt['access_mode']!='authenticated-draft':
        raise ValueError('Draft upload requires authenticated draft source verification.')
    names=set(receipt['assets'])|{'source-reference.json','source-delivery-receipt.json','DEPENDENCY-SOURCES.md','SOURCE-SHA256SUMS'}
    expected={name:file_entry(regular_file(directory,name)) for name in names}
    for name,row in receipt['assets'].items():
        if expected[name]!={k:row[k] for k in ('sha256','bytes')}:
            raise ValueError('Prepared source asset changed before upload: '+name)

    def inventory():
        draft=github.draft_release(document['version'])
        if (draft.get('draft') is not True or draft.get('tag_name')!='v'+document['version']
                or type(draft.get('id')) is not int or not isinstance(draft.get('assets'),list)):
            raise ValueError('Expected the existing unpublished version draft.')
        rows={}
        for asset in draft['assets']:
            name=asset.get('name')
            if name in rows:raise ValueError('Ambiguous draft asset inventory.')
            rows[name]=asset
        for name,row in expected.items():
            asset=rows.get(name)
            if asset is not None and (asset.get('size')!=row['bytes'] or asset.get('digest')!='sha256:'+row['sha256']):
                raise ValueError('Draft asset conflict; retained assets are immutable: '+name)
        return draft['id'],rows

    release_id,existing=inventory()
    for name in sorted(names-existing.keys()):
        current_id,current=inventory()
        if current_id!=release_id:raise ValueError('Draft identity changed during source upload.')
        if name not in current:github.upload(document['version'],directory/name)
    current_id,current=inventory()
    if current_id!=release_id or not names<=current.keys():raise ValueError('Incomplete draft source upload.')
    return receipt
