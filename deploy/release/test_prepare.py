import io
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
import prepare

class PreparationTests(unittest.TestCase):
    def test_candidate_source_archive_excludes_untracked_and_private_paths(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/'repo';root.mkdir();out=Path(temp)/'source.tar.gz'
            def git(*args):return subprocess.check_output(['git','-C',str(root),*args],text=True)
            git('init','-q');(root/'LICENSE').write_text('license');(root/'untracked').write_text('private')
            git('add','LICENSE');git('-c','user.name=Test','-c','user.email=test@example.test','commit','-qm','fixture')
            prepare.source_archive(root,out)
            with tarfile.open(out) as archive:self.assertEqual(archive.getnames(),['LICENSE','SOURCE_REVISION'])
            (root/'credentials.env').write_text('secret');git('add','credentials.env');git('-c','user.name=Test','-c','user.email=test@example.test','commit','-qm','bad')
            with self.assertRaises(ValueError):prepare.source_archive(root,Path(temp)/'bad.tar.gz')
    def test_incomplete_image_source_evidence_is_blocking(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'coverage.json').write_text(json.dumps({'format':1,'images':{}}))
            with self.assertRaises(ValueError):prepare.source_evidence(root,{'api':'sha256:'+'a'*64},root/'out')
    def test_notes_must_name_upgrade_and_migration_requirements(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'notes.md';path.write_text('# Release\nChanges only')
            with self.assertRaises(ValueError):prepare.validate_notes(path,'0.1.0')
            path.write_text('# 0.1.0\n## Changes\nInitial release.\n## Upgrade\nManual, back up first.\n## Migrations\nExplicit migration.\n## Recovery\nRestore matching backup.\n## Known issues\nSee status.')
            prepare.validate_notes(path,'0.1.0')
    def test_existing_candidate_is_not_overwritten(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/'candidate';path.mkdir();(path/'keep').write_text('bytes')
            with self.assertRaises(FileExistsError):prepare.new_output(path)
            self.assertEqual((path/'keep').read_text(),'bytes')
    def test_native_source_sidecar_must_match_exact_web_image(self):
        from unittest.mock import patch
        import hashlib,sys
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'compliance'))
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);images={name:'sha256:'+str(i)*64 for i,name in enumerate(['api','web','tools'])}
            (root/'review.md').write_text('Reviewed component source mapping')
            (root/'web.native-sources.tar.gz').write_bytes(b'native sidecar')
            files={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in ['review.md','web.native-sources.tar.gz']}
            entries={name:{'image_id':image,'scopes':list(prepare.SOURCE_SCOPES[name]),'review_record':'review.md','files':files,'native_sidecar':'web.native-sources.tar.gz'} for name,image in images.items()}
            (root/'coverage.json').write_text(json.dumps({'format':1,'images':entries}))
            with patch('source_bundle.verify',return_value={'image_id':'sha256:'+'f'*64}),self.assertRaises(ValueError):prepare.source_evidence(root,images,root/'out')

    def test_finalization_refuses_a_candidate_from_another_revision(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'candidate-manifest.json').write_text(json.dumps({'version':'0.1.0','revision':'b'*40}))
            with self.assertRaises(ValueError):prepare.resume_candidate(root,{'version':'0.1.0','revision':'a'*40},root/'sources')
    def test_official_context_exports_only_committed_tagged_bytes(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)/'repo';root.mkdir()
            def git(*args):return subprocess.check_output(['git','-C',str(root),*args],text=True).strip()
            git('init','-q');(root/'safe').write_text('committed');(root/'.gitignore').write_text('*.pem\n')
            git('add','.');git('-c','user.name=Test','-c','user.email=test@example.test','commit','-qm','fixture')
            (root/'secret.pem').write_text('local private data')
            context=Path(temp)/'context';prepare.export_context(root,git('rev-parse','HEAD'),context)
            self.assertEqual((context/'safe').read_text(),'committed');self.assertFalse((context/'secret.pem').exists())
    def test_public_evidence_archives_omit_local_owner_metadata(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'reports').mkdir();(root/'reports/verification.json').write_text('{}')
            prepare.freeze_directory(root,'reports')
            with tarfile.open(root/'reports.tar.gz') as archive:
                self.assertTrue(all(m.uid==0 and m.gid==0 and not m.uname and not m.gname for m in archive))
    def test_resume_produces_a_separate_verified_release_from_exact_review_bytes(self):
        import importlib.util,hashlib
        from unittest.mock import patch
        spec=importlib.util.spec_from_file_location('release_bundle_fixture',Path(__file__).resolve().parents[1]/'self-host/test_release_bundle.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        fixture=module.BundleTests();fixture.setUp()
        try:
            root=fixture.root;manifest=fixture.manifest;manifest['stage']='review'
            for name in ['sources.tar.gz','acceptance.tar.gz','fresh-acceptance.tar.gz','baseline-images.json']:manifest['files'].pop(name)
            (root/'release-manifest.json').unlink();(root/'candidate-manifest.json').write_text(json.dumps(manifest))
            before={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in manifest['files']}
            images={name:entry['id'] for name,entry in manifest['images'].items()};baseline={name:'sha256:'+'f'*64 for name in images}
            def inspected(command,**kwargs):
                name=command[-1].split(':')[0].removeprefix('ratefreak-')
                value={'Id':images[name],'Os':'linux','Architecture':'amd64','Config':{'Labels':{'org.opencontainers.image.version':'0.1.0','org.opencontainers.image.revision':'a'*40}}}
                return subprocess.CompletedProcess(command,0,stdout=json.dumps([value]))
            def source_materials(directory,actual,output,inventory):
                self.assertEqual(actual,images)
                with tarfile.open(root/'sources.tar.gz') as tar:tar.extractall(output.parent,filter='data')
            def execute(command,cwd=None,output=None):
                if '--report-directory' in command:
                    target=Path(command[command.index('--report-directory')+1]);target.mkdir()
                    upgrade='--baseline-images-json' in command
                    receipt={'candidateImages':images,'baselineImages':baseline if upgrade else None,'freshInstall':not upgrade,'upgrade':upgrade,**{key:True for key in ['https','dataPreserved','disabledUpdateChecks','ordinaryDenied','logoutDenied']}}
                    (target/'acceptance.json').write_text(json.dumps(receipt))
                return ''
            with patch.object(prepare.subprocess,'run',side_effect=inspected),patch.object(prepare,'run',side_effect=execute),patch.object(prepare,'baseline_images',return_value=baseline),patch.object(prepare,'source_evidence',side_effect=source_materials):
                result=prepare.resume_candidate(root,{'version':'0.1.0','revision':'a'*40},root/'reviewed-inputs')
            self.assertEqual(result['stage'],'verified');self.assertTrue((root/'release/release-manifest.json').exists())
            self.assertFalse((root/'release-manifest.json').exists())
            self.assertEqual(before,{name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in manifest['files']})
        finally:fixture.tearDown()

    def test_reference_source_review_is_required_when_reference_inventory_is_supplied(self):
        from unittest.mock import patch
        import importlib.util
        spec=importlib.util.spec_from_file_location('reference_bundle_fixture',Path(__file__).resolve().parents[1]/'self-host/test_release_bundle.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        fixture=module.BundleTests();fixture.setUp()
        try:
            root=fixture.root;materials=root/'materials';materials.mkdir()
            with tarfile.open(root/'sources.tar.gz') as archive:archive.extractall(materials,filter='data')
            materials=materials/'sources';coverage=json.loads((materials/'coverage.json').read_text());coverage['format']=1
            for role,row in coverage['images'].items():row['scopes']=sorted(prepare.SOURCE_SCOPES[role])
            (materials/'coverage.json').write_text(json.dumps(coverage))
            images={role:e['id'] for role,e in fixture.manifest['images'].items()}
            inventory=json.loads((root/'source-inventory.json').read_text())
            refs={'format':1,'images':{role:{'image_id':'sha256:'+digit*64,'components':[{'scope':'os','name':'libc','version':'1'}]} for role,digit in [('postgres','3'),('caddy','4')]}}
            with self.assertRaises(ValueError):prepare.source_evidence(materials,images,root/'without-reference-proof',inventory,reference_inventory=refs)
            import hashlib
            (materials/'reference-notices.txt').write_text('Original reference package license')
            reference_files={name:hashlib.sha256((materials/name).read_bytes()).hexdigest() for name in ['review.md','sources.tar.gz','reference-notices.txt']}
            reference={'format':1,'images':{role:{'image_id':row['image_id'],'review_record':'review.md','files':reference_files,'components':[{**row['components'][0],'source_files':['sources.tar.gz'],'notice_files':['reference-notices.txt']}]} for role,row in refs['images'].items()}}
            (materials/'reference-coverage.json').write_text(json.dumps(reference))
            result=prepare.source_evidence(materials,images,root/'complete-reference-proof',inventory,reference_inventory=refs)
            self.assertEqual(result['images']['api']['image_id'],images['api'])
            self.assertTrue((root/'complete-reference-proof/reference-coverage.json').is_file())
        finally:fixture.tearDown()

    def test_all_candidate_tags_are_checked_before_verification_or_output_creation(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);output=root/'candidate'
            (root/'docs/releases').mkdir(parents=True)
            (root/'docs/releases/0.1.0.md').write_text('# 0.1.0\n'+''.join('## '+heading+'\nReviewed fixture.\n' for heading in ['Changes','Upgrade','Migrations','Recovery','Known issues']))
            identity={'version':'0.1.0','revision':'a'*40,'official':True,'dirty':False}
            def inspect(command,**kwargs):return subprocess.CompletedProcess(command,0,stdout='sha256:'+'c'*64 if command[-1]=='reference=ratefreak-caddy:0.1.0' else '')
            from runner_storage import CapacityPolicy
            profile=root/'profile.json';profile.write_text(json.dumps({'format':1,'measurement':{'revision':'a'*40,'method':'controlled fixture','measured_at':'2026-11-30'},'candidate_bytes':100,'source_bytes':100,'baseline_bytes':100,'build_workspace_bytes':100}))
            capacity=CapacityPolicy(profile,root/'capacity.json')
            with patch.object(prepare,'read_identity',return_value=identity),patch.object(prepare.subprocess,'run',side_effect=inspect),patch.object(prepare,'run',side_effect=AssertionError('Verification ran before all immutable tags were checked')):
                with self.assertRaisesRegex(ValueError,'existing immutable'):prepare.prepare(root,'v0.1.0',output,capacity=capacity,builder='ratefreak-release-123-1-abcdef123456')
            self.assertFalse(output.exists())

    def test_daemon_or_permission_error_cannot_claim_an_unused_candidate_tag(self):
        from unittest.mock import patch
        failure=subprocess.CompletedProcess(['docker'],1,stdout='',stderr='permission denied')
        with patch.object(prepare.subprocess,'run',return_value=failure):
            with self.assertRaisesRegex(ValueError,'verify'):prepare.require_unused_image_tag('ratefreak-api:0.1.0')

    def test_baseline_selection_retains_published_version_revision_and_five_ids(self):
        from unittest.mock import patch
        manifest={'version':'0.1.0','revision':'a'*40,'images':{name:{'id':'sha256:'+str(i)*64} for i,name in enumerate(['api','web','tools'])},'reference_images':{name:{'id':'sha256:'+str(i)*64} for i,name in enumerate(['postgres','caddy'],3)}}
        with patch.object(prepare,'validate_bundle',return_value=manifest),patch.object(prepare,'load_bundle'):
            result=prepare.baseline_selection(Path('.'),{'version':'0.1.2'},Path('baseline'))
        self.assertEqual(result,{'version':'0.1.0','revision':'a'*40,'images':{'api':'sha256:'+'0'*64,'web':'sha256:'+'1'*64,'tools':'sha256:'+'2'*64},'reference_images':{'postgres':'sha256:'+'3'*64,'caddy':'sha256:'+'4'*64}})

    def test_snapshot_collision_preserves_original_and_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'source').write_text('snapshot');(root/'destination').write_text('conflict')
            with self.assertRaises(ValueError):prepare.copy_snapshot(root/'source',root/'destination')
            self.assertEqual((root/'destination').read_text(),'conflict')

    def test_format_two_finalization_has_full_sources_downloads_and_baseline_references(self):
        from unittest.mock import patch
        from source_delivery_fixture import DeliveryFixture
        from distribution import validate_publication
        f=DeliveryFixture()
        try:
            root=f.root;manifest=f.manifest;manifest['stage']='review'
            for name in ['sources-manifest.json','acceptance.tar.gz','fresh-acceptance.tar.gz','baseline-images.json','baseline-reference-images.json','baseline-identity.json']:manifest['files'].pop(name)
            (root/'release-manifest.json').unlink();(root/'candidate-manifest.json').write_text(json.dumps(manifest))
            images=f.index['images'];refs=f.index['reference_images']
            baseline={'version':'0.1.0','revision':'b'*40,'images':{k:'sha256:'+'f'*64 for k in images},'reference_images':{'postgres':'sha256:'+'e'*64,'caddy':'sha256:'+'d'*64}}
            def inspected(command,**kwargs):
                name=command[-1].split(':')[0].removeprefix('ratefreak-')
                return subprocess.CompletedProcess(command,0,stdout=json.dumps([{'Id':(images|refs)[name],'Os':'linux','Architecture':'amd64','Config':{'Labels':{'org.opencontainers.image.version':'0.1.0','org.opencontainers.image.revision':'a'*40}}}]))
            def materials(directory,actual,output,inventory,reference_inventory):
                output.mkdir()
                for name,data in f.materials.items():
                    if name not in ['source-inventory.json','reference-inventory.json']:(output/name).write_bytes(data)
            def execute(command,cwd=None,output=None):
                if command[:3]==['docker','image','load']:return ''
                target=Path(command[command.index('--report-directory')+1]);target.mkdir()
                upgrade='--baseline-images-json' in command
                receipt={'candidateImages':images,'baselineImages':baseline['images'] if upgrade else None,'freshInstall':not upgrade,'upgrade':upgrade,'referenceImages':refs,**{key:True for key in ['https','dataPreserved','disabledUpdateChecks','ordinaryDenied','logoutDenied']}}
                if upgrade:
                    self.assertIn('--baseline-reference-images-json',command);self.assertIn('--baseline-identity-json',command)
                    receipt.update(baselineVersion=baseline['version'],baselineRevision=baseline['revision'],baselineReferenceImages=baseline['reference_images'],upgradePreservation={'original_column_rows_preserved':True,'originalArtworkAndKeysPreserved':True})
                (target/'acceptance.json').write_text(json.dumps(receipt));return ''
            with patch.object(prepare.subprocess,'run',side_effect=inspected),patch.object(prepare,'run',side_effect=execute),patch.object(prepare,'baseline_selection',return_value=baseline),patch.object(prepare,'source_evidence',side_effect=materials):
                rename=Path.rename
                def interrupted(path,target):
                    if path.name.startswith('.finalization-'):raise OSError('simulated interruption')
                    return rename(path,target)
                with patch.object(Path,'rename',interrupted),self.assertRaises(OSError):
                    prepare.resume_candidate(root,{'version':'0.1.0','revision':'a'*40},root/'inputs',root/'baseline')
                self.assertTrue((root/'downloads').exists());self.assertFalse((root/'release').exists())
                stale=root/'.finalization-stale';stale.mkdir()
                (stale/'release-manifest.json').write_text(json.dumps({'version':'other','revision':'c'*40}))
                with patch.object(prepare,'run',side_effect=AssertionError('Recovery reran acceptance')):
                    result=prepare.resume_candidate(root,{'version':'0.1.0','revision':'a'*40},root/'inputs',root/'baseline')
            self.assertEqual(result['format'],2);self.assertNotIn('sources.tar.gz',result['files'])
            self.assertTrue((root/'downloads/publication-files.json').is_file())
            validate_publication(root/'release',root/'downloads')
            with self.assertRaises(FileExistsError):prepare.resume_candidate(root,{'version':'0.1.0','revision':'a'*40},root/'inputs')
        finally:f.cleanup()

    def test_baseline_bundle_sources_are_required_for_format_one_but_not_format_two(self):
        from unittest.mock import patch
        from source_delivery_fixture import DeliveryFixture,tar_bytes
        f=DeliveryFixture()
        try:
            (f.root/'dependency-sources-001.tar.gz').unlink()
            with patch.object(prepare,'load_bundle'):
                self.assertEqual(prepare.baseline_selection(Path('.'),{'version':'0.1.2'},f.root)['reference_images'],f.index['reference_images'])
            f.manifest['format']=1
            f.artifact('sources.tar.gz',tar_bytes({'sources/'+name:data for name,data in f.materials.items()}));f.save()
            with patch.object(prepare,'load_bundle'):
                self.assertEqual(prepare.baseline_selection(Path('.'),{'version':'0.1.2'},f.root)['version'],'0.1.0')
            (f.root/'sources.tar.gz').unlink()
            with self.assertRaises(ValueError):prepare.baseline_selection(Path('.'),{'version':'0.1.2'},f.root)
        finally:f.cleanup()

    def test_wrong_predecessor_version_is_rejected_before_loading(self):
        from unittest.mock import patch
        with patch.object(prepare,'validate_bundle',return_value={'version':'0.0.9'}),patch.object(prepare,'load_bundle',side_effect=AssertionError('Loaded wrong predecessor')):
            with self.assertRaises(ValueError):prepare.baseline_selection(Path('.'),{'version':'0.1.1'},Path('baseline'))

    def test_initial_predecessor_is_exact_published_manifest_not_version_label(self):
        from source_delivery_fixture import DeliveryFixture
        from unittest.mock import patch
        f=DeliveryFixture()
        try:
            with patch.object(prepare,'load_bundle',side_effect=AssertionError('Loaded unofficial baseline')):
                with self.assertRaises(ValueError):prepare.baseline_selection(Path('.'),{'version':'0.1.1'},f.root)
        finally:f.cleanup()

    def test_format_one_reference_candidate_retains_explicit_historical_acceptance_scope(self):
        from source_delivery_fixture import DeliveryFixture,tar_bytes,unpack
        from unittest.mock import patch
        f=DeliveryFixture()
        try:
            root=f.root;f.manifest['format']=1;f.manifest['stage']='review'
            for name in ['sources-manifest.json','acceptance.tar.gz','fresh-acceptance.tar.gz','baseline-images.json','baseline-reference-images.json','baseline-identity.json']:f.manifest['files'].pop(name)
            (root/'release-manifest.json').unlink();(root/'candidate-manifest.json').write_text(json.dumps(f.manifest))
            f.artifact('sources.tar.gz',tar_bytes({'sources/'+k:v for k,v in f.materials.items()}))
            images=f.index['images'];refs=f.index['reference_images']
            def execute(command,cwd=None,output=None):
                target=Path(command[command.index('--report-directory')+1]);target.mkdir()
                upgrade='--baseline-images-json' in command
                if upgrade:self.assertIn('--legacy-three-image-baseline',command)
                receipt={'candidateImages':images,'referenceImages':refs,'freshInstall':not upgrade,'baselineImages':{k:'sha256:'+'f'*64 for k in images},**{k:True for k in ['https','upgrade','dataPreserved','disabledUpdateChecks','ordinaryDenied','logoutDenied']}}
                (target/'acceptance.json').write_text(json.dumps(receipt));return ''
            def materials(directory,actual,output,inventory,reference_inventory):
                output.mkdir()
                for name,data in f.materials.items():(output/name).write_bytes(data)
            with patch.object(prepare,'load_bundle'),patch.object(prepare,'baseline_images',return_value={k:'sha256:'+'f'*64 for k in images}),patch.object(prepare,'source_evidence',side_effect=materials),patch.object(prepare,'run',side_effect=execute):
                self.assertEqual(prepare.resume_candidate(root,{'version':'0.1.0','revision':'a'*40},root/'materials')['format'],1)
        finally:f.cleanup()

class HostedPreparationTests(unittest.TestCase):
    def test_missing_measured_budget_blocks_before_docker_or_verification(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary,patch.dict(prepare.os.environ,{'GITHUB_ACTIONS':'true'}),patch.object(prepare,'read_identity',return_value={'version':'0.1.2','revision':'a'*40}),patch.object(prepare,'run') as command,patch.object(prepare,'require_unused_image_tag') as tags:
            with self.assertRaisesRegex(ValueError,'capacity'):
                prepare.prepare(Path(temporary),'v0.1.2',Path(temporary)/'candidate')
            command.assert_not_called();tags.assert_not_called()

    def test_build_uses_explicit_disposable_builder_without_persistent_cache(self):
        self.assertTrue(hasattr(prepare,'build_command'),'builder command policy missing')
        command=prepare.build_command(Path('/source'),'api','ratefreak-api:0.1.2',{'version':'0.1.2','revision':'a'*40},'ratefreak-release-123-1-abcdef123456')
        self.assertEqual(command[:3],['docker','buildx','build'])
        self.assertEqual(command[command.index('--builder')+1],'ratefreak-release-123-1-abcdef123456')
        self.assertIn('--load',command);self.assertIn('--no-cache',command)
        self.assertNotIn('--cache-to',command);self.assertNotIn('--cache-from',command)

    def test_capacity_is_checked_before_finalization_reads_or_loads_candidate(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary)
            class RejectCapacity:
                def check(self,phase,path):
                    if phase!='finalization':raise AssertionError(phase)
                    raise ValueError('capacity shortfall')
            with self.assertRaisesRegex(ValueError,'capacity shortfall'):
                prepare.resume_candidate(root,{},root/'sources',capacity=RejectCapacity())
