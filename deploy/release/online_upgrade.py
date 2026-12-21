"""Exact-installer fresh and genuine online-to-online synthetic upgrade proof."""
import json
import shutil

BASELINE_VERSION='0.1.6'
BASELINE_REVISION='0d1d3c0329f712cd078699431cb4eda9c0077815'
BASELINE_NAME='ratefreak-0.1.6-linux-amd64-online.tar.gz'
BASELINE_BYTES=3869498
BASELINE_SHA256='3dd738872cde5312c9aa9e89690cd00859ea3799978062d61d04babe7bc6e4ef'


def baseline_asset(release):
    if (release.get('tag_name')!='v'+BASELINE_VERSION or release.get('draft') is not False
            or release.get('prerelease') is not False):
        raise ValueError('Upgrade requires the exact published stable baseline.')
    rows=[row for row in release.get('assets',[]) if row.get('name')==BASELINE_NAME]
    if (len(rows)!=1 or rows[0].get('size')!=BASELINE_BYTES
            or rows[0].get('digest')!='sha256:'+BASELINE_SHA256):
        raise ValueError('Published baseline installer identity changed.')
    return rows[0]


def qualify_upgrade(work, online, document, acceptance, github):
    from registry_workflow import extract_materials
    from online import file_entry,validate_online
    release=github.get('/repos/RogelioRomo/ratefreak/releases/tags/v'+BASELINE_VERSION)
    asset=baseline_asset(release)
    archive=work/BASELINE_NAME
    github.download(asset,archive,BASELINE_BYTES)
    if file_entry(archive)!={'sha256':BASELINE_SHA256,'bytes':BASELINE_BYTES}:
        raise ValueError('Downloaded baseline differs from published qualification.')
    baseline=work/'baseline'
    extract_materials(archive,baseline,25*1024**2,root_name=BASELINE_NAME.removesuffix('.tar.gz'))
    prior=validate_online(baseline)
    if prior['version']!=BASELINE_VERSION or prior['revision']!=BASELINE_REVISION:
        raise ValueError('Baseline installer declares an unexpected application.')
    old=acceptance.acquire_online(baseline)
    current=acceptance.acquire_online(online)
    records={'candidate':current['selection'],'baseline':old['selection']}
    acceptance.run_online(online,work/'fresh-acceptance',execution_identities=records)
    acceptance.run_online(online,work/'upgrade-acceptance',baseline=old['images'],
        baseline_reference_images=old['reference_images'],
        baseline_identity={k:prior[k] for k in ('version','revision')},execution_identities=records,
        baseline_registry_digests={r:i['manifest_digest'] for g in ('images','reference_images')
                                  for r,i in prior[g].items()})
    for name in ('fresh','upgrade'):
        source=work/('fresh-acceptance' if name=='fresh' else 'upgrade-acceptance')/'acceptance.json'
        receipt=json.loads(source.read_text())
        if (receipt.get('https') is not True or receipt.get('dataPreserved') is not True
                or (name=='upgrade' and (receipt.get('upgrade') is not True
                    or receipt.get('upgradePreservation',{}).get('original_column_rows_preserved') is not True
                    or receipt.get('upgradePreservation',{}).get('originalArtworkAndKeysPreserved') is not True))):
            raise ValueError('Incomplete '+name+' application acceptance.')
        shutil.copyfile(source,work/(name+'.json'))
