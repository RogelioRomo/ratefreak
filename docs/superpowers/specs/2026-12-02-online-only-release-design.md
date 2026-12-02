# Online-only first official release

Status: proposed design for owner review; planning only. Offline removal is an
explicit owner decision; detailed implementation below remains proposed.

## Owner decisions and intent

The owner confirmed there are no installations depending on the previous release
experiments and no official public release to support. On 2026-12-02 they rejected
retaining offline tooling and explicitly chose to stop supporting offline
installation. The objective is a smaller, simpler release process and maintenance
surface. Retaining offline support behind an optional flag would miss that goal.

Remove offline installation commands, downloadable image bundles, offline
packaging/qualification jobs, cross-mode switching and backward compatibility
requirements from the supported product. Keep online installation, migrations,
application-data backup/restore, recovery, erasure replay, and provider policies.
A running installation does not need continuous registry connectivity; obtaining
images on a fresh host and installing/upgrading does require connectivity.

## Approaches

1. Keep optional offline packaging: rejected by the owner; retains maintenance.
2. Stop publishing bundles but keep offline commands: rejected by the owner.
3. Remove offline installation support throughout the active product: selected.

Source distribution is a distinct concern. The owner subsequently chose to keep
the existing dependency-source bundles rather than spend this change reducing
them. Preserve all seven existing packs and their original dependency materials,
source/build/relink inputs, notices and verification. Deliver them separately
from installation. No new component-by-component obligation audit, material
filtering or source-size target is part of this work. This is a conservative
delivery decision, not a conclusion that every retained byte is legally required.
If the exported operator changes, deliver its matching first-party source and
updated source metadata without silently replacing immutable dependency packs.

## Existing state and dependencies

- Runtime images are already public; the GitHub v0.1.2 release is still a draft.
- The online installer is about 14.5 MB; normal online publication already takes
  approximately three minutes. Removing offline support primarily simplifies
  initial preparation, storage, maintenance and future qualification.
- `online.py` currently validates an offline format-2 release manifest;
  `online_release.py` imports generic readers from `release_bundle.py` and consumes
  descriptor proofs originating in archived images. `delivery_tools.py` exports
  offline modules/commands into the online installer.
- `prepare.py` finalization still prepares sources and offline installation
  downloads. `registry_workflow.py` retains legacy combined publication paths.
- Exact runtime config/layer/descriptor identity checks are shared safety logic;
  retaining a small descriptor proof is not retaining offline installation.
- Dependency packs contain about 3.27 GB, including a conservative source superset.
  Existing native/OS/runtime reviews and verified materials are retained; no
  source-reduction audit is planned.

## Proposed design

### Online operator and shared metadata

Extract generic safe JSON/version/path/digest helpers into a neutral metadata
module. Keep full five-image identity preflight, immutable registry references,
platform/runtime/config/layer verification, private state, migration guards and
stable image identities in backups. Remove `load-release` and archive import
support from the operator and exported tool allowlist. Remove release-bundle
verification commands whose purpose is offline installation. Source verification
and local validation of downloaded online metadata remain useful.

Do not silently reinterpret existing format numbers. Introduce an explicit
online-native metadata format with an exact file inventory, five registry image
mappings, version/revision/platform/migration, source-index identity, exported
operator identity, notices, and references to qualification evidence. It must not
require a downloadable offline image tar or an offline installation manifest.
Pin the exact schema in the first implementation task before consumers change.
Reject unknown or retired installation schemas clearly. Descriptor/config proofs
needed to authenticate the current frozen images remain as bounded metadata.

### Preparation and publication

For v0.1.2, adopt the existing qualified image and source evidence into a new
online-only packaging envelope. Preserve tag, application revision and all five
published runtime digests. Regenerate the operator/source manifests, inventories
and packaging qualification that change; retain explicit provenance back to the
original qualification. Never edit a frozen envelope or receipt in place.

Make the normal maintained flow online-only. Remove the active offline
`finalize`/combined `publish` operations and their obsolete requirements, rather
than leaving an undocumented alternate supported route. Private temporary image
archives used by a build/review transport are implementation details; they must
not become an operator feature or a release download. Removing such internal
transport is optional only where doing so is necessary to remove offline product
coupling; a container build pipeline rewrite is outside this plan.

The new download inventory contains a small installer, checksums and an accessible
source guide/index; separately hosted source assets are enumerated by that index.
Publish the seven existing dependency-source packs, `sources-manifest.json`,
`DEPENDENCY-SOURCES.md`, checksums and any matching tooling source as separate
versioned GitHub release assets. Users may download these without authentication;
normal installation does not fetch or process them. Use existing free GitHub/GHCR
delivery, with no paid service or account migration. Validate anonymous source
acquisition as well as installer/image acquisition in the separate source-delivery
qualification, using the existing verified asset inventory. No source URL
may be a private path, an expiring runner artifact, or a bare unverified upstream
reference substituted for reviewed matching materials.

### Keep routine stage and publish fast

Source preparation, full source verification and GitHub source-asset uploads run
in a separate explicit operation. Routine image stage/publish may read the small
source index, recorded hashes and completed source-delivery receipt, but must not
download, unpack, rebuild, revalidate full payloads, repack or upload the dependency
bundles. Verify that an existing receipt binds the exact image/source identities;
missing or changed receipt/index data fails clearly rather than silently starting
a multi-gigabyte source job. Changed source inputs invalidate only the corresponding
source-delivery receipt. Preserve the current small-installer publish behavior
(approximately three minutes observed; no fixed wall-clock guarantee). Stage
retains its necessary image build/review work, without source-bundle processing.

### Preserve existing source delivery

Reuse the current verified seven dependency-source packs, source index, coverage,
notices and build/relink materials. No obligation audit or reduction is required
for this removal of offline installation support. Verify the existing hashes and
anonymous availability at the final public source URLs. Operator installation
continues to require none of these source-pack downloads.

When new first-party operator files are exported, update the source mapping and
provide the matching tooling source separately. Keep original packs immutable;
if the new metadata cannot represent an additional tooling source asset, extend
that explicit metadata format rather than overwriting the existing packs. Bind
both old dependency material and new tooling material to the unchanged runtime
images and new installer identity.

Existing public image delivery must be considered independently of the draft
GitHub release. Do not delete public images, tags, historical release records,
source evidence or retained objects as part of this cleanup. Historical records
are evidence, not a promise to support an old installation mode.

Primary review references: [GPLv3 section 6](https://opensource.org/license/gpl-3.0),
[LGPL 2.1 section 6](https://opensource.org/license/lgpl-2-1). These illustrate why
source delivery is a separate concern; this plan makes no new per-component
legal determination and preserves the existing conservative materials.

## Verification policy

Reuse full app CI, image/security/source evidence, and the successful hosted app
journeys: fresh/recovery/browser 46978773377 and upgrade 46977979852. Preserve their
original scope and original operator identities. They do not automatically qualify
a changed installer/operator/source index.

Run focused metadata/operator/source/workflow checks only where implementation
changes their behavior. Exercise the new exact exported online installer once on
a disposable hosted runner. Repeat an app journey only if changed operator paths
or startup/migration/backup bindings make existing evidence insufficient; do not
repeat unchanged frontend/backend suites or old offline journeys. Remove obsolete
offline and cross-mode test gates instead of completing them first. Keep ordinary
backup/restore, registry identity/store compatibility and provider requirements
where they still apply to online installations.

## Review and completion

The result must have no supported offline CLI, offline image download or active
offline release job. Online installation and data recovery work through the exact
exported operator. Existing matching source delivery and any updated tooling source are anonymous
and hash-checked; no source reduction is proposed. The final GitHub
release stays draft pending separate publication approval. No runtime rebuild is
planned; if a necessary change enters a runtime-image file, stop and explain the
new image/requalification scope rather than silently rebuilding v0.1.2.
