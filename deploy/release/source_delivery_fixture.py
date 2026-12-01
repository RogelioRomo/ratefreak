"""Small five-image release with real Docker metadata and compliance evidence."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import tarfile


def entry(data):
    return {'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}


def tar_bytes(members, mode="w:gz"):
    stream = io.BytesIO()
    with tarfile.open(fileobj=stream, mode=mode) as archive:
        for name, data in members.items():
            member = tarfile.TarInfo(name); member.size = len(data)
            archive.addfile(member, io.BytesIO(data))
    return stream.getvalue()


def unpack(data):
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        return {m.name: archive.extractfile(m).read() for m in archive if m.isfile()}


class DeliveryFixture:
    def __init__(self):
        spec = importlib.util.spec_from_file_location('reference_fixture', Path(__file__).with_name('test_reference_manifest.py'))
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        self.fixture = module.ReferenceManifestTests(); self.fixture.setUp()
        self.root = self.fixture.root; self.manifest = self.fixture.manifest
        replacement = {}
        for role, image in (self.manifest['images'] | self.manifest['reference_images']).items():
            raw = json.dumps({'architecture':'amd64','os':'linux','rootfs':{'type':'layers','diff_ids':[]},'config':{'Labels':{
                'org.opencontainers.image.version':'0.1.0', 'org.opencontainers.image.revision':'a'*40, 'role':role}}}).encode()
            digest = hashlib.sha256(raw).hexdigest()
            replacement[image['id']] = 'sha256:' + digest; image['id'] = 'sha256:' + digest
            self.artifact(image['file'], tar_bytes({'manifest.json': json.dumps([{'Config':digest+'.json','RepoTags':[image['tag']],'Layers':[]}]).encode(), digest+'.json':raw}))
        def replace(data):
            for old, new in replacement.items(): data = data.replace(old.encode(), new.encode())
            return data
        for name in list(self.manifest['files']):
            if name in {v['file'] for v in (self.manifest['images'] | self.manifest['reference_images']).values()}:continue
            data = (self.root/name).read_bytes()
            if name.endswith('.json'): self.artifact(name, replace(data))
            elif name.endswith('.tar.gz'):
                members = unpack(data)
                for leaf, value in members.items():
                    if leaf.endswith('.json'):members[leaf] = replace(value)
                if name == 'sources.tar.gz':
                    native = unpack(members['sources/native.tar.gz'])
                    native['SOURCE-MANIFEST.json'] = replace(native['SOURCE-MANIFEST.json'])
                    members['sources/native.tar.gz'] = tar_bytes(native)
                    for leaf in ['sources/coverage.json', 'sources/reference-coverage.json']:
                        coverage = json.loads(members[leaf])
                        for row in coverage['images'].values():
                            for material in row['files']:row['files'][material] = entry(members['sources/'+material])['sha256']
                        members[leaf] = json.dumps(coverage).encode()
                if name == 'acceptance.tar.gz':
                    receipt = json.loads(members['acceptance/acceptance.json'])
                    receipt.update(baselineVersion='0.1.0', baselineRevision='b'*40,
                        baselineReferenceImages={'postgres':'sha256:'+'e'*64,'caddy':'sha256:'+'d'*64},
                        upgradePreservation={'original_column_rows_preserved':True,'originalArtworkAndKeysPreserved':True})
                    members['acceptance/acceptance.json'] = json.dumps(receipt).encode()
                self.artifact(name, tar_bytes(members))
        self.materials = {name.removeprefix('sources/'):data for name,data in unpack((self.root/'sources.tar.gz').read_bytes()).items()}
        for name in ['source-inventory.json','reference-inventory.json']:self.materials[name] = (self.root/name).read_bytes()
        self.artifact('baseline-reference-images.json',json.dumps({'postgres':'sha256:'+'e'*64,'caddy':'sha256:'+'d'*64}).encode())
        self.artifact('baseline-identity.json',json.dumps({'version':'0.1.0','revision':'b'*40}).encode())
        self.manifest['format'] = 2
        self.manifest['files'].pop('sources.tar.gz'); (self.root/'sources.tar.gz').unlink()
        self.index = {'format':1,'kind':'dependency-sources',**{k:self.manifest[k] for k in ['version','revision','platform']},
            'images':{k:v['id'] for k,v in self.manifest['images'].items()},
            'reference_images':{k:v['id'] for k,v in self.manifest['reference_images'].items()},
            'coverage_file':'coverage.json','reference_coverage_file':'reference-coverage.json','files':{},'materials':{}}
        self.pack()

    def inspect(self, tag):
        image=next(v for v in (self.manifest['images']|self.manifest['reference_images']).values() if v['tag']==tag)
        with tarfile.open(self.root/image['file']) as archive:
            saved=json.load(archive.extractfile('manifest.json'))[0]
            config=json.load(archive.extractfile(saved['Config']))
        return {'Id':image['id'],'Architecture':config['architecture'],'Os':config['os'],
                'Config':config['config'],'RootFS':{'Type':config['rootfs']['type'],'Layers':config['rootfs']['diff_ids']}}

    def artifact(self, name, data):self.fixture.artifact(name, data)
    def save(self): (self.root/'release-manifest.json').write_text(json.dumps(self.manifest))
    def pack(self):
        name = 'dependency-sources-001.tar.gz'
        data = tar_bytes({'sources/'+k:v for k,v in self.materials.items()})
        (self.root/name).write_bytes(data); self.index['files'] = {name:entry(data)}
        self.index['materials'] = {k:{'archive':name,'path':'sources/'+k,**entry(v)} for k,v in self.materials.items()}
        self.save_index()
    def save_index(self):
        self.artifact('sources-manifest.json', json.dumps(self.index).encode()); self.save()
    def cleanup(self):self.fixture.tearDown()
