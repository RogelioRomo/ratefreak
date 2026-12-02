"""Deterministic dependency-source packing and shared immutable file helpers."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from source_delivery import ASSET_CAP, NAME, RESERVED, validate_source_index, validate_sources
from release_metadata import read_manifest, regular_file, checksums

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
