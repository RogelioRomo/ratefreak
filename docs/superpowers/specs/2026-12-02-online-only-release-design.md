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

## Pinned implementation contract (Task 1)

Implementation was authorized by the owner on 2026-12-02. This section pins the
new contract; the historical formats remain evidence and are not accepted as
installation inputs. JSON readers reject duplicate properties, unknown keys,
boolean format numbers, linked files and noncanonical relative paths. Hashes are
lowercase SHA-256 hex; image digests include `sha256:`. A file identity is exactly
`{"sha256": hex64, "bytes": nonnegative_integer}`. Artifact references add exactly
`name` (a safe basename). HTTPS source asset references additionally add `url`.
No metadata object may contain a self-hash.

### Online installation document

`online-release.json` uses integer `format: 2`, `kind: "online-release"`, and
exactly these other keys:

- `version`, `revision`, `platform`, `migration`: the application identity;
  Linux amd64 only. For this adoption: `0.1.2`,
  `b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3`, `linux/amd64`,
  `20261127222703_AddSongs`.
- `images`: exactly `api`, `web`, `tools`; `reference_images`: exactly
  `postgres`, `caddy`. Each row has exactly `repository`, `manifest_digest`,
  `config_digest`, `diff_ids`, `qualified_archive_id`, `local_id`, `tag`.
  The rows retain the five immutable registry mappings in
  `source-retention.json`. `qualified_archive_id` is the stable original
  producer identity used by source coverage and the frozen backup protocol;
  the name does not imply an image archive download. `local_id` is the original
  producer observation, never an unchecked replacement for current inspection.
  `repository` is `ghcr.io/rogelioromo/ratefreak-<role>` and `tag` is
  `ratefreak-<role>:<version>` (build metadata `+` becomes `_`).
- `operator`: artifact reference to `delivery-tools.json`, the exact exported
  operator manifest. Its maintainer revision is separate from app revision.
- `sources`: artifact reference to `source-reference.json`.
- `notices`: nonempty list of indexed notice filenames, unique and sorted.
- `acceptance`: exactly `provenance` and `packaging`, each a sorted unique list
  of indexed evidence filenames. Historical receipts belong to `provenance`;
  they never qualify changed operator bytes. `packaging` may be empty during
  preparation; publication requires a new packaging receipt and final hosted
  qualification that bind the document, operator and source identities.
- `files`: exact map of every required package filename to its file identity,
  excluding only `online-release.json` and `online-files.json`. Includes exported
  tool files, operator metadata, source index/reference, notices, config/descriptor
  proofs and referenced acceptance documents. Does not include runtime image
  archives or dependency packs. No manifest for an offline installation exists.

`online-files.json` retains integer `format: 1` and exactly `files`: the document's
file map plus `online-release.json`. The downloaded installer contains exactly
those files plus `online-files.json`; directories exist only for listed files.
An externally checked installer checksum or immutable packaging envelope is the
trust root. Inventory checks detect changes; a self-authored inventory is not
proof of publisher authenticity.

`image-configs/<role>.json` and `image-archives/<role>.json` retain the existing
bounded config/descriptor proof schema and checks. These are metadata only:
ordered layers, runtime config, labels, platform and proven producer ID must
match the document. No Docker image tar is required to validate or install.

### Selection and backup identities

The acquisition API remains
`pull_release(directory, inspect_image, pull_image, tag_image) -> dict`.
It validates every existing target before pulling, validates all acquired images
before assigning aliases, and rechecks every target before tagging any role.
Operator selection/migration files change only after acquisition succeeds.

The returned selection uses integer `format: 3`, `kind: "online-selection"`,
`mode: "online"`, `version`, `revision`, `platform`, `migration`, `images`,
`reference_images`, `producer_images`, `producer_reference_images`,
`identity_bindings`, `online_release_sha256`, `operator_sha256`, and
`source_reference_sha256`. Selected image rows contain exactly `id` and `tag`;
`id` is the inspected, proved daemon identity. Producer maps and the existing
`identity_bindings[role] = {archive, additional_ids, observed_id}` retain their
existing meaning. Only the corresponding immutable registry digest is added to
the proved config/descriptor identities. Backup/restore continues to authenticate
and pass the three stable application producer IDs to frozen maintenance code;
it never substitutes daemon descriptor IDs. The two reference roles are also
proved. No legacy installation selection is an upgrade requirement.

### Operator source and unchanged dependency sources

`delivery-tools.json` uses integer `format: 2`, `kind: "delivery-tools"`, and
exactly `maintainer_revision`, `candidate`, `files`, `runtime_files`.
`candidate` contains exactly `version`, `revision`, `platform`, `images`,
`reference_images`, with canonical producer digest maps. `files` indexes the
exact exported allowlist; each row is a file identity with `git_blob` for Git
source files only. Generated `VERSION`, `SOURCE_REVISION`, `MAINTAINER_REVISION`
are bound to candidate/maintainer identities. `runtime_files` maps every frozen
Compose-mounted runtime file to its original file identity; changed runtime
bytes are refused. There is no original installation tar prerequisite.
`delivery-tools-source.tar.gz` contains these exact files, deterministically
archived, and must match the export byte for byte.

`sources-manifest.json` retains its original format 1 and original bytes/hash:
`47bfa52910108585edf674ed6bdfd8742f93018ee3254dc0b339dcb2dd18a030`,
120866 bytes. All seven pack identities are fixed in `source-retention.json`;
total 3274667218 bytes. This index still describes original first-party tooling
inside the immutable dependency packs. It is preserved as historical source
closure, not relabeled as source for a newly exported operator.

`source-reference.json` uses integer `format: 1`, `kind: "online-sources"`, and
exactly `candidate`, `dependency_index`, `packs`, `tooling`.
`candidate` has the same canonical producer identity schema as the operator.
`dependency_index` is an HTTPS asset reference to the unchanged
`sources-manifest.json`; `packs` maps exactly its seven filenames to HTTPS asset
references with unchanged byte sizes/hashes. `tooling` is either null (only when
the exported operator is unchanged) or exactly `metadata` and `source`, HTTPS
asset references to new `delivery-tools.json` and `delivery-tools-source.tar.gz`.
For this implementation changed tooling makes `tooling` mandatory. Its metadata
hash must equal `online-release.json.operator` and its source payload must match
the exact export. The source verifier accepts this reference and the original
index directly, without loading an installation manifest or runtime archive.

`source-delivery-receipt.json` uses integer `format: 1`,
`kind: "online-source-delivery"`, and exactly `candidate`,
`source_reference_sha256`, `dependency_index_sha256`, `operator_sha256`,
`assets`, `complete`, `access_mode`. `access_mode` is exactly
`authenticated-draft` during owner-account testing or `anonymous-public` after
credential-free public verification. `assets` maps the index, seven packs and required tooling
asset names to HTTPS asset references; `complete` must be true. The receipt is
accepted only from an authenticated immutable source-operation envelope; its
presence alone is not evidence. Anonymous checks stream the complete assets and
compare hashes and byte counts. Routine stage/publish validates this small
receipt/reference/index closure only; it cannot acquire any source payload.

Separate source-operation assets are the seven unchanged dependency packs,
`sources-manifest.json`, `DEPENDENCY-SOURCES.md`, `SOURCE-SHA256SUMS`,
`source-reference.json`, `source-delivery-receipt.json`, `delivery-tools.json`,
and `delivery-tools-source.tar.gz`. Permanent versioned public GitHub release
URLs are required. Draft assets, expiring redirects and private OCI objects
cannot fulfill anonymous delivery. The runtime `v0.1.2` release remains draft;
the public source-release destination is recorded separately before uploading.

New packaging qualification binds the document hash, exact operator hash,
source-reference/index/receipt hashes and unchanged five-image identity map,
with an explicit reference to original qualification
`sha256:80b91f12705b8671e1dd970b97f0d3e3d41178ef5e30c03474a75fc89a2fa330`.
Its new envelope/receipt must not mutate that original identity or imply that
old live acceptance tested the new export.

### Owner clarification: draft testing and public source timing

The owner clarified during implementation that the release remains draft for
testing, and access through their account is sufficient at this stage. Keep
installer and source assets in the existing `v0.1.2` draft, with final URLs under
`https://github.com/RogelioRomo/ratefreak/releases/download/v0.1.2/`. Do not create
or publish a separate source release. Use authenticated draft downloads during
qualification and record that access mode explicitly. Anonymous availability is
pending until the owner authorizes publication; it is not a gate requiring early
source publication. This clarification supersedes the earlier requirement to prove
anonymous source access before the final draft review.

### Producer envelope and qualification sidecar

The completed `sources` GHCR envelope contains exactly the prepared native tree
under `online/`, five small files under `metadata/` (`source-reference.json`,
`sources-manifest.json`, `delivery-tools.json`, `source-delivery-receipt.json`,
`DEPENDENCY-SOURCES.md`), and `original-qualification.json`. It is staged only
after full source verification and successful no-clobber upload to the existing
draft. Dependency/tooling source payloads are separate release assets and are
never in this envelope. Routine publication rejects payload names before transfer
and imposes a 25 MiB total metadata budget.

The new publication uses `online-publication.json` format 2 and a format-2 runtime
receipt. `packaging-qualification.json` is an external format-1 sidecar, kind
`online-packaging-qualification`, bound to the final online document, operator,
source reference/index/receipt, exact image maps and original/source immutable
proofs. Its scope is static packaging validation; hosted acceptance is explicitly
pending. It is external because indexing the final document hash in that same
document would create a hash cycle. The later hosted receipt binds exact
publication/installer/operator/source hashes and records narrow fresh startup
plus authenticated draft source downloads. Historical app results are retained
at their original scope; no old receipt qualifies changed operator bytes.
