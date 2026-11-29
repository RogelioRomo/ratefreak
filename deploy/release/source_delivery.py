"""Offline validation of separately delivered, image-bound dependency sources."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'self-host'))
from release_bundle import VERSION

IDENTITY_KEYS = ('version', 'revision', 'platform', 'images', 'reference_images')
RESERVED = {'coverage.json', 'reference-coverage.json', 'source-inventory.json', 'reference-inventory.json'}
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,180}')
PACK = re.compile(r'dependency-sources-[0-9]{3,}.tar.gz')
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
    used = set()
    for name, value in materials.items():
        if not NAME.fullmatch(name):raise ValueError('Unsafe source material name.')
        file_identity(value)
        if value.get('archive') not in files or value.get('path') != 'sources/' + name:
            raise ValueError('Invalid source material archive/member mapping.')
        used.add(value['archive'])
    if used != set(files):raise ValueError('Empty or unreferenced source archive.')
