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

    def test_reference_source_review_is_required_when_reference_inventory_is_supplied(self):
        from unittest.mock import patch
        import importlib.util
        spec=importlib.util.spec_from_file_location('reference_bundle_fixture',Path(__file__).with_name('retained_fixture.py'))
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


    def test_snapshot_collision_preserves_original_and_fails(self):
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);(root/'source').write_text('snapshot');(root/'destination').write_text('conflict')
            with self.assertRaises(ValueError):prepare.copy_snapshot(root/'source',root/'destination')
            self.assertEqual((root/'destination').read_text(),'conflict')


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
