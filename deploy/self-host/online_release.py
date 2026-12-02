"""Acquire a complete digest-pinned release without changing instance state."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'release'))
from online import validate_online
from image_identity import config_identity as _config_identity, resolve_local as validate_inspected_identity
from release_metadata import read_manifest
from image_identity import validate_proof,resolve_local,execution_selection

ROLE_ORDER = ('api', 'web', 'tools', 'postgres', 'caddy')


def local_tag(role,image):
    return 'ratefreak-'+role+':online-'+image['manifest_digest'].removeprefix('sha256:')


def pull_release(directory: Path, inspect_image, pull_image, tag_image) -> dict:
    """Validate locally, acquire all five images, then assign digest-specific local aliases.

    Callbacks inspect/pull immutable digest references and tag (source, target).
    A failure can leave downloaded layers or matching unselected tags for retry;
    selection and migration state belong exclusively to the locked operator.
    """
    document = validate_online(directory)
    selection = {'format': 3, 'kind': 'online-selection', 'mode': 'online',
        **{key: document[key] for key in ('version', 'revision', 'platform', 'migration')},
        **{group: {role: {'id': image['qualified_archive_id'], 'tag': image['tag']}
                   for role, image in document[group].items()} for group in ('images', 'reference_images')},
        'online_release_sha256': __import__('hashlib').sha256((directory/'online-release.json').read_bytes()).hexdigest(),
        'operator_sha256': document['operator']['sha256'],
        'source_reference_sha256': document['sources']['sha256']}
    images = {**document['images'], **document['reference_images']}
    identities = {};proofs = {}
    aliases={role:local_tag(role,images[role]) for role in ROLE_ORDER}
    for role in ROLE_ORDER:
        image = images[role]
        config = _config_identity((directory / ('image-configs/' + role + '.json')).read_bytes(), document)
        if any(config[key] != image[key] for key in ('config_digest', 'diff_ids')):
            raise ValueError('Qualified config changed after online validation.')
        proofs[role]=read_manifest(directory/('image-archives/'+role+'.json'))
        identities[role]=validate_proof(proofs[role],document,image['qualified_archive_id'])
        if identities[role]['config_digest']!=config['config_digest']:raise ValueError('Online archive/config proof differs.')

    def check_tag(role):
        image = images[role]
        existing = inspect_image(aliases[role])
        if existing is not None:resolve_local(identities[role],existing,additional_ids=[image['manifest_digest']])
        return existing

    # No pull or local tag change until all existing targets pass preflight.
    for role in ROLE_ORDER:
        check_tag(role)
    for role in ROLE_ORDER:
        image = images[role]
        reference = image['repository'] + '@' + image['manifest_digest']
        existing = inspect_image(reference)
        if existing is None:
            pull_image(reference)
            existing = inspect_image(reference)
        validate_inspected_identity(identities[role], existing,additional_ids=[image['manifest_digest']])
    # A conflict discovered on the fifth role must not tag the first four.
    for role in ROLE_ORDER:
        check_tag(role)
    for role in ROLE_ORDER:
        image = images[role]
        if check_tag(role) is None:
            reference = image['repository'] + '@' + image['manifest_digest']
            tag_image(reference, aliases[role])
        validate_inspected_identity(identities[role], inspect_image(aliases[role]),additional_ids=[image['manifest_digest']])
    selected=execution_selection(selection,proofs,{role:inspect_image(aliases[role]) for role in ROLE_ORDER},mode='online',additional_ids={role:[images[role]['manifest_digest']] for role in ROLE_ORDER})
    for group in ('images','reference_images'):
        for role,image in selected[group].items():image['tag']=aliases[role]
    return selected
