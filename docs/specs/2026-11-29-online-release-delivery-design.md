# Online release delivery through GitHub Container Registry

Status: implementation authorized by the owner on 2026-11-30. Identity binding, online packaging/acquisition, free GHCR staging/publication tooling
and the operational acceptance adapter are implemented and fixture-tested. Registry pushes,
release publication and live qualification remain separate gates; no live
release images or installations have been changed by this implementation.

Owner constraint added 2026-11-30: release delivery must incur no paid services or
overages. Verify account-level paid-usage blocking before hosted execution, use
only free standard public-repository runners, and stop if free capacity is
insufficient. Large frozen candidates and source packs must not be uploaded as
Actions artifacts under the old 14-day retention policy: retention alone cannot
guarantee zero cost. Resolve free staging and its approval/provenance boundaries
before enabling hosted delivery; retain only small review artifacts within the
verified free allowance. This constraint supersedes conflicting storage details
below. No paid or local-build fallback is authorized.

**Approved staging revision (2026-11-30):** The owner explicitly approved GHCR
candidate staging under separate review references to satisfy the $0 constraint.
The legacy Actions-artifact candidate job is disabled. The only workflow write
exception is `.github/workflows/release-registry.yml`: its owner-only `stage` job
may store frozen review/source/qualified data in `ratefreak-review`, and its
owner-approved `publish` job may push runtime images and stage combined outputs.
All other workflows/jobs remain read-only. Both write jobs run current trusted
main. Owner correction on 2026-11-30: initial staging may build an existing
reviewed ancestor tag when differences from current main are confined to docs/,
.github/workflows/, deploy/release/ and the exact host-side validator
`deploy/self-host/release_bundle.py` and its exact regression test
`deploy/self-host/test_reference_selection.py` (neither copied into any image). Application, dependency, version and
runtime build inputs must match. The trusted main driver uses a temporary
detached tagged checkout and its own verification driver, preserving the tag
and main. This replaces the earlier selected-tag-equals-main restriction.
Finalization/publication execute trusted main code against candidate data, never
candidate-supplied scripts. GHCR digests identify the payloads; a separate producer
receipt of at most 4 KiB binds each digest/kind/source identity to its authenticated
run/attempt/repository/actor/workflow revision. Only that receipt is retained as an
Actions artifact for 14 days within the verified free allowance, never image or
source payloads. Consumers independently retrieve it through GitHub; embedded
provenance alone is not proof of production. Published baselines instead require
complete publication validation against their exact published checksums, so their
persistence does not depend on expiring review artifacts.
Reviewed sources enter through an exact owner-uploaded GitHub release asset ID
and explicit SHA-256, then GHCR staging; that manual upload is separately owned,
and no workflow publishes a GitHub release. Account-level zero-paid-usage blocking
and a short-lived verification attestation are required before hosted execution.
This revision supersedes the historical Actions storage/permission details below.

## Intent and chosen direction

Provide a small online installation download, similar to Immich's approach,
while retaining RateFreak's complete offline download and exact-image release
qualification. Keep builds and their cache off the owner's PC.

The owner requested a plan after discussing public GHCR hosting, automated
versioned uploads and retaining offline delivery. The specific contracts below
are proposed engineering choices, not previously approved requirements.

Approaches considered:

1. **Dual delivery from one qualified candidate (recommended).** Publish its five
   images to GHCR and retain the offline bundle. An online package identifies the
   exact registry digests and uses the existing operator safety commands.
2. **Registry-only delivery.** Less packaging work, but loses our supported offline
   installation and recovery path; does not fit the established product contract.
3. **Unversioned Compose file with floating image tags.** Simple initial setup,
   but cannot bind installation to qualified bytes or select upgrades reliably.

Plan around option 1. No automatic updates, image slimming, architecture expansion,
public mirrors or running registry infrastructure in this scope. First delivery
is a new release after 0.1.1; choose its version at execution time. Do not retrofit
or replace the published 0.1.0/0.1.1 tags or assets.

## Current state and integration prerequisite

The main checkout is at `1b29597`; branch `smaller-release-downloads` is at
`c00430c` at planning time. The latter contains the published 0.1.1 work and
qualification/publication records and has not been merged into main. Integrate
and verify that branch before implementing this plan; merge is a separate action
requiring an owner instruction, not authorized by requesting this plan.

Relevant existing boundaries:

- `deploy/release/prepare.py` builds and freezes candidates, then finalizes the
  same archives without rebuilding after source and operational qualification.
- `distribution.py` and `source_delivery.py` on the 0.1.1 branch package format-2
  installation/source downloads and require full publication verification.
- `deploy/self-host/release_bundle.py` validates offline archives and loads a
  complete image set. `ratefreak.py` activates a selection, invalidates previous
  migration acceptance and selects images for Compose by their local identities.
- Existing workflows are intentionally read-only; `workflow_checks.py` rejects
  package writes and image pushes. Publication must be an explicit, narrowly
  scoped exception in a separate workflow, not a relaxation of every workflow.
- Current source-materials and baseline artifact provenance checks remain required.

## Release and image identity

Publish five public packages under `ghcr.io/rogelioromo/`:
`ratefreak-api`, `ratefreak-web`, `ratefreak-tools`, `ratefreak-postgres`,
`ratefreak-caddy`. Include our qualified patched reference images, not substitute
upstream PostgreSQL or Caddy images.

Each release uses a version tag, such as `:0.1.2` if that becomes the chosen
version. Never overwrite a released version tag. Do not introduce `latest` in
this scope. Installations pull `ghcr.io/rogelioromo/ratefreak-ROLE@sha256:...`,
never a floating tag. Unchanged content can be shared across versions.

A registry manifest digest, an OCI index digest and a Docker local image ID are
not interchangeable. Record and validate each identity separately. For each role:

- Registry repository and single-platform manifest digest.
- Config digest and ordered uncompressed layer diff IDs.
- Existing qualified archive identity and expected post-import local identity.
- Platform `linux/amd64`, exact version and source revision labels.

Push the accepted images loaded from the frozen candidate; never rebuild in the
publishing job. Registry serialization may change descriptor/compressed-layer
hashes; acceptance requires identical config bytes, ordered uncompressed layer
hashes and effective runtime configuration to the qualified image. Record the
verified mapping. For this scope, require `local_id` to equal the existing
qualified offline image `id` for every role. Config/layer equality alone is
insufficient for existing selection and backup/restore compatibility. Preserve
registry descriptor bytes when necessary to satisfy that contract; if the
runner/backend cannot preserve and demonstrate it, block this delivery rather
than introduce a parallel identity scheme or requalify by assertion. Do not add labels to frozen images as a way of linking packages;
use package settings if the source label is absent.

## Online package and operator contract

Produce `ratefreak-VERSION-linux-amd64-online.tar.gz`, with a single root directory.
It contains first-party installation/operator tooling, `online-release.json`,
`online-files.json` and small metadata/evidence required for local validation,
including original notices, inventories and the hash-bound source index. It has
no runtime image archives or dependency source packs. Target at most 25 MiB
compressed; measure before setting any new target if existing mandatory notices
make that impossible. Never omit required notices to meet a size goal.

`online-release.json` format 1 contains version, revision, platform, migration
identity, qualified offline manifest SHA-256 and five role records with the
identity fields above. `online-files.json` format 1 lists every regular file in
the extracted package except itself with SHA-256 and byte count. It includes
`online-release.json` and a byte-identical copy of the qualified offline manifest.
The JSON field names are fixed for the implementation:

- `online-release.json`: `format`, `version`, `revision`, `platform`, `migration`,
  `offline_manifest_sha256`, `images` (api/web/tools), `reference_images`
  (postgres/caddy).
- Each image record: `repository`, `manifest_digest`, `config_digest`, `diff_ids`,
  `qualified_archive_id`, `local_id`, `tag`. Digests use `sha256:` plus 64 lowercase
  hex characters; `repository` is the exact allowed GHCR role path, without a tag.
  `tag` is the canonical local `ratefreak-ROLE:VERSION` tag. Compare the inspected
  runtime config with the qualified config bytes rather than duplicating it into
  a second independently editable JSON field.
- `online-files.json`: `format`, `files`; each filename maps to `sha256` (64
  lowercase hex characters without a prefix) and nonnegative integer `bytes`.
  Require a file named `release-manifest.json` matching `offline_manifest_sha256`.

Reject unsafe paths, links, duplicate JSON keys, unknown formats, unexpected
roles, missing/extra files and cross-release evidence. Every published online
archive is included in release SHA256SUMS and the complete upload inventory.
The inventory provides integrity, not independent publisher authentication;
operators obtain it and tooling from the project's trusted release page.

Add an explicitly networked operator command:

    python3 deploy/self-host/ratefreak.py --instance-dir /path/to/instance pull-release --bundle /path/to/extracted-online-package

Validate all local metadata before network activity. Use `docker pull --platform
linux/amd64` with the five digest references (including maintenance tools and
Caddy even for external ingress). Inspect each result and verify the recorded
identity mapping. Preflight all existing local release-tag conflicts before
assigning canonical local tags. Preserve existing tag/ID schema so the current
operator, migration, backup and restore contracts continue to apply.

Only after all five images verify, create versioned local tags and activate the
complete selection under the existing instance lock. Activation invalidates
migration acceptance exactly as `load-release` does. A failed pull/inspection
leaves the previous selection, migration acceptance and running services intact;
newly pulled layers may remain for retry. Precheck target tag conflicts and recheck
before tagging; do not overwrite a conflicting tag. Tagging interruption may leave
matching unselected local tags, which a retry can safely reuse.

Do not start services, migrate databases or delete old images automatically.
Operators explicitly follow the existing prepare/migrate/start sequence. Once
images are pulled, those commands need no registry connection. Offline
`load-release` and bundle verification stay network-free and unchanged. An online
package cannot pass the offline validator just because it lacks image files.

## Build, publication and storage lifecycle

1. Build and qualify a clean tagged candidate on standard GitHub-hosted Linux
   runners. Keep candidate preparation read-only. Use a dedicated temporary
   builder, no cache export/import, no `actions/cache`, and task-owned cleanup in
   `always()` steps. No release build runs on the owner's PC by default.
2. Measure disk capacity before builds, source packaging and baseline loading;
   avoid retaining duplicate expanded/download payloads. Treat BuildKit GC as a
   target, not a hard peak limit. Start with the existing 90-minute job budget;
   measure and fail clearly if runner disk/time is insufficient rather than
   silently falling back to a local or paid larger runner. Splitting jobs can use
   exact immutable artifact IDs without rebuilding images.
3. Produce the existing full offline/source publication set. Validate that
   existing closure with `verify-publication`; incomplete candidates cannot enter
   registry publication. This is the pre-push gate. Once the online mapping exists,
   a second combined-publication gate requires the additional online asset. Keep
   the two stages explicit; generating an online mapping cannot be a prerequisite
   for pushing the images needed to establish that mapping.
4. Owner authorizes registry publication of this exact candidate (image pushes
   make artifacts available). A manually dispatched publication workflow verifies
   trusted main workflow revision, tag resolution, candidate artifact/run/digest,
   source/baseline evidence and a review record binding the exact candidate hashes.
   Use a protected GitHub environment with owner review if available; otherwise
   allow only a manual dispatch by `RogelioRomo` with an explicit approved
   inventory SHA-256 input. Require both original actor and triggering actor to
   be that owner (including reruns), and record actor ID, repository ID, run ID,
   candidate artifact ID and approved hash. Validate the downloaded inventory
   against that input before granting publication readiness. Do not trust an
   approval claim embedded in candidate artifacts. Owner dispatch with that hash
   authorizes registry pushes for that candidate only; a tag push alone never
   authorizes publication.
5. A dedicated publish job gets `packages: write`, `contents: read`, `actions: read`
   and uses ephemeral `GITHUB_TOKEN`. No personal token on the owner's PC, no
   pull-request trigger, no `pull_request_target`, no arbitrary shell interpolation.
   Pin actions to reviewed full SHAs. All other jobs remain read-only. The write
   job runs trusted publication code from the reviewed main workflow revision;
   it must not execute scripts supplied inside the downloaded candidate or check
   out an arbitrary candidate revision while holding the publishing token.
6. Publish the frozen images, inspect remote manifests and create the identity
   mapping. Resume a partial push only when already-present version tags resolve
   to the accepted content. Conflicts stop the process; no force replacement.
7. Set up packages as public and linked to this repository. GHCR packages are
   private on first publication; repository visibility alone is insufficient.
   Treat first-time visibility/repository access as a documented owner setup step.
   Verify full anonymous digest pulls on a fresh runner with empty Docker config.
8. Package and qualify the online delivery, then stage it with the unchanged offline
   assets. Extend the full-publication inventory/validator to require both modes.
   Publish the GitHub release only after all gates and the existing owner release
   authorization. This plan does not add automatic release publication.

Keep released image versions and digests available while their releases remain
supported, and keep all existing versions initially. No automated package garbage
collection in this scope. Retain small digest mappings and qualification receipts
with release evidence; Actions review artifacts remain short-lived (14 days).
Registry persistence must not depend on those expiring artifacts. Partial failed
pushes can remain unadvertised until a reviewed retry; do not delete shared layers
or published versions as cleanup.

## Acceptance and limits

- Fresh anonymous online installation uses the five exact qualified images and
  passes supported HTTPS, initialization, recovery/session and persistence checks.
- A nonempty 0.1.1 offline installation upgrades through the online path with all
  five roles selected and existing database/artwork/key/policy checks preserved.
  A subsequent online-to-online update proves the same behavior using two real
  qualified versions; do not rebuild/relabel one version as a fake baseline.
- Same-release interchange must pass offline-load then online-pull and the
  reverse on disposable instances, retaining identical selected local IDs for
  all roles. Backups made using online delivery must restore with the same
  release obtained offline, and vice versa, with the existing compatibility and
  data-preservation checks; no migration-state/backup validator bypass.
- Exercise backup/restore and erasure/provider replay with the selected online
  image set, retaining the existing operational qualification requirements.
- Corrupt metadata, private/missing digest, wrong platform/config/layers, version
  tag conflicts, interrupted pulls and concurrent operator commands fail safely.
- Cold and warm pull measurements report actual network bytes where measurable,
  installed footprint, online/offline attachment sizes and runner peak disk usage.
  Never equate a small installer with a smaller first full download or disk use.
- Offline format-1/format-2 validators and source-only/full-publication checks
  retain their existing guarantees. All dependency sources stay available and
  image-bound when images are served by the registry.
- Previous-image availability does not imply database rollback is safe. Follow
  the existing coordinated backup/restore procedure for schema-changing releases.

## Hosting facts checked for this plan

As checked 2026-11-29, GHCR container storage/bandwidth are currently free;
public images allow anonymous pulls; Actions can publish with `GITHUB_TOKEN`.
Standard GitHub-hosted runner execution is free for public repositories. Actions
artifact storage has separate limits/billing; do not describe all CI storage as
unlimited. Recheck policies when executing and bound artifact retention.

- [GHCR usage, visibility and authentication](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry)
- [GitHub Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages)
- [GitHub Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
- [Publishing images with Actions](https://docs.github.com/en/actions/tutorials/publish-packages/publish-docker-images)


### Reviewed-source intake above a single release-asset limit

The retained complete source set is about 3.3 GB; source input must support a
byte-split gzip tar without requiring paid storage or a new candidate build.
Keep the existing input fields and backward-compatible single-file path. For
multiple parts, the owner supplies ordered comma-separated asset IDs and matching
SHA-256 values. Require 2–32 unique canonical IDs and exactly matching hash counts;
names must be reviewed-source-materials-VERSION.tar.gz.part001, part002, etc.
Every part must be owner-uploaded, complete and below the existing 1.9 GB asset
cap. Preflight every asset before downloading any, bound their summed size by the
source capacity budget, verify each hash before appending to an exclusively
created local archive, and remove temporary parts after each append. Then use
the existing bounded safe extraction and mandatory five-image coverage checks.
No new upload/publication permission or legal-review claim follows from importing
parts. The exact saved candidate remains unchanged.

For UI uploads, source_asset_id=draft may resolve those exact names via the
bounded authenticated read-only release listing. Require the exact tag, unpublished draft state and
owner as release author; reject missing/duplicate filenames and still validate
every asset uploader/state/size/ID and the explicit ordered SHA-256 list. Record
the resolved numeric IDs. This creates or publishes no release and adds no
Contents-write permission; explicit numeric selection remains available.


## Portable identity and corrected tooling supplement (live qualification amendment)

Independent review read all ten retained image metadata sets. Published0.1.1
producer IDs are containerd descriptor digests; hosted0.1.2producer IDs are classic
config digests. Those producer IDs cannot be one universal daemon identifier.
The original0.1.2installation archive also retains the pre-fix validator, so
current-main-only acceptance would ship an installer that rejects its own build.

Engineering choice for the owner's preserved-tag/build-once packaging goal:
retain all frozen runtime/source bytes and represent producer identity separately
from observed execution identity. A shared proof must hash-check the exact raw
config and descriptor chain and require ordered diffIDs, complete runtime config,
platform and release labels. Accept only a config/descriptor ID proved by the
exact archive or pulled digest. Execution selections use the actual validated
daemon IDs; source/release evidence and stable backup maps retain producer IDs.
The legacy online local_id field remains a recorded producer ID, not a universal
Docker-store identifier. Online packages additionally carry small original
archive descriptor proofs so both acquisition forms remain independently bound.

At finalization, export an allowlisted corrected operator supplement from exact
trusted main. Its manifest binds that distinct maintainer revision, original
candidate/source identity and per-file hashes; the final release/source index
bind the supplement bytes, without a circular final-manifest hash. Include its
identical first-party source from trusted Git in source delivery. Keep original
installation.tar.gz as frozen application source. Both downloads must expose and
qualify the corrected supplement as their actual operator entry point. Runtime
mounted files remain identical to the tagged build. No new candidate build or
3GBsource intake upload is required; no new token permissions or publication
approval are implied. Final exact qualified inventory remains owner-reviewed.


Private draft source intake can use a short-lived download capability secret
`RATEFREAK_REVIEWED_SOURCE_DOWNLOADS`, supplied only to the sources step. The
owner CLI verifies the uploaded asset metadata, obtains file-specific GitHub
release-asset HTTPS links and stores a bounded manifest with at most2hours
validity. The job receives no reusable owner token and keeps Contents read.
Only fixed GitHub release-asset hosts and redirects are allowed; owner/version/
asset size/state/IDs and explicit input hashes still gate all bytes. Expired or
wrong manifests fail; there is no privileged-token or public-release fallback.
Remove the temporary secret after the import run. The ordinary published-asset
path remains unchanged when this secret is absent.

### Shared-daemon local aliases

Online activation uses `ratefreak-ROLE:online-<64 hex registry manifest digest>`
for local Docker aliases. Published tags and frozen producer tags remain unchanged
in release evidence. This supersedes the canonical-local-tag requirement above:
version tags belong to offline acquisition, and actual aliases are stored only in
protected execution selections. All five aliases are checked before any change.
Separate instances can restore offline on a daemon that already holds an online
serialization without inheriting another instance's identity authorization.
Cross-mode compatibility means equal producer maps, raw config and ordered layer
identities; observed daemon IDs may differ by serialization.

The final public inventory also requires `operator-acquisition.json`, outside the
final manifest to avoid a hash cycle. It binds the completed manifest, tool metadata,
execution proof and all five observed/producer identities after the exported CLI
successfully runs `verify` and `load-release`. The online live qualification gate
must likewise run the extracted `pull-release` CLI; adapter tests and anonymous
pull/inspect alone cannot establish that coverage.
