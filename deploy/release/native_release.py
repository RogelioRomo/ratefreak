"""Explicit new-candidate source operation; historical adoption remains separate."""
import json
import os
import shutil
import subprocess


def validate_intake(record, proof, digest):
    from registry_workflow import source_asset_inputs
    if (not isinstance(record,dict) or set(record)!={'format','version','revision','candidate_digest','source_assets'}
            or type(record.get('format')) is not int or record['format']!=1
            or any(record.get(k)!=proof[k] for k in ('version','revision'))
            or record['candidate_digest']!=digest):
        raise ValueError('Committed source intake differs from the selected candidate.')
    assets=record['source_assets']
    if (not isinstance(assets,list) or not 1<=len(assets)<=32
            or any(not isinstance(row,dict) or set(row)!={'id','sha256'}
                   or not all(isinstance(v,str) for v in row.values()) for row in assets)):
        raise ValueError('Expected bounded exact reviewed source asset identities.')
    ids=','.join(row['id'] for row in assets)
    hashes=','.join(row['sha256'] for row in assets)
    source_asset_inputs(ids,hashes)
    return ids,hashes


def prepare_sources(work, root, store, github, ctx, repository, owner, proof):
    from registry_workflow import (origin,import_source_assets,DockerPublisher,
        docker_credentials,summary)
    from staging import read_inventory,restore_directory,stage_directory
    from image_transport import validate_bundle,archive_proof
    from prepare import source_evidence,copy_snapshot
    from online_adoption import _frozen_tools
    from delivery_tools import RUNTIME_FILES,entry,build_online_tools
    from distribution import package_sources,write_json
    from registry import publish_images
    from source_delivery import prepare_online_sources,upload_online_sources
    from native_candidate import prepare_native
    import online_delivery
    from release_metadata import read_manifest

    digest=os.environ.get('CANDIDATE_DIGEST','')
    record=read_manifest(root/'docs/releases'/(proof['version']+'-inputs.json'))
    ids,hashes=validate_intake(record,proof,digest)
    envelope=read_inventory(digest,store);frozen=envelope['provenance']
    origin(frozen,github,repository,owner,digest=digest)
    if frozen['kind']!='candidate' or any(frozen[k]!=proof[k] for k in ('version','revision')):
        raise ValueError('New sources require the exact staged candidate build.')
    candidate_dir=work/'candidate'
    restore_directory(digest,candidate_dir,store)
    candidate=validate_bundle(candidate_dir,'candidate-manifest.json')
    if any(candidate[k]!=proof[k] for k in ('version','revision')):
        raise ValueError('Candidate payload differs from authenticated provenance.')
    image_proofs={role:archive_proof(candidate_dir/image['file'],image,candidate)
        for group in ('images','reference_images') for role,image in candidate[group].items()}
    intake=work/'source-intake';intake.mkdir()
    imported=import_source_assets(github,ids,hashes,proof['version'],owner,
        json.loads(os.environ['STORAGE_PROFILE'])['source_bytes'],intake)
    images={r:v['id'] for r,v in candidate['images'].items()}
    refs={r:v['id'] for r,v in candidate['reference_images'].items()}
    materials=work/'validated-materials'
    source_evidence(intake/'sources',images,materials,
        read_manifest(candidate_dir/'source-inventory.json'),
        reference_inventory=read_manifest(candidate_dir/'reference-inventory.json'))
    # Current operator sources are additional indexed files; never overwrite an
    # older indexed supplement whose bytes participate in historical reviews.
    for name in ('delivery-tools.json','delivery-tools-source.tar.gz'):
        if (materials/name).exists():
            raise ValueError('Reviewed new-candidate material must leave current operator names unassigned.')
    for name in ('source-inventory.json','reference-inventory.json'):
        copy_snapshot(candidate_dir/name,materials/name)
    original=_frozen_tools(candidate_dir/'installation.tar.gz')
    runtime={name:entry(original[name]) for name in RUNTIME_FILES}
    operator=work/'tooling/operator'
    build_online_tools(root,ctx['workflow_sha'],candidate,runtime,operator)
    tooling_source=operator.parent/'delivery-tools-source.tar.gz'
    for name,source in [('delivery-tools.json',operator/'delivery-tools.json'),
                        ('delivery-tools-source.tar.gz',tooling_source)]:
        shutil.copyfile(source,materials/name)
    sources=work/'packed-sources'
    package_sources(materials,sources,candidate,images,refs)
    publisher=DockerPublisher(work/'runtime-publication.json')
    def inspect(role):return publisher.inspect(role,candidate['version'].replace('+','_'))
    def push(role,image):
        subprocess.run(['docker','image','load','--input',str(candidate_dir/image['file'])],check=True,stdout=subprocess.DEVNULL)
        publisher.push(role,image['tag'],'ghcr.io/rogelioromo/ratefreak-'+role+':'+candidate['version'].replace('+','_'))
    with docker_credentials():
        mappings=publish_images(candidate,image_proofs,inspect,push)
    online=work/'prepared/online'
    prepare_native(candidate_dir,mappings,sources,operator,tooling_source,image_proofs,online)
    output=work/'source-assets'
    prepare_online_sources(sources,online,tooling_source,output,access_mode='authenticated-draft')
    upload_online_sources(github,output,online)
    seed=work/'sources';seed.mkdir();shutil.copytree(online,seed/'online');(seed/'metadata').mkdir()
    for name in online_delivery.SOURCE_METADATA:shutil.copyfile(output/name,seed/'metadata'/name)
    write_json(seed/'original-qualification.json',{'format':1,'digest':digest,'provenance':frozen})
    summary({'source_intake':imported,'native_candidate':True,'application_acceptance':'pending exact installer tests'})
    return stage_directory(seed,{**proof,'kind':'sources'},store)
