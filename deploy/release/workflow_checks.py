"""Conservative workflow guardrails plus safe tag-to-commit resolution."""
from pathlib import Path
import argparse
import os
import re
from versioning import validate_version,git

RECEIPT_UPLOAD_STEP = '      - name: Retain bounded producer receipt\n        uses: actions/upload-artifact@cf430e030ddbb5b0abf93d22962f4752f3646cd9 # v7\n        with:\n          name: delivery-receipt-${{ github.run_id }}-${{ github.run_attempt }}\n          path: ${{ runner.temp }}/ratefreak-delivery/producer-receipt.json\n          if-no-files-found: error\n          retention-days: 14\n          overwrite: false\n'


def _permission_entries(text):
    level=None;job=None;in_jobs=False
    for line in text.splitlines():
        stripped=line.strip()
        if not stripped or stripped.startswith('#'):continue
        indent=len(line)-len(line.lstrip())
        if line=='jobs:':in_jobs=True
        match=re.fullmatch(r'  ([a-z][a-z0-9_-]*):',line)
        if in_jobs and match:job=match[1]
        if level is not None:
            if indent<=level:level=None
            else:
                item=re.fullmatch(r'([a-z][a-z-]*):\s*(none|read|write)(?:\s+#.*)?',stripped)
                if not item:raise ValueError('Permissions require explicit literal block values; no YAML aliases or tags.')
                yield job if level>0 else None,item[1],item[2]
                continue
        if re.search(r'\bpermissions:',line):
            if not re.fullmatch(r'permissions:(?:\s+#.*)?',stripped):raise ValueError('Permissions require explicit block syntax.')
            level=indent


def _check_registry_permissions(text):
    if any(value in text for value in ('persist-credentials: true','pull_request:', 'push:', 'workflow_call:', 'secrets: inherit')):
        raise ValueError('Registry workflow must use only trusted manual dispatch and isolated checkout.')
    if 'workflow_dispatch:' not in text or 'ref: ${{ github.workflow_sha }}' not in text or 'cancel-in-progress: false' not in text:
        raise ValueError('Registry workflow requires trusted workflow revision and serialized writes.')
    if re.search(r'(?:permissions:|runs-on:)\s*[\[{&*]',text):raise ValueError('Registry permissions/runners must use explicit block syntax.')
    job=None;in_jobs=False;permission_level=None;guards=set();uploads={'stage':0,'sources':0,'publish':0}
    for line in text.splitlines():
        if line=='jobs:':in_jobs=True;continue
        match=re.fullmatch(r'  ([a-z][a-z0-9_-]*):',line)
        if in_jobs and match:
            job=match[1]
            if job not in {'stage','sources','publish','anonymous'}:raise ValueError('Unknown registry workflow job.')
        if re.search(r'\bpermissions:',line):permission_level=len(line)-len(line.lstrip());continue
        if re.search(r':\s*write\b',line):
            allowed=(line.strip()=='packages: write' and job in {'stage','sources','publish'}
                     or line.strip()=='contents: write' and job=='sources')
            if not allowed or permission_level!=4 or len(line)-len(line.lstrip())!=6:
                raise ValueError('Only isolated producer jobs may write packages; only sources may upload draft assets.')
        if 'uses: actions/upload-artifact@' in line:
            if job not in uploads:raise ValueError('Only the producer jobs may retain bounded receipts.')
            uploads[job]+=1
        if line.startswith('    if:') and job in {'stage','sources','publish'}:
            guards.add(job)
            operation={'stage':'stage','sources':'sources','publish':'publish-online'}[job]
            if "inputs.operation == '"+operation+"'" not in line:
                raise ValueError('Producer permissions require an exact operation guard.')
            for required in ("github.repository == 'RogelioRomo/ratefreak'", "vars.RATEFREAK_FREE_DELIVERY_VERIFIED_UNTIL != ''", "github.ref == 'refs/heads/main'", "github.actor == 'RogelioRomo'", "github.triggering_actor == 'RogelioRomo'", "github.event.repository.visibility == 'public'"):
                if required not in line:raise ValueError('Registry write job lacks owner/public/main admission guard.')

    if guards!={'stage','sources','publish'}:raise ValueError('All registry write jobs require job-level admission guards.')
    if uploads!={'stage':1,'sources':1,'publish':1} or text.count(RECEIPT_UPLOAD_STEP)!=3:raise ValueError('Only one exact bounded producer receipt upload per write job is allowed.')

def _check_acceptance_permissions(text):
    if ('workflow_dispatch:' not in text or 'ref: ${{ github.workflow_sha }}' not in text
            or 'cancel-in-progress: false' not in text or 'needs: draft-sources' not in text
            or any(value in text for value in ('persist-credentials: true','pull_request:', 'push:', 'workflow_call:', 'secrets: inherit'))):
        raise ValueError('Draft acceptance requires trusted serialized owner dispatch and isolated checkout.')
    required=("github.repository == 'RogelioRomo/ratefreak'", "github.event.repository.visibility == 'public'",
              "github.ref == 'refs/heads/main'", "github.actor == 'RogelioRomo'",
              "github.triggering_actor == 'RogelioRomo'", "vars.RATEFREAK_FREE_DELIVERY_VERIFIED_UNTIL != ''")
    guard='    if: ${{ '+' && '.join(required)+' }}'
    job=None;in_jobs=False;guards=set();commands=[]
    for line in text.splitlines():
        if line=='jobs:':in_jobs=True;continue
        match=re.fullmatch(r'  ([a-z][a-z0-9_-]*):',line)
        if in_jobs and match:
            job=match[1]
            if job not in {'draft-sources','acceptance'}:raise ValueError('Unknown acceptance job.')
        if line.startswith('    if:'):
            if line!=guard:raise ValueError('Acceptance job lacks exact owner/public/main guard.')
            guards.add(job)
        if job=='draft-sources' and re.search(r'\brun:',line):commands.append(line.strip())
    expected={'run: python3 deploy/release/live_acceptance.py '+operation for operation in ('guard','sources','summary')}
    if guards!={'draft-sources','acceptance'} or set(commands)!=expected or len(commands)!=len(expected):
        raise ValueError('Draft visibility job must perform only the guarded source read operation.')


def check(path, *, policy=None):
    text=path.read_text()
    if path.name in {'release-candidate.yml','release-registry.yml','release-measurement.yml','release-acceptance.yml','release-public-downloads.yml'}:
        if re.search(r'runs-on:\s*(?!ubuntu-24\.04\s*$)\S+',text,re.M):raise ValueError('Release jobs require the standard free Ubuntu runner.')
        storage_text=text.replace(RECEIPT_UPLOAD_STEP,'') if policy=='registry' and path.name=='release-registry.yml' else text
        if any(value in storage_text for value in ('actions/cache@','actions/upload-artifact@','--cache-to','--cache-from','docker system prune','docker builder prune','docker buildx prune')):
            raise ValueError('Release workflow forbids paid artifact staging, persistent caches and global cleanup.')
    if path.name=='release-candidate.yml' and 'if: ${{ false }}' not in text:
        raise ValueError('Legacy Actions-artifact candidate delivery is disabled; use approved GHCR staging.')
    if path.name in {'release-measurement.yml','release-public-downloads.yml'}:
        guard=next((line for line in text.splitlines() if line.startswith('    if:')), '')
        for required in ("github.repository == 'RogelioRomo/ratefreak'", "vars.RATEFREAK_FREE_DELIVERY_VERIFIED_UNTIL != ''", "github.ref == 'refs/heads/main'", "github.actor == 'RogelioRomo'", "github.triggering_actor == 'RogelioRomo'", "github.event.repository.visibility == 'public'"):
            if required not in guard:raise ValueError('Measurement job lacks owner/public/main admission guard.')
        if 'workflow_dispatch:' not in text or 'ref: ${{ github.workflow_sha }}' not in text or any(value in text for value in ('persist-credentials: true','pull_request:', 'push:', 'workflow_call:')):
            raise ValueError('Measurement requires trusted manual dispatch and isolated checkout.')
    for job,scope,value in _permission_entries(text):
        if value=='write' and not (policy=='registry' and (scope=='packages' and job in {'stage','sources','publish'} or scope=='contents' and job=='sources')
                                   or policy=='acceptance' and scope=='contents' and job=='draft-sources'):raise ValueError('Write permission is outside the isolated registry jobs.')
    for forbidden in ['pull_request_target','write-all','gh release create','docker push','git push']:
        if forbidden in text:raise ValueError('Workflow contains forbidden write/publication behavior.')
    if policy is not None:
        expected_file={'registry':'release-registry.yml','acceptance':'release-acceptance.yml'}.get(policy)
        if expected_file is None or tuple(path.parts[-3:])!=('.github','workflows',expected_file):
            raise ValueError('Write policy applies only to its named workflow.')
        if policy=='registry':_check_registry_permissions(text)
        else:_check_acceptance_permissions(text)
    elif re.search(r'\b(?:contents|packages|actions|id-token)\s*:\s*write\b',text):raise ValueError('Workflow must be read-only.')
    for line in text.splitlines():
        if re.search(r'\buses:',line) and not re.search(r'uses:\s+[\w.-]+/[\w./-]+@[a-f0-9]{40}(?:\s|$)',line):raise ValueError('Action must be pinned to a reviewed full SHA.')
        if re.search(r'\brun:',line) and '${{' in line:raise ValueError('Never interpolate expressions in shell commands.')
    if '${{ inputs.tag }}' in text and not re.search(r'^\s+CANDIDATE_TAG:\s*\$\{\{ inputs.tag \}\}',text,re.M):raise ValueError('Pass the tag through an environment boundary.')

def check_all(root):
    for file in sorted((root/'.github/workflows').iterdir()):
        if file.is_file() and file.suffix in {'.yml','.yaml'}:check(file,policy={'release-registry.yml':'registry','release-acceptance.yml':'acceptance'}.get(file.name))

def validate_artifact_metadata(artifact,run,kind,repository):
    expected_name='candidate-review-' if kind=='candidate' else 'release-source-materials' if kind=='sources' else 'published-release-'
    name=artifact.get('name','')
    if (not name.startswith(expected_name) if kind!='sources' else name!=expected_name) or artifact.get('expired'):
        raise ValueError('Unexpected or expired review artifact.')
    expected_paths={'.github/workflows/release-candidate.yml'} if kind=='candidate' else {'.github/workflows/release-source-materials.yml'} if kind=='sources' else {'.github/workflows/published-release-evidence.yml'}
    if run.get('path') not in expected_paths or run.get('event')!='workflow_dispatch' or run.get('status')!='completed' or run.get('head_branch')!='main' or run.get('head_repository',{}).get('full_name','').lower()!=repository.lower():
        raise ValueError('Artifact was not produced by the expected completed main-branch workflow in this repository.')
    if artifact.get('workflow_run',{}).get('id')!=run.get('id'):raise ValueError('Artifact run identity mismatch.')
    return {'artifact_id':str(artifact['id']),'run_id':str(run['id'])}

def validate_artifact():
    import json,urllib.request
    artifact_id=os.environ['REVIEW_ARTIFACT_ID'];repository=os.environ['GITHUB_REPOSITORY'];kind=os.environ['REVIEW_ARTIFACT_KIND']
    if not re.fullmatch('[1-9][0-9]*',artifact_id) or not re.fullmatch('[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',repository) or kind not in {'candidate','sources','baseline'}:raise ValueError('Invalid artifact selection.')
    def fetch(path):
        request=urllib.request.Request('https://api.github.com/repos/'+repository+path,headers={'Authorization':'Bearer '+os.environ['GITHUB_TOKEN'],'User-Agent':'RateFreak-release-preparation','Accept':'application/vnd.github+json'})
        with urllib.request.urlopen(request,timeout=15) as response:
            data=response.read(1024*1024+1)
            if len(data)>1024*1024:raise ValueError('Oversized artifact metadata.')
            return json.loads(data)
    artifact=fetch('/actions/artifacts/'+artifact_id)
    run=fetch('/actions/runs/'+str(artifact['workflow_run']['id']))
    values=validate_artifact_metadata(artifact,run,kind,repository)
    with open(os.environ['GITHUB_OUTPUT'],'a') as output:
        for key,value in values.items():output.write(key+'='+value+'\n')

def validate_registry_dispatch(context, repository, owner, run, main_revision, *, today=None, workflow_path='.github/workflows/release-registry.yml'):
    """Authenticate owner-only manual dispatch/rerun against live GitHub metadata."""
    from datetime import date
    if workflow_path not in {'.github/workflows/release-registry.yml','.github/workflows/release-measurement.yml','.github/workflows/release-acceptance.yml','.github/workflows/release-public-downloads.yml'}:
        raise ValueError('Unexpected delivery workflow.')
    if (repository.get('full_name')!='RogelioRomo/ratefreak' or repository.get('visibility')!='public'
            or repository.get('default_branch') not in {'main','develop'} or owner.get('login')!='RogelioRomo'
            or context.get('repository')!=repository['full_name']
            or context.get('repository_id')!=str(repository.get('id'))
            or context.get('actor')!='RogelioRomo' or context.get('triggering_actor')!='RogelioRomo'
            or context.get('actor_id')!=str(owner.get('id'))
            or run.get('actor',{}).get('id')!=owner.get('id')
            or run.get('triggering_actor',{}).get('id')!=owner.get('id')
            or run.get('repository',{}).get('id')!=repository.get('id')
            or run.get('head_repository',{}).get('id')!=repository.get('id')
            or context.get('event_name')!='workflow_dispatch' or run.get('event')!='workflow_dispatch'
            or context.get('ref')!='refs/heads/main' or run.get('head_branch')!='main'
            or run.get('path')!=workflow_path
            or context.get('workflow_ref')!='RogelioRomo/ratefreak/'+workflow_path+'@refs/heads/main'
            or context.get('sha')!=main_revision or context.get('workflow_sha')!=main_revision or run.get('head_sha')!=main_revision
            or not isinstance(main_revision,str) or not re.fullmatch('[a-f0-9]{40}',main_revision)
            or context.get('run_id')!=str(run.get('id')) or context.get('run_attempt')!=str(run.get('run_attempt'))):
        raise ValueError('Registry delivery requires owner dispatch/rerun of the current trusted public main workflow.')
    try:
        current=date.fromisoformat(today) if today else date.today()
        until=date.fromisoformat(context.get('billing_verified_until',''))
    except (ValueError,TypeError) as error:raise ValueError('A recent free-delivery billing verification is required.') from error
    if not 0 <= (until-current).days <= 7:raise ValueError('Free-delivery billing verification is expired or exceeds seven days.')
    return {key:context[key] for key in ('actor','triggering_actor','actor_id','repository','repository_id','run_id','run_attempt','workflow_sha')}


class PendingStagedRun(ValueError):
    """The authenticated current publication has not become live in the API yet."""


def validate_staged_run(proof, run, repository, owner, *, current_run=None):
    from staging import validate_provenance
    validate_provenance(proof)
    same_live_run = (isinstance(current_run,dict) and proof['kind']=='publication'
                    and proof['run_id']==current_run.get('run_id') and proof['run_attempt']==current_run.get('run_attempt')
                    and proof['workflow_revision']==current_run.get('workflow_sha'))
    if (proof['repository_id']!=str(repository.get('id')) or proof['repository']!=repository.get('full_name')
            or proof['actor_id']!=str(owner.get('id')) or owner.get('login')!='RogelioRomo'
            or proof['run_id']!=str(run.get('id')) or proof['run_attempt']!=str(run.get('run_attempt'))
            or proof['workflow_revision']!=run.get('head_sha') or run.get('path')!='.github/workflows/release-registry.yml'
            or run.get('event')!='workflow_dispatch' or run.get('head_branch')!='main'
            or run.get('repository',{}).get('id')!=repository.get('id') or run.get('head_repository',{}).get('id')!=repository.get('id')
            or run.get('actor',{}).get('id')!=owner.get('id') or run.get('triggering_actor',{}).get('id')!=owner.get('id')):
        raise ValueError('Staged content does not match a successful trusted owner workflow attempt.')
    if same_live_run and run.get('status')=='queued' and run.get('conclusion') is None:
        raise PendingStagedRun('Current publication attempt still reports queued; fresh metadata is required.')
    if not (same_live_run and run.get('status')=='in_progress' and run.get('conclusion') is None
            or run.get('status')=='completed' and run.get('conclusion')=='success'):
        raise ValueError('Staged workflow attempt is not successful or live: status='+str(run.get('status'))+', conclusion='+str(run.get('conclusion')))
    return proof


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['check','resolve','validate-artifact']);args=parser.parse_args()
    root=Path(__file__).resolve().parents[2]
    if args.command=='check':
        check_all(root)
    elif args.command=='validate-artifact':validate_artifact()
    else:
        tag=os.environ['CANDIDATE_TAG']
        if not tag.startswith('v'):raise ValueError('Expected version tag.')
        validate_version(tag[1:]);revision=git(root,'rev-parse','--verify','refs/tags/'+tag+'^{commit}')
        if not re.fullmatch('[a-f0-9]{40}',revision):raise ValueError('Invalid source commit.')
        with open(os.environ['GITHUB_OUTPUT'],'a') as output:output.write('revision='+revision+'\n')
