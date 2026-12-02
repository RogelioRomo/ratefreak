import copy
import io
import tarfile
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

class BundleTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.manifest={'format':1,'stage':'verified','version':'0.1.0','revision':'a'*40,'platform':'linux/amd64','migration':'migration-id','files':{},'images':{}}
        for i,name in enumerate(['api','web','tools']):
            file=name+'.tar.gz'
            with tarfile.open(self.root/file,'w') as archive:
                raw=json.dumps([{'RepoTags':['ratefreak-'+name+':0.1.0'],'Config':'config.json','Layers':[]}]).encode()
                entry=tarfile.TarInfo('manifest.json');entry.size=len(raw);archive.addfile(entry,io.BytesIO(raw))
            data=(self.root/file).read_bytes()
            self.manifest['files'][file]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
            self.manifest['images'][name]={'file':file,'id':'sha256:'+str(i)*64,'tag':'ratefreak-'+name+':0.1.0'}
        def artifact(name,data):
            (self.root/name).write_bytes(data)
            self.manifest['files'][name]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
        def archive(name,members):
            with tarfile.open(self.root/name,'w:gz') as tar:
                for leaf,value in members.items():
                    data=value if isinstance(value,bytes) else json.dumps(value).encode();item=tarfile.TarInfo(leaf);item.size=len(data);tar.addfile(item,io.BytesIO(data))
            data=(self.root/name).read_bytes();self.manifest['files'][name]={'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data)}
        images={name:entry['id'] for name,entry in self.manifest['images'].items()}
        baseline={name:'sha256:'+'f'*64 for name in images}
        inventory={'format':2,'images':{name:{'image_id':image,'runtime_evidence_schema':2,'components':[{'scope':'os','name':'libc','version':'1'}]} for name,image in images.items()}}
        required=['packaging/sharp-libvips-packaging.tar.gz','meson/gvdb.tar.gz','README.md','LICENSE.txt','instructions/rust_sources.py','instructions/offline_curl.py','instructions/rebuild_native.py','instructions/source_bundle.py','evidence/librsvg-edited.Cargo.lock','evidence/rust-coverage.json','native-sources/source.tar.gz','rust/crates/example.crate','librsvg.tar.gz']
        native_profile={'package':{'name':'@img/sharp-libvips-linux-x64','version':'1.0'},'components':{'vips':'1.0'},'native_sha256':'a'*64}
        native_manifest={**native_profile,'image_id':images['web'],'required_files':required,'librsvg_archive':'librsvg.tar.gz','coverage':{'native_archive_patch_files':1,'rust_registry_crates':1},'files':[{'file':name,'sha256':hashlib.sha256(b'source').hexdigest()} for name in required]}
        native_stream=io.BytesIO()
        with tarfile.open(fileobj=native_stream,mode='w:gz') as tar:
            members={'SOURCE-MANIFEST.json':json.dumps(native_manifest).encode(),**{name:b'source' for name in required}}
            for name,data in members.items():
                item=tarfile.TarInfo(name);item.size=len(data);tar.addfile(item,io.BytesIO(data))
        materials={'review.md':b'Review','sources.tar.gz':b'corresponding source','native.tar.gz':native_stream.getvalue()}
        inventory['images']['web']['native_profile']={key:value for key,value in native_manifest.items() if key!='image_id'}
        coverage={'images':{name:{'image_id':image,'review_record':'review.md','native_sidecar':'native.tar.gz','files':{leaf:hashlib.sha256(data).hexdigest() for leaf,data in materials.items()},'components':[{'scope':'os','name':'libc','version':'1','source_files':['sources.tar.gz']}]} for name,image in images.items()}}
        artifact('built-images.json',json.dumps(images).encode());artifact('baseline-images.json',json.dumps(baseline).encode());artifact('source-inventory.json',json.dumps(inventory).encode());artifact('RELEASE-NOTES.md',b'Notes')
        report={'identity':{'version':'0.1.0','revision':'a'*40},'complete':True,'checks':[{'check':name,'exitCode':0} for name in ['restore','tools','web-install','UnitTests','ProviderContractTests','IntegrationTests','operator','release','compliance','web-lint','web-typecheck','web-test','web-build','api-publish','model']],'tests':[{'suite':suite,'total':1,'executed':1,'passed':1,'failed':0,'skipped':0} for suite in ['UnitTests','IntegrationTests','ProviderContractTests']]}
        archive('reports.tar.gz',{'reports/verification.json':report});archive('installation.tar.gz',{'VERSION':b'0.1.0'})
        archive('fresh-acceptance.tar.gz',{'fresh-acceptance/acceptance.json':{'candidateImages':images,'freshInstall':True,'https':True}})
        archive('acceptance.tar.gz',{'acceptance/acceptance.json':{'candidateImages':images,'baselineImages':baseline,**{key:True for key in ['https','upgrade','dataPreserved','disabledUpdateChecks','ordinaryDenied','logoutDenied']}}})
        archive('sources.tar.gz',{'sources/coverage.json':coverage,**{'sources/'+name:data for name,data in materials.items()}})
        for name in images:archive(name+'-notices.tar.gz',{name+'-notices/manifest.json':{'notice_texts_complete':True},name+'-notices/runtime/evidence.json':{'schema':2,'runtime_packages':[],'copied_files':[]}})
        self.save()
    def tearDown(self):self.temp.cleanup()
    def save(self): (self.root/'release-manifest.json').write_text(json.dumps(self.manifest))
