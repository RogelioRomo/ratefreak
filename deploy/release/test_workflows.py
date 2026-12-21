from pathlib import Path
import re
import tempfile
import unittest
import workflow_checks
class WorkflowTests(unittest.TestCase):
    def test_rejects_mutable_actions_and_write_or_publish_permissions(self):
        with tempfile.TemporaryDirectory() as temp:
            p=Path(temp)/'bad.yml'
            for content in ['permissions: write-all\n','steps:\n  - uses: actions/checkout@v7\n','on: pull_request_target\n','run: gh release create\n','permissions:\n  contents: write\n','run: echo "${{ inputs.tag }}"\n']:
                p.write_text(content)
                with self.subTest(content=content),self.assertRaises(ValueError):workflow_checks.check(p)
    def test_repository_workflows_are_read_only_and_pinned(self):
        root=Path(__file__).resolve().parents[2]
        for name in ['ci.yml']:workflow_checks.check(root/'.github/workflows'/name)
    def test_ci_preloads_the_exact_ryuk_reference_selected_by_testcontainers(self):
        root=Path(__file__).resolve().parents[2]
        for name in ('ci.yml', 'release-registry.yml'):
            with self.subTest(workflow=name):
                text=(root/'.github/workflows'/name).read_text()
                selected=re.search(r'^\s+TESTCONTAINERS_RYUK_CONTAINER_IMAGE:\s*(\S+)\s*$',text,re.MULTILINE)
                self.assertIsNotNone(selected,'A version tag alone does not satisfy Testcontainers\' built-in digest reference')
                reference=selected.group(1)
                self.assertRegex(reference,r'^mirror\.gcr\.io/testcontainers/ryuk@sha256:[a-f0-9]{64}$')
                pulls=re.findall(r'^\s+docker pull (\S+)\s*$',text,re.MULTILINE)
                self.assertIn(reference,pulls,'The exact selected Ryuk digest must be preloaded')
    def test_artifact_provenance_rejects_fork_or_wrong_workflow_or_ref(self):
        artifact={'id':10,'name':'candidate-review-3-1','expired':False,'workflow_run':{'id':3}}
        run={'id':3,'path':'.github/workflows/release-candidate.yml','event':'workflow_dispatch','status':'completed','head_branch':'main','head_repository':{'full_name':'owner/repo'}}
        self.assertEqual(workflow_checks.validate_artifact_metadata(artifact,run,'candidate','owner/repo')['artifact_id'],'10')
        for key,value in [('head_branch','untrusted'),('path','.github/workflows/other.yml'),('head_repository',{'full_name':'fork/repo'})]:
            with self.subTest(key=key),self.assertRaises(ValueError):workflow_checks.validate_artifact_metadata(artifact,{**run,key:value},'candidate','owner/repo')

class FreeCandidateWorkflowTests(unittest.TestCase):
    def test_paid_runners_persistent_caches_and_large_artifact_uploads_are_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'release-candidate.yml'
            for content in ['jobs:\n  prepare:\n    runs-on: self-hosted\n','jobs:\n  prepare:\n    runs-on: ubuntu-24.04-16core\n','run: docker buildx build --cache-to type=gha .\n','run: docker system prune --all\n','- uses: actions/cache@'+'a'*40+'\n','- uses: actions/upload-artifact@'+'a'*40+'\n']:
                path.write_text(content)
                with self.subTest(content=content),self.assertRaises(ValueError):workflow_checks.check(path)


class RegistryTrustTests(unittest.TestCase):
    def setUp(self):
        self.context={'actor':'RogelioRomo','triggering_actor':'RogelioRomo','actor_id':'7','repository':'RogelioRomo/ratefreak','repository_id':'42','event_name':'workflow_dispatch','ref':'refs/heads/main','sha':'a'*40,'workflow_sha':'a'*40,'workflow_ref':'RogelioRomo/ratefreak/.github/workflows/release-registry.yml@refs/heads/main','run_id':'123','run_attempt':'1','billing_verified_until':'2026-12-01'}
        self.repository={'id':42,'full_name':'RogelioRomo/ratefreak','visibility':'public','default_branch':'main'}
        self.owner={'id':7,'login':'RogelioRomo'}
        self.run={'id':123,'run_attempt':1,'path':'.github/workflows/release-registry.yml','event':'workflow_dispatch','head_branch':'main','head_sha':'a'*40,'status':'completed','conclusion':'success','repository':self.repository,'head_repository':self.repository,'actor':self.owner,'triggering_actor':self.owner}

    def validate(self,**changes):
        self.assertTrue(hasattr(workflow_checks,'validate_registry_dispatch'),'owner dispatch gate missing')
        return workflow_checks.validate_registry_dispatch({**self.context,**changes},self.repository,self.owner,self.run,'a'*40,today='2026-11-30')

    def test_owner_dispatch_binds_repository_ids_and_main_workflow_revision(self):
        self.assertEqual(self.validate()['actor_id'],'7')

    def test_develop_default_keeps_release_dispatch_bound_to_main(self):
        self.repository['default_branch']='develop'
        self.assertEqual(self.validate()['actor_id'],'7')
        with self.assertRaises(ValueError):
            self.validate(ref='refs/heads/develop')
        self.run['head_branch']='develop'
        with self.assertRaises(ValueError):
            self.validate()

    def test_unexpected_default_branch_is_rejected(self):
        self.repository['default_branch']='untrusted'
        with self.assertRaises(ValueError):
            self.validate()

    def test_actor_trigger_ref_repository_and_workflow_substitution_are_rejected(self):
        for changes in [{'actor':'other'},{'triggering_actor':'other'},{'actor_id':'8'},{'repository_id':'43'},{'ref':'refs/tags/v0.1.2'},{'workflow_sha':'b'*40},{'workflow_ref':'other/repo/file@refs/heads/main'},{'event_name':'push'},{'run_id':'124'},{'run_attempt':'2'}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError):self.validate(**changes)

    def test_free_attestation_expiry_private_repo_and_nonowner_run_are_rejected(self):
        for until in ['2026-11-29','2027-12-01','invalid','']:
            with self.subTest(until=until),self.assertRaises(ValueError):self.validate(billing_verified_until=until)
        self.repository['visibility']='private'
        with self.assertRaises(ValueError):self.validate()
        self.repository['visibility']='public';self.run['triggering_actor']={'id':8,'login':'other'}
        with self.assertRaises(ValueError):self.validate()

    def test_staging_run_provenance_must_match_frozen_digest_metadata(self):
        self.assertTrue(hasattr(workflow_checks,'validate_staged_run'),'staging run provenance gate missing')
        proof={'repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','actor_id':'7','workflow_revision':'a'*40,'revision':'b'*40,'version':'0.1.2','kind':'qualified'}
        workflow_checks.validate_staged_run(proof,self.run,self.repository,self.owner)
        for key,value in [('run_id','124'),('run_attempt','2'),('repository_id','43'),('workflow_revision','c'*40),('actor_id','8')]:
            with self.subTest(key=key),self.assertRaises(ValueError):workflow_checks.validate_staged_run({**proof,key:value},self.run,self.repository,self.owner)
        self.run['conclusion']='failure'
        with self.assertRaises(ValueError):workflow_checks.validate_staged_run(proof,self.run,self.repository,self.owner)

    def test_live_publication_waits_only_for_the_exact_authenticated_attempt(self):
        proof={'repository':'RogelioRomo/ratefreak','repository_id':'42','run_id':'123','run_attempt':'1','actor_id':'7','workflow_revision':'a'*40,'revision':'b'*40,'version':'0.1.4','kind':'publication'}
        queued={**self.run,'status':'queued','conclusion':None}
        with self.assertRaises(workflow_checks.PendingStagedRun):
            workflow_checks.validate_staged_run(proof,queued,self.repository,self.owner,current_run=self.context)
        for changes in [{'run_attempt':2},{'head_sha':'c'*40},{'actor':{'id':8}},
                {'repository':{'id':43}},{'path':'other.yml'},
                {'status':'completed','conclusion':'failure'},
                {'status':'completed','conclusion':'cancelled'}]:
            with self.subTest(changes=changes),self.assertRaises(ValueError) as error:
                workflow_checks.validate_staged_run(proof,{**queued,**changes},self.repository,self.owner,current_run=self.context)
            self.assertNotIsInstance(error.exception,workflow_checks.PendingStagedRun)
        for context in [None,{**self.context,'run_attempt':'2'}, {**self.context,'workflow_sha':'c'*40}]:
            with self.subTest(context=context),self.assertRaises(ValueError) as error:
                workflow_checks.validate_staged_run(proof,queued,self.repository,self.owner,current_run=context)
            self.assertNotIsInstance(error.exception,workflow_checks.PendingStagedRun)
        for kind in ['candidate','sources']:
            with self.subTest(kind=kind),self.assertRaises(ValueError) as error:
                workflow_checks.validate_staged_run({**proof,'kind':kind},queued,self.repository,self.owner,current_run=self.context)
            self.assertNotIsInstance(error.exception,workflow_checks.PendingStagedRun)

class RegistryWorkflowPolicyTests(unittest.TestCase):
    def registry_file(self):return Path(__file__).resolve().parents[2]/'.github/workflows/release-registry.yml'

    def test_registry_writes_require_the_explicit_named_policy(self):
        path=self.registry_file();self.assertTrue(path.is_file(),'isolated registry workflow missing')
        with self.assertRaises(ValueError):workflow_checks.check(path)
        workflow_checks.check(path,policy='registry')

    def test_write_exception_cannot_escape_to_another_job_file_or_permission(self):
        path=self.registry_file();self.assertTrue(path.is_file(),'isolated registry workflow missing')
        text=path.read_text()
        with tempfile.TemporaryDirectory() as temporary:
            directory=Path(temporary)/'.github/workflows';directory.mkdir(parents=True)
            for name,body in [('other.yml',text),('release-registry.yml',text.replace('packages: write','contents: write')),('release-registry.yml',text.replace('  publish:\n','  other:\n')),('release-registry.yml',text.replace('runs-on: ubuntu-24.04','runs-on: self-hosted')),('release-registry.yml',text.replace('persist-credentials: false','persist-credentials: true'))]:
                changed=directory/name;changed.write_text(body)
                with self.subTest(name=name,body=body),self.assertRaises(ValueError):workflow_checks.check(changed,policy='registry')

class WorkflowCoverageTests(unittest.TestCase):
    def test_registry_policy_requires_both_job_level_admission_guards(self):
        original=Path(__file__).resolve().parents[2]/'.github/workflows/release-registry.yml'
        lines=original.read_text().splitlines(keepends=True)
        guards=[line for line in lines if line.startswith('    if:') and 'github.actor' in line]
        self.assertEqual(len(guards),3)
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'.github/workflows/release-registry.yml';path.parent.mkdir(parents=True)
            for guard in guards:
                path.write_text(original.read_text().replace(guard,''))
                with self.subTest(guard=guard),self.assertRaises(ValueError):workflow_checks.check(path,policy='registry')

    def test_workflow_discovery_also_checks_yaml_suffix(self):
        self.assertTrue(hasattr(workflow_checks,'check_all'),'workflow discovery must cover both supported suffixes')
        with tempfile.TemporaryDirectory() as temporary:
            root=Path(temporary);directory=root/'.github/workflows';directory.mkdir(parents=True)
            (directory/'extra.yaml').write_text('permissions:\n  contents: write\n')
            with self.assertRaises(ValueError):workflow_checks.check_all(root)

    def test_receipt_upload_cannot_expand_to_candidate_payload_or_long_retention(self):
        original=Path(__file__).resolve().parents[2]/'.github/workflows/release-registry.yml'
        text=original.read_text();self.assertEqual(text.count('/producer-receipt.json'),3,'all producer jobs must retain only the bounded receipt')
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'.github/workflows/release-registry.yml';path.parent.mkdir(parents=True)
            for replacement in [('/producer-receipt.json','/**'),('retention-days: 14','retention-days: 90'),('overwrite: false','overwrite: true')]:
                path.write_text(text.replace(*replacement))
                with self.subTest(replacement=replacement),self.assertRaises(ValueError):workflow_checks.check(path,policy='registry')

class PermissionEncodingTests(unittest.TestCase):
    def test_read_only_policy_rejects_every_write_key_and_yaml_encoding(self):
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'other.yml'
            for body in ['permissions:\n  statuses: write\n','permissions:\n  packages: &permission write\n','permissions: {packages: write}\n','permissions: *inherited\n']:
                path.write_text(body)
                with self.subTest(body=body),self.assertRaises(ValueError):workflow_checks.check(path)


class OnlineFirstWorkflowTests(unittest.TestCase):
    def test_online_only_dispatch_routes_to_publication_and_anonymous_validation(self):
        path=Path(__file__).resolve().parents[2]/'.github/workflows/release-registry.yml'
        text=path.read_text()
        self.assertIn('publish-online',text)
        self.assertIn('DELIVERY_OPERATION: ${{ inputs.operation }}',text)
        self.assertIn('anonymous-online',text)
        workflow_checks.check(path,policy='registry')


class SourceOperationPermissionTests(unittest.TestCase):
    def test_source_write_permission_requires_exact_source_operation_admission(self):
        original=Path(__file__).resolve().parents[2]/'.github/workflows/release-registry.yml'
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'.github/workflows/release-registry.yml';path.parent.mkdir(parents=True)
            path.write_text(original.read_text().replace("inputs.operation == 'sources'", "inputs.operation != 'publish-online'"))
            with self.assertRaises(ValueError):workflow_checks.check(path,policy='registry')

    def test_dispatch_has_no_offline_or_combined_operations(self):
        original=Path(__file__).resolve().parents[2]/'.github/workflows/release-registry.yml'
        text=original.read_text()
        self.assertIn('options: [stage, sources, publish-online]',text)
        for value in ('baseline_digest:','approved_inventory_sha256:','finalize','combined-downloads'):
            self.assertNotIn(value,text)

class DraftAcceptancePolicyTests(unittest.TestCase):
    def test_only_source_download_job_has_draft_visibility_permission(self):
        path=Path(__file__).resolve().parents[2]/'.github/workflows/release-acceptance.yml'
        text=path.read_text()
        self.assertIn('  draft-sources:',text)
        self.assertIn('run: python3 deploy/release/live_acceptance.py sources',text)
        workflow_checks.check(path,policy='acceptance')
        writes=[(job,scope) for job,scope,value in workflow_checks._permission_entries(text) if value=='write']
        self.assertEqual(writes,[('draft-sources','contents')])
        with self.assertRaises(ValueError):workflow_checks.check(path)

    def test_draft_visibility_cannot_escape_its_owner_guarded_read_operation(self):
        original=Path(__file__).resolve().parents[2]/'.github/workflows/release-acceptance.yml'
        with tempfile.TemporaryDirectory() as temporary:
            path=Path(temporary)/'.github/workflows/release-acceptance.yml';path.parent.mkdir(parents=True)
            text=original.read_text()
            for changed in [text.replace('live_acceptance.py sources','live_acceptance.py run'),
                            text.replace("github.actor == 'RogelioRomo'","github.actor != ''"),
                            text.replace('contents: write','packages: write')]:
                path.write_text(changed)
                with self.assertRaises(ValueError):workflow_checks.check(path,policy='acceptance')
