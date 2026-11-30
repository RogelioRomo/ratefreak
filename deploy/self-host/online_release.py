"""Acquire a complete digest-pinned release without changing instance state."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'release'))
from online import validate_online
from registry import _config_identity, validate_inspected_identity
from release_bundle import read_manifest

ROLE_ORDER = ('api', 'web', 'tools', 'postgres', 'caddy')


def pull_release(directory: Path, inspect_image, pull_image, tag_image) -> dict:
    """Validate locally, acquire all five images, then assign canonical tags.

    Callbacks inspect/pull immutable digest references and tag (source, target).
    A failure can leave downloaded layers or matching unselected tags for retry;
    selection and migration state belong exclusively to the locked operator.
    """
    document = validate_online(directory)
    selection = read_manifest(directory / 'release-manifest.json')
    images = {**document['images'], **document['reference_images']}
    identities = {}
    for role in ROLE_ORDER:
        image = images[role]
        config = _config_identity((directory / ('image-configs/' + role + '.json')).read_bytes(), document)
        if any(config[key] != image[key] for key in ('config_digest', 'diff_ids')):
            raise ValueError('Qualified config changed after online validation.')
        identities[role] = {**config, 'qualified_archive_id': image['qualified_archive_id']}

    def check_tag(role):
        image = images[role]
        existing = inspect_image(image['tag'])
        if existing is not None and existing.get('Id') != image['local_id']:
            raise ValueError('Refusing to replace an existing immutable release tag.')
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
        validate_inspected_identity(identities[role], existing)
    # A conflict discovered on the fifth role must not tag the first four.
    for role in ROLE_ORDER:
        check_tag(role)
    for role in ROLE_ORDER:
        image = images[role]
        if check_tag(role) is None:
            reference = image['repository'] + '@' + image['manifest_digest']
            tag_image(reference, image['tag'])
        validate_inspected_identity(identities[role], inspect_image(image['tag']))
    return selection
