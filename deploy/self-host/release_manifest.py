"""Distinct review/final schemas and cross-artifact release evidence checks."""
import json
import re
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from pathlib import PurePosixPath
import tarfile

BASE_FILES={'api.tar.gz','web.tar.gz','tools.tar.gz','api-notices.tar.gz','web-notices.tar.gz','tools-notices.tar.gz','installation.tar.gz','RELEASE-NOTES.md','reports.tar.gz','built-images.json','source-inventory.json'}
FINAL_FILES={'sources.tar.gz','acceptance.tar.gz','fresh-acceptance.tar.gz','baseline-images.json'}
REFERENCE_FILES={'built-reference-images.json','reference-inventory.json','postgres-notices.tar.gz','caddy-notices.tar.gz'}

def archived_json(path,name):
    with tarfile.open(path) as archive:
        members=archive.getmembers();names=set()
        for member in members:
            part=PurePosixPath(member.name.rstrip('/'))
            if part.is_absolute() or '..' in part.parts or '\\' in member.name or member.name in names or not(member.isfile() or member.isdir()):raise ValueError('Unsafe evidence archive.')
            names.add(member.name)
        member=archive.getmember(name)
        if not member.isfile() or member.size>8*1024*1024:raise ValueError('Invalid evidence record.')
        return json.load(archive.extractfile(member))

def validate_reference_notices(path,role,inventory):
    archived=archived_json(path,role+'-notices/inventory.json')
    if archived!=inventory:
        raise ValueError('Reference notice inventory differs from shipped component evidence.')
    indexed=inventory.get('notice_files')
    if not isinstance(indexed,list) or not indexed:
        raise ValueError('Missing indexed original reference notice material.')
    expected={role+'-notices/inventory.json'}
    with tarfile.open(path) as archive:
        for row in indexed:
            if not isinstance(row,dict) or not isinstance(row.get('path'),str):
                raise ValueError('Invalid indexed reference notice.')
            name=row['path'];part=PurePosixPath(name)
            if (not name or part.is_absolute() or '..' in part.parts or '\\' in name
                    or str(part)!=name or name=='inventory.json'
                    or not isinstance(row.get('sha256'),str) or not re.fullmatch('[a-f0-9]{64}',row['sha256'])
                    or type(row.get('bytes')) is not int or not 0<=row['bytes']<=32*1024*1024):
                raise ValueError('Unsafe indexed reference notice identity.')
            full=role+'-notices/'+name
            if full in expected:raise ValueError('Duplicate indexed reference notice.')
            expected.add(full)
            try:member=archive.getmember(full)
            except KeyError as error:raise ValueError('Missing original reference notice member.') from error
            if (not member.isfile() or member.size!=row['bytes']
                    or hashlib.file_digest(archive.extractfile(member),'sha256').hexdigest()!=row['sha256']):
                raise ValueError('Original reference notice bytes differ from inventory.')
        if {m.name for m in archive.getmembers() if m.isfile()}!=expected:
            raise ValueError('Reference notice archive contains unindexed payload.')


def validate(manifest,root,manifest_name,read_json):
    return _validate_evidence(manifest,root,manifest_name,read_json)


def validate_online_evidence(manifest,root,read_json):
    """Share format-2 qualification checks without requiring runtime archives.

    The online validator separately verifies the byte-identical offline manifest,
    every retained evidence artifact and the frozen installation/tooling archive.
    Offline validation always retains the full archive and source checks.
    """
    if type(manifest.get('format')) is not int or manifest['format']!=2:
        raise ValueError('Online evidence requires format 2.')
    return _validate_evidence(manifest,root,'release-manifest.json',read_json)


def validate_execution_evidence(root, manifest, baseline, fresh, upgrade):
    from image_identity import verify_execution_record
    from release_metadata import read_manifest
    path=root/'execution-identities.json'
    records=read_manifest(path)
    if set(records)!={'format','candidate','baseline'} or type(records.get('format')) is not int or records['format']!=1:
        raise ValueError('Invalid release execution evidence.')
    candidate=verify_execution_record(records['candidate'],manifest)
    prior=verify_execution_record(records['baseline'],baseline)
    digest=hashlib.sha256(path.read_bytes()).hexdigest()
    def images(record,group):return {r:v['id'] for r,v in record[group].items()}
    for receipt in (fresh,upgrade):
        if (receipt.get('execution_identities_sha256')!=digest
                or receipt.get('observedCandidateImages')!=images(candidate,'images')
                or receipt.get('observedReferenceImages')!=images(candidate,'reference_images')):
            raise ValueError('Acceptance does not bind the exact candidate execution proof.')
    if (upgrade.get('observedBaselineImages')!=images(prior,'images')
            or upgrade.get('observedBaselineReferenceImages')!=images(prior,'reference_images')):
        raise ValueError('Acceptance does not bind the exact baseline execution proof.')


def _validate_evidence(manifest,root,manifest_name,read_json):
    expected='review' if manifest_name=='candidate-manifest.json' else 'verified'
    if manifest.get('stage')!=expected:raise ValueError('An incomplete review candidate is not an installable release.')
    final_files=FINAL_FILES if manifest['format']==1 else (FINAL_FILES-{'sources.tar.gz'})|{'sources-manifest.json','baseline-reference-images.json','baseline-identity.json'}
    required=BASE_FILES|(final_files if expected=='verified' else set())
    if expected=='verified' and ('execution-identities.json' in manifest['files'] or tuple(map(int,manifest['version'].split('-')[0].split('+')[0].split('.'))) >= (0,1,2)):
        required=required|{'execution-identities.json','delivery-tools.tar.gz','delivery-tools.json'}
    if not required<=set(manifest['files']):raise ValueError('Missing required installation, notes, notices, verification or source/acceptance artifacts.')
    if manifest['format']==2:
        allowed=required|REFERENCE_FILES|{row['file'] for row in [*manifest['images'].values(),*manifest['reference_images'].values()]}
        if set(manifest['files'])!=allowed:
            raise ValueError('Format 2 installation must contain exactly the required runtime/evidence closure.')
    if 'delivery-tools.json' in required:
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'release'))
        from delivery_tools import validate as validate_tools
        validate_tools(root,manifest)
    images={name:entry['id'] for name,entry in manifest['images'].items()}
    if read_json(root/'built-images.json')!=images:raise ValueError('Built image inventory differs from manifest.')
    inventory=read_json(root/'source-inventory.json')
    if set(inventory.get('images',{}))!=set(images) or any(inventory['images'][name].get('image_id')!=image for name,image in images.items()):raise ValueError('Source inventory differs from built images.')
    references={name:entry['id'] for name,entry in manifest.get('reference_images',{}).items()}
    reference_inventory=None
    if 'reference_images' in manifest:
        if set(references)!={'postgres','caddy'} or not REFERENCE_FILES<=set(manifest['files']):
            raise ValueError('Missing complete reference image inventory/notices.')
        if read_json(root/'built-reference-images.json')!=references:
            raise ValueError('Built reference image inventory differs from manifest.')
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'release'))
        from reference_sources import validate_inventory
        reference_inventory=read_json(root/'reference-inventory.json')
        validate_inventory(reference_inventory,references)
        for role in references:
            validate_reference_notices(root/(role+'-notices.tar.gz'),role,reference_inventory['images'][role])
    report=archived_json(root/'reports.tar.gz','reports/verification.json')
    identity=report.get('identity',{})
    required_checks={'restore','tools','web-install','UnitTests','ProviderContractTests','IntegrationTests','operator','release','compliance','web-lint','web-typecheck','web-test','web-build','api-publish','model'}
    if {check.get('check') for check in report.get('checks',[])}!=required_checks:raise ValueError('Missing required release verification checks.')
    if not report.get('complete') or identity.get('version')!=manifest['version'] or identity.get('revision')!=manifest['revision'] or not report.get('checks') or any(check.get('exitCode')!=0 for check in report['checks']):raise ValueError('Verification does not describe this candidate.')
    suites=report.get('tests',[])
    if {p.get('suite') for p in suites}!={'UnitTests','ProviderContractTests','IntegrationTests'} or any(p.get('total',0)<1 or p.get('executed')!=p['total'] or p.get('failed')!=0 or p.get('skipped')!=0 for p in suites):raise ValueError('Missing, failed or skipped backend verification.')
    with tarfile.open(root/'installation.tar.gz') as archive:
        for member in archive:
            path=PurePosixPath(member.name.rstrip('/'))
            if path.is_absolute() or '..' in path.parts or not(member.isfile() or member.isdir()):raise ValueError('Unsafe installation archive.')
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'release'))
    from source_inventory import validate_runtime_inventory
    runtime_evidence={}
    for name in images:
        notices=archived_json(root/(name+'-notices.tar.gz'),name+'-notices/manifest.json')
        if notices.get('notice_texts_complete') is not True:raise ValueError('Incomplete image notices.')
        runtime_evidence[name]=archived_json(root/(name+'-notices.tar.gz'),name+'-notices/runtime/evidence.json')
    validate_runtime_inventory(inventory,runtime_evidence)
    if expected=='verified':
        fresh=archived_json(root/'fresh-acceptance.tar.gz','fresh-acceptance/acceptance.json')
        if fresh.get('candidateImages')!=images or fresh.get('freshInstall') is not True or fresh.get('https') is not True:raise ValueError('Exact-candidate fresh installation acceptance is missing.')
        acceptance=archived_json(root/'acceptance.tar.gz','acceptance/acceptance.json')
        baseline=read_json(root/'baseline-images.json')
        if 'delivery-tools.json' in manifest['files']:
            tools=read_json(root/'delivery-tools.json')
            tooling={'maintainerRevision':tools['maintainer_revision'],'deliveryToolsMetadataSha256':hashlib.sha256((root/'delivery-tools.json').read_bytes()).hexdigest()}
            if any(row.get('operatorTooling')!=tooling for row in (fresh,acceptance)):raise ValueError('Acceptance did not use the exact delivered operator.')
        if acceptance.get('candidateImages')!=images or acceptance.get('baselineImages')!=baseline or set(baseline)!=set(images) or baseline==images or any(acceptance.get(key) is not True for key in ['https','upgrade','dataPreserved','disabledUpdateChecks','ordinaryDenied','logoutDenied']):raise ValueError('Exact-candidate fresh/upgrade acceptance is incomplete.')
        if references and (fresh.get('referenceImages')!=references or acceptance.get('referenceImages')!=references):
            raise ValueError('Fresh/upgrade acceptance does not bind the selected reference images.')
        if manifest['format']==2:
            from source_delivery import validate_source_index
            from release_metadata import VERSION
            baseline_identity=read_json(root/'baseline-identity.json')
            baseline_references=read_json(root/'baseline-reference-images.json')
            if (not isinstance(baseline_identity.get('version'),str) or not VERSION.fullmatch(baseline_identity['version'])
                    or not isinstance(baseline_identity.get('revision'),str) or not re.fullmatch('[a-f0-9]{40}',baseline_identity['revision'])
                    or set(baseline_references)!={'postgres','caddy'}
                    or any(not isinstance(v,str) or not re.fullmatch('sha256:[a-f0-9]{64}',v) for v in [*baseline_references.values(),*baseline.values()])
                    or acceptance.get('baselineVersion')!=baseline_identity['version']
                    or acceptance.get('baselineRevision')!=baseline_identity['revision']
                    or acceptance.get('baselineReferenceImages')!=baseline_references
                    or any(acceptance.get('upgradePreservation',{}).get(key) is not True for key in ['original_column_rows_preserved','originalArtworkAndKeysPreserved'])):
                raise ValueError('Five-image upgrade baseline identity/preservation evidence is incomplete.')
            if 'execution-identities.json' in manifest['files']:
                baseline_manifest={**baseline_identity,'platform':manifest['platform'],'images':{r:{'id':v} for r,v in baseline.items()},'reference_images':{r:{'id':v} for r,v in baseline_references.items()}}
                validate_execution_evidence(root,manifest,baseline_manifest,fresh,acceptance)
            validate_source_index(read_json(root/'sources-manifest.json'),manifest)
            return
        coverage=archived_json(root/'sources.tar.gz','sources/coverage.json')
        for name,image in images.items():
            if coverage.get('images',{}).get(name,{}).get('image_id')!=image:raise ValueError('Source evidence differs from release images.')
        reference_coverage=None
        if references:
            from reference_sources import validate_coverage as validate_references
            reference_coverage=archived_json(root/'sources.tar.gz','sources/reference-coverage.json')
            validate_references(reference_coverage,reference_inventory)
        # Material decisions must cover the generated shipped component inventory.
        from source_inventory import validate_coverage
        validate_coverage(coverage,inventory)
        from source_inventory import validate_native
        sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'compliance'))
        from source_bundle import verify
        with tarfile.open(root/'sources.tar.gz') as archive:
            entries=list(coverage['images'].values())
            if reference_coverage is not None:entries.extend(reference_coverage['images'].values())
            for entry in entries:
                for name,digest in entry['files'].items():
                    member=archive.getmember('sources/'+name)
                    if not member.isfile() or hashlib.file_digest(archive.extractfile(member),'sha256').hexdigest()!=digest:
                        raise ValueError('Missing or changed corresponding source material.')
            native=coverage['images']['web'].get('native_sidecar')
            if not native or native not in coverage['images']['web']['files']:raise ValueError('Missing native source sidecar.')
            member=archive.getmember('sources/'+native)
            with tempfile.TemporaryDirectory(prefix='ratefreak-native-check-') as temporary:
                path=Path(temporary)/'native.tar.gz'
                with path.open('wb') as target:shutil.copyfileobj(archive.extractfile(member),target)
                validate_native(verify(path),inventory)
