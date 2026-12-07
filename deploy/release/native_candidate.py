"""Construct a new online-native installer from authenticated candidate inputs.

The caller authenticates producer envelopes, validates full source materials and
qualifies application journeys. This constructor does not claim acceptance,
publish images, read dependency pack payloads or produce a legacy final manifest.
"""
from pathlib import Path
import shutil

from delivery_tools import (ONLINE_FILES, RUNTIME_FILES, archive_files,
    deterministic_source, identity, modern, validate_online_export)
from image_identity import DIGEST, validate_proof
from image_transport import archive_proof, validate_bundle
from online import IMAGE_KEYS, ONLINE_TARGET, ROLES, file_entry, validate_online, write_json
from release_metadata import read_manifest
from source_delivery import validate_source_index


def prepare_native(candidate_directory, mappings, sources_directory,
                   operator_directory, tooling_source, proofs, output):
    """Return a validated native document; leave archive packaging to the caller.

    Sources must already have passed full source validation in the source
    operation. Only their small index is read again here; inventory snapshots and
    current operator sources must bind the exact candidate/export identities.
    """
    candidate_directory = Path(candidate_directory)
    sources_directory = Path(sources_directory)
    operator_directory = Path(operator_directory)
    tooling_source = Path(tooling_source)
    output = Path(output)
    if output.exists() or output.is_symlink():
        raise FileExistsError('Native output already exists; retain previous bytes.')
    candidate = validate_bundle(candidate_directory, 'candidate-manifest.json')
    index = read_manifest(sources_directory/'sources-manifest.json')
    validate_source_index(index, candidate)
    for name in ('source-inventory.json', 'reference-inventory.json'):
        if ({k: index['materials'][name][k] for k in ('sha256', 'bytes')}
                != candidate['files'][name]):
            raise ValueError('Source inventory snapshot differs from staged candidate.')
    metadata = read_manifest(operator_directory/'delivery-tools.json')
    validate_online_export(metadata, operator_directory, candidate)
    payload = {name: (operator_directory/name).read_bytes() for name in ONLINE_FILES}
    if (tooling_source.is_symlink() or not tooling_source.is_file()
            or tooling_source.read_bytes() != deterministic_source(payload)):
        raise ValueError('Tooling source differs from exact online operator export.')
    frozen = archive_files(candidate_directory/'installation.tar.gz', RUNTIME_FILES, exact=False)
    if any(payload[name] != raw for name, raw in frozen.items()):
        raise ValueError('Online operator changes staged runtime-mounted files.')
    if modern(candidate):
        for name, path in [('delivery-tools.json', operator_directory/'delivery-tools.json'),
                           ('delivery-tools-source.tar.gz', tooling_source)]:
            if ({k: index['materials'][name][k] for k in ('sha256', 'bytes')} != file_entry(path)):
                raise ValueError('Indexed tooling source differs from current operator export.')
    roles = {role for group in ROLES.values() for role in group}
    if not isinstance(proofs, dict) or set(proofs) != roles:
        raise ValueError('All five exact archive proofs are required.')
    if not isinstance(mappings, dict) or set(mappings) != set(ROLES):
        raise ValueError('All five registry mappings are required.')
    for group, names in ROLES.items():
        if not isinstance(mappings[group], dict) or set(mappings[group]) != names:
            raise ValueError('Incomplete registry mapping roles.')
        for role in names:
            image = candidate[group][role]
            proof = proofs[role]
            if proof != archive_proof(candidate_directory/image['file'], image, candidate):
                raise ValueError('Archive proof differs from staged image: '+role)
            bound = validate_proof(proof, candidate, image['id'])
            mapping = mappings[group][role]
            expected = {'repository': 'ghcr.io/rogelioromo/ratefreak-'+role,
                'config_digest': bound['config_digest'], 'diff_ids': bound['diff_ids'],
                'qualified_archive_id': image['id'], 'local_id': image['id'], 'tag': image['tag']}
            if (not isinstance(mapping, dict) or set(mapping) != IMAGE_KEYS
                    or any(mapping.get(k) != value for k, value in expected.items())
                    or not isinstance(mapping.get('manifest_digest'), str)
                    or not DIGEST.fullmatch(mapping['manifest_digest'])):
                raise ValueError('Registry mapping differs from staged image: '+role)
    names = {'RELEASE-NOTES.md', 'reports.tar.gz', 'source-inventory.json',
             'reference-inventory.json'} | {role+'-notices.tar.gz' for role in roles}
    if sum(candidate['files'][name]['bytes'] for name in names) > ONLINE_TARGET:
        raise ValueError('Candidate metadata exceeds the online installer budget.')
    output.mkdir(parents=True, exist_ok=False)
    for name in sorted(names):
        shutil.copyfile(candidate_directory/name, output/name)
    for name in sorted(ONLINE_FILES | {'delivery-tools.json'}):
        path = output/name
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(operator_directory/name, path)
    shutil.copyfile(sources_directory/'sources-manifest.json', output/'sources-manifest.json')
    for role, proof in sorted(proofs.items()):
        (output/'image-configs').mkdir(exist_ok=True)
        (output/'image-archives').mkdir(exist_ok=True)
        (output/'image-configs'/(role+'.json')).write_bytes(proof['config'].encode())
        write_json(output/'image-archives'/(role+'.json'), proof)

    def asset(name, row):
        return {'name': name, **row, 'url': 'https://github.com/RogelioRomo/ratefreak/releases/download/v'
                +candidate['version']+'/'+name}

    reference = {'format': 1, 'kind': 'online-sources', 'candidate': identity(candidate),
        'dependency_index': asset('sources-manifest.json', file_entry(output/'sources-manifest.json')),
        'packs': {name: asset(name, row) for name, row in index['files'].items()},
        'tooling': {'metadata': asset('delivery-tools.json', file_entry(output/'delivery-tools.json')),
                    'source': asset('delivery-tools-source.tar.gz', file_entry(tooling_source))}}
    write_json(output/'source-reference.json', reference)
    files = {p.relative_to(output).as_posix(): file_entry(p)
             for p in sorted(output.rglob('*')) if p.is_file()}
    document = {'format': 2, 'kind': 'online-release',
        **{k: candidate[k] for k in ('version', 'revision', 'platform', 'migration')},
        **{group: mappings[group] for group in ROLES},
        'operator': {'name': 'delivery-tools.json', **files['delivery-tools.json']},
        'sources': {'name': 'source-reference.json', **files['source-reference.json']},
        'notices': sorted(role+'-notices.tar.gz' for role in roles),
        'acceptance': {'provenance': [], 'packaging': []}, 'files': files}
    write_json(output/'online-release.json', document)
    write_json(output/'online-files.json', {'format': 1, 'files': {
        **files, 'online-release.json': file_entry(output/'online-release.json')}})
    return validate_online(output)
