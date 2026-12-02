# Versioned releases and announcements

RateFreak is distributed for single-host Linux amd64 self-hosting. The maintainer
prepares a candidate, reviews its exact artifacts and publishes only after the
project owner authorizes publication and the independent release gates are closed.
The normal CI workflow is read-only. The separate owner-dispatched registry workflow can stage review data and push explicitly approved images; it never publishes a GitHub release or pushes Git tags. Hosted execution of the new delivery path is still unqualified; the implementation branch has not run it.

## Versions and development builds

Root `VERSION` is authoritative. Keep the base version in `web/package.json`
aligned. API/web/tools embed one version and full source revision; official
candidate preparation requires a matching clean existing `v<VERSION>` tag.
Developer builds are visibly nonofficial. Extracted source installation archives
include generated `SOURCE_REVISION` provenance and remain nonofficial when rebuilt
without Git metadata. Runtime environment settings cannot
change compiled installed identity. Read the pre-1.0 compatibility rules in
[release notes](releases/README.md).

Source builds use `ratefreak-{api,web,tools,postgres,caddy}:local`. Downloaded bundles
load versioned local tags together; they require no registry credentials. Install
only downloads obtained from the project's verified GitHub release. Checksums
prove byte agreement with a manifest, not the identity of its publisher.

## Complete reference image set

New candidates deliver API/web/tools plus patched PostgreSQL and Caddy images;
see [ADR 0023](adr/0023-patched-reference-images.md). The application `images`
map remains three-role; `reference_images` contains exactly PostgreSQL/Caddy.
`built-reference-images.json` and `reference-inventory.json` bind actual package,
Go module/toolchain, executable and original notice evidence to those two IDs.
Every image archive and both reference notice archives are included in the
artifact hash manifest. All five archives, labels, Linux amd64 identities and
existing-tag conflicts are checked before selecting the new set. Source builds
select the complete set only after every build and inspection succeeds.

Official hosted preparation disables build cache for every stage and pulls each
pinned base. It refuses existing version tags. If an unpublished candidate needs
replacement, first preserve its exact archives and IDs, retain dated backup image
tags, and explicitly retire its old local version tags; never force the loader to
overwrite a tag or replace any published artifacts. Finalization still reuses
accepted archives without building again.

## Verification and candidate preparation

Run `python3 deploy/release/verify.py --report-directory /new/path/verification`.
It runs restored backend/real PostgreSQL suites, frontend tests/lint/typecheck/build,
operator/release/compliance suites, Release publish and model consistency. Backend
TRX files must show executed tests without skips. Raw logs/TRX stay local and may contain machine paths. Export only the allowlisted
public summary with `--public-report-directory /new/path/public-reports`; Actions
uploads and candidate report archives contain summaries, not raw logs or TRX.
Instance secrets, storage, keys and backups do not belong in reports.

Release builds use the owner-dispatched **Stage and publish approved registry
images** workflow described below. The legacy **Prepare release candidate** job
is disabled before runner allocation and no longer uploads candidates to Actions
artifact storage. Use a new version greater than 0.1.1; published versions and
assets are immutable.

Image-bound source review happens after the initial build. An incomplete candidate
retains exact archives and `candidate-manifest.json`; it has no installable
`release-manifest.json`. GHCR staging preserves those bytes by manifest digest.
Finalization reuses them with `--resume` behavior and never builds replacement
images. Complete source coverage and fresh/upgrade acceptance remain mandatory.
Do not use the historical artifact-ID inputs or the previously proposed missing
`release-source-materials.yml` workflow for the new path.

Preparation verifies source, builds API/web/tools, checks reviewed image-bound
source materials, runs disposable HTTPS acceptance and collects compressed image
archives, a tracked-source installation archive, release notes, notices, source
materials, verification reports and a SHA-256/size manifest. The official build context is exported from the one selected Git commit; ignored
local files are never Docker build inputs. Output paths are new;
existing candidates are never overwritten. Retain the exact accepted bytes. Finalization requires separate fresh-install
and upgrade acceptance. For 0.1.0 the upgrade baseline is pinned source revision
`9cc808a`; later versions require the preceding published stable bundle supplied
with `--baseline-bundle` (from retained GHCR content or exact published release assets). The
maintainer verifies that this retained bundle matches the published release.

Missing source material or failed acceptance returns nonzero and must remain an
incomplete candidate. `built-images.json`, `candidate-manifest.json` and diagnostic archives are not an
installable release; publish only the completed upload inventory in `downloads/`. Keep expanded `release/` staging for full verification. GHCR review envelopes are retained content, separate from approved runtime
version references and GitHub releases. Large release payloads never use Actions storage. Each successful producer retains only a JSON receipt of at most 4 KiB in a strictly bounded Actions artifact for 14 days. Hosted workflow success must be verified on GitHub separately.

## Hosted delivery without paid storage

The owner requires $0 service charges. Standard GitHub-hosted Ubuntu runners are
free for public repositories; GHCR container storage and bandwidth are currently
free. These are service policies, not permanent guarantees. Before enabling this
path, recheck [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
and [Packages billing](https://docs.github.com/en/billing/concepts/product-billing/github-packages).
Verify the repository is public, use standard `ubuntu-24.04` only, and configure
account billing budgets to **stop usage when the budget limit is reached** for
billable Actions/Packages usage. Notifications alone do not stop spending. The
ordinary CI workflow still retains small reports; account-level blocking must
cover its shared storage allowance too. If GitHub cannot enforce the required
zero paid usage for this account, stop here. Never enable a larger runner, paid
storage, persistent cache, or a local release-build fallback.

After checking those controls and current GHCR pricing, set repository variable
`RATEFREAK_FREE_DELIVERY_VERIFIED_UNTIL` to an ISO date no more than seven days in
the future. Leave it unset until that review is complete. Empty/expired values,
private repository visibility, nonowner actors/rerun actors, non-main dispatches,
and a workflow revision different from current main all block delivery. This
variable is an expiring maintainer attestation; the code cannot query or enforce
GitHub account billing settings itself.

Create/link `ratefreak-review` and the five `ratefreak-{api,web,tools,postgres,caddy}`
GHCR packages to this repository, grant its Actions token package access and set
visibility to **public**. First pushes may create private packages. Public GitHub
repository visibility does not make packages public. Review package settings;
never rebuild or relabel accepted images to establish repository linkage.
Workflow authentication uses only ephemeral `GITHUB_TOKEN`, with credentials
passed on stdin into a temporary Docker config removed on exit. See GitHub's
[Container registry setup](https://docs.github.com/en/packages/working-with-a-github-packages-registry/working-with-the-container-registry).
No registry credentials are needed on the owner's PC.

If no historical build peak exists, run **Measure release build storage**
(`release-measurement.yml`) manually from current `main` first. It needs no tag,
storage profile or package setup. It uses the same owner/public/main and recent
free-delivery attestation checks, with read-only permissions. It verifies source,
builds the five existing Dockerfiles without cache on the standard runner, and
exports temporary archives. Measurement images have run-specific names and
`official=false`; they are discarded with the runner and cannot be promoted to
a release. No image/source payload or Actions artifact is uploaded.

The run summary contains JSON of at most 32 KiB: source revision/run identity,
archive sizes, elapsed time and initial/minimum free space on each distinct
filesystem containing checkout, runner scratch or Docker data. Sampling runs
once per second and includes builder creation/cleanup; sampled peaks are lower
bounds. Below 2 GiB free on any monitored filesystem, the supervisor stops the
worker process group. This is an emergency reserve, not an estimated release
budget. The worker deadline is 80 minutes inside the 90-minute job. Cleanup
removes only its owned builder/scratch. The ordinary runner discards remaining
temporary images when the job ends. Failed/timed-out runs retain an incomplete
summary where possible and never count as successful measurements.

Copy the summary into dated release evidence after inspecting it. It measures
the build/verification/export workload only: reviewed-source expansion, final
download packaging and baseline/operational acceptance still need their own
measurements. It deliberately sets `complete_capacity_profile=false`; do not
paste this report into `storage_profile` or claim full runner qualification.
Keep existing version tags immutable. The trusted main driver may build a
reviewed ancestor tag when only `docs/`, `.github/workflows/`, `deploy/release/`
or the exact host archive validator `deploy/self-host/release_bundle.py` and
its regression test `deploy/self-host/test_reference_selection.py` differ; application, dependency, version and runtime build inputs must match.
It uses an isolated detached tagged checkout and the trusted main verification
driver, then removes the temporary checkout. Later maintainer tooling changes
do not by themselves require a new application version or moving a release tag.

Every registry delivery dispatch needs `storage_profile`, a format-1 JSON object with exactly:

| Field | Required measurement |
| --- | --- |
| `measurement` | Object with full source `revision`, `method`, and `measured_at` date |
| `candidate_bytes` | Measured candidate/archive and final download staging footprint |
| `source_bytes` | Measured reviewed source input, expanded content and packaging footprint |
| `baseline_bytes` | Measured preceding stable download/extraction footprint |
| `build_workspace_bytes` | Measured build context, expanded images, BuildKit and acceptance workspace footprint |

All byte fields are nonnegative integers; candidate/build workspace must be
positive. The policy adds 20% headroom to their sum and rechecks free space at
build, finalization and baseline boundaries. Use retained release measurements
and historical build peaks for the initial conservative profile; do not invent a
universal disk allowance. Missing measurements block the run. Actual hosted peak
disk/time qualification is still required before claiming the standard runner is
adequate. GC is a target, not a peak guarantee. Failure stops the run; builder
cleanup affects only its generated name and scratch, never the shared daemon or
retained outputs. Portable capacity receipts go into job summaries.

Each stage/source/finalize/publish producer writes a receipt binding its exact GHCR envelope digest, kind, version, revision and run provenance. The workflow uploads only `producer-receipt.json` (at most 4 KiB), named `delivery-receipt-RUN-ATTEMPT`, with 14-day retention. Consumers independently retrieve the unique artifact through the authenticated GitHub API and check run/repository/workflow identity plus exact receipt bytes; self-reported provenance in a different GHCR envelope is insufficient. Receipt downloads are capped at 64 KiB compressed and 4 KiB JSON. No image or source payload is an Actions artifact. These small receipts consume included Actions storage and remain subject to the account’s $0 stopping budget; an unavailable/expired receipt blocks review consumption rather than falling back to paid storage.

A previously published baseline does not depend on those expiring review receipts: its retained complete offline/online publication closure must validate against the latest stable release’s exact published checksums. Keep the retained GHCR publication digest for successors after the first combined release; the asset bootstrap supports the preceding offline layout only.

Run the workflow from current `main`, with both actor and rerun actor
`RogelioRomo`, in this order:

1. `operation=stage`: select the reviewed existing tag admitted by the ancestor/
   maintainer-only difference rule above. This
   verifies source, builds the five images once, freezes the incomplete candidate
   and streams its existing files into `ghcr.io/rogelioromo/ratefreak-review` as OCI
   blobs. The review reference is `candidate-RUN-ATTEMPT`; subsequent phases use
   the returned immutable `sha256:` manifest digest. A conflicting reference
   stops rather than overwrites. Staging is the narrowly scoped registry write
   approved by the owner on 2026-11-30; it does not approve runtime publication.
2. Review the image-bound corresponding sources and notices. Manually provide an
   owner-uploaded GitHub release asset named
   `reviewed-source-materials-VERSION.tar.gz`, containing flat regular reviewed
   source files with `coverage.json` and `reference-coverage.json`. This intake
   reuses GitHub release assets to avoid paid Actions storage. Uploading or
   publishing that asset is a separate owner action; this workflow never creates
   a release or uploads release assets. `operation=sources` takes its exact
   `source_asset_id` and explicitly reviewed `source_asset_sha256`. For a gzip tar
   larger than the per-asset limit, split its bytes into parts named
   `reviewed-source-materials-VERSION.tar.gz.part001`, `.part002`, etc.; each
   part must be below 1.9 GB. Supply up to 32 ordered comma-separated IDs and
   corresponding ordered SHA-256 values in those same two fields (no spaces).
   Alternatively set `source_asset_id=draft`: the read-only lookup searches the authenticated release listing and selects the
   exact versioned filenames from the owner-created unpublished draft for that
   tag. The same explicit SHA-256 list remains required. Published/wrong-owner/
   wrong-tag drafts, missing or duplicate names, and bad per-asset ownership
   still fail. The importer preflights all parts, checks each hash, reassembles the archive
   and checks owner,
   size, hash and safe extraction, then returns a `sources-RUN-ATTEMPT` GHCR
   digest. Merely importing evidence does not establish legal clearance.
3. `operation=finalize`: provide exact `candidate_digest` and `sources_digest`.
   Provenance must match successful owner-dispatched main workflow attempts in
   this repository. Optional `baseline_digest` identifies a completed retained
   GHCR candidate; otherwise the first run downloads the preceding stable
   offline assets from this repository's release page. The baseline must match
   the latest stable version and its published checksums, with full source
   verification. Finalization loads existing archives, runs fresh and nonempty
   upgrade acceptance, and stages `qualified-RUN-ATTEMPT`. Review its digest and
   the reported SHA-256 of `downloads/publication-files.json`.
4. `operation=publish-online` is the normal online delivery path (owner-approved
   split, 2026-12-02). Provide the qualified `candidate_digest` and exact
   `approved_inventory_sha256` reviewed after finalization. The driver restores
   only hash-bound qualification/operator metadata and the approved inventory.
   It checks all five registry descriptors/configs before writes, reuses matching
   versions without pulling their layers, and fetches an image archive only when
   that role is absent. It never rebuilds. Phase timings and transferred metadata
   bytes are reported. The small publication envelope contains `online/`, its
   installer archive, `SHA256SUMS`, a runtime receipt, and `source-downloads.json`.
   The latter binds separately retained offline/source assets to their original
   qualified envelope and approved `downloads/publication-files.json` inventory.
   Sources and offline archives are prepared in `finalize`, and are neither
   restored nor repackaged in normal online publication. Keep those immutable
   assets available separately; verify usable source/offline links at final
   GitHub release review. No licenses, notices or source material are deleted.
   `operation=publish` retains the legacy full combined offline/source workflow
   for explicitly requested combined delivery. Both operations emit a
   `publication-RUN-ATTEMPT` digest and never create a GitHub release.
5. A separate fresh read-only job uses an empty Docker config and an anonymous
   GHCR client for full digest pulls of all five roles. Private/missing packages,
   unavailable registries and identity differences block the gate. After first
   package creation, set visibility/linkage and repeat the same approved publish
   dispatch if needed; matching image refs are reused. A successful anonymous
   gate still leaves the full online operational qualification and owner release
   authorization required below.

Review envelopes preserve original file bytes and hashes, including complete
source/offline assets. No extra giant wrapper image or archive is built. Download
an envelope anonymously for inspection into a new directory:

```bash
python3 deploy/release/staging.py --digest sha256:EXACT_REVIEW_MANIFEST --output /new/path/review
```

The staging verifier checks bounded metadata, all blob sizes/hashes and safe
paths. It never executes candidate tooling. Downloaded provenance is corroborated
against GitHub run/attempt/repository/actor metadata by the hosted workflow; an
embedded approval claim has no authority. Keep exact review digests and approved
runtime versions. No automatic registry garbage collection is configured.

## Online operational qualification

After the anonymous registry gate succeeds, restore the exact publication
envelope to disposable hosted infrastructure. For `publish-online`, verify the
small closure with current trusted maintainer tooling:

```bash
python3 deploy/release/online_delivery.py /review
python3 deploy/release/bundle.py verify-online /review/online
```

`source-downloads.json` identifies the separately retained qualified envelope,
its original offline inventory and its source index; it is a reference, not an
assertion that source archives are inside the online installer. Restore those
separate assets only for source/offline distribution or verification. The small
envelope must not be passed to the legacy combined-publication validator.

For the legacy combined `publish` operation, verify both layouts:

```bash
python3 deploy/release/bundle.py verify-online /review/online
python3 deploy/release/bundle.py verify-online-publication /review/release --downloads-directory /review/combined-downloads --online-directory /review/online
```

The existing HTTPS acceptance harness accepts `--online-directory` instead of
`--images-json`. It acquires through the operator's five-image digest path and
records acquisition mode, anonymous status and the exact mapping alongside the
existing operational receipt. To claim anonymous acquisition, run on a fresh
runner with a newly created empty `DOCKER_CONFIG`, without registry credential
environment variables. The adapter issues all five digest pulls even when images
are already cached. Execute fresh install acceptance:

```bash
python3 deploy/release/acceptance.py --confirm-disposable --online-directory /review/online --anonymous-online --report-directory /new/path/online-fresh
```

For the real nonempty preceding stable upgrade, additionally supply the exact
published and verified baseline's `--baseline-images-json`,
`--baseline-reference-images-json` and `--baseline-identity-json`. This reuses the
existing five-image migration, synthetic-data preservation, HTTPS/session and
coordinated-backup assertions. It never substitutes a three-image or synthetic
version baseline. Invalid metadata or failed acquisition prevents the acceptance
harness from starting.

The registry workflow's anonymous job proves digest acquisition only. It does
not yet run this operational matrix automatically, and its success is not release
readiness. Before publication, retain dated allowlisted live evidence for fresh
online install, nonempty published 0.1.1 upgrade, offline no-network loading,
same-release switching both ways, backup/restore in both delivery directions,
provider-removal/erasure replay, recovery and sessions, all five IDs, source and
security review, and measured archive/transfer/installed/runner disk/time. Keep
private passwords, journals, keys and backups out of public receipts. Mark cold
or warm transfer measurements unsupported when the backend cannot report them.
Online-to-online upgrade with two genuine qualified versions remains pending
until the next real release; do not synthesize versions or reuse old evidence.

## Source-delivery evidence input

The supplied directory contains flat, regular source/review artifacts and a
`coverage.json` object with format `1` and an `images` object for `api`, `web`,
`tools`. Each image entry names its exact `image_id`, a `review_record`, `files`
(mapping artifact filename to SHA-256) and the reviewed `scopes`:

- API: `os`, `dotnet`, `nuget`, `runtime`.
- Web: `os`, `node`, `npm`, `native`, `runtime`.
- Tools: `os`, `dotnet`, `nuget`, `postgres`, `runtime`.

The review record must identify actual corresponding source/redistribution
coverage for the shipped components and their versions, including permitted
exceptions and delivery instructions. List that review record itself in `files`.
Source manifests must bind to these image IDs; an old image's sidecar cannot be
reused merely because a package version looks unchanged. Native source sidecars
are named by the web entry’s `native_sidecar` field, listed in `files`, and undergo
internal inventory, expected shipped package/component/native-binary fingerprint
and exact web-image-ID verification. Each image also supplies `components`, one
entry per scope/name/version from the generated `source-inventory.json`. Every
component needs inventoried `source_files` or an `exception` containing a reason
and an inventoried review `record`. A review markdown file alone is not source
coverage. Decisions about license obligations remain maintainer-reviewed inputs.

These checks enforce packaging identity and required review inputs; they do not
make a legal determination or prove that arbitrary supplied archives satisfy a
license. Finish the documented dependency/provider review and image source-delivery
review before supplying approved evidence. Current unresolved OS/API/tools source
work remains blocking; an empty manifest or a boolean clearance flag is insufficient.

## Reference source/license evidence

In addition to the application `coverage.json`, complete five-image candidates
require `reference-coverage.json` in the reviewed source-material directory.
It has `format: 1` and exact `postgres`/`caddy` `images` entries. Each names its
`image_id`, a `review_record`, a flat `files` SHA-256 map and `components` matching
`reference-inventory.json` by scope/name/version. Every component needs actual
`notice_files` and corresponding `source_files`, or a documented reviewed
permissive exception with an inventoried record. Review text alone cannot stand
in for sources or original grant texts. The format-2 dependency-source packs deliver both coverage records, exact inventory snapshots and every referenced source/notice file; full verification checks their bytes again. Format 1 retains its original `sources.tar.gz` contract. Historical three-image material does not cover the newly
distributed reference binaries. Collector `coverage_gaps` describe supplementary
review obligations and cannot themselves serve as clearance.

Fresh and pinned-baseline upgrade receipts must both record exact candidate `referenceImages` IDs. Format-2 upgrade receipts additionally record `baselineVersion`, `baselineRevision`, `baselineImages`, `baselineReferenceImages` and preservation checks. Baseline startup uses all five baseline IDs, then switches all five to the candidate; old three-image receipts do not qualify this transition. Qualification also rechecks collation, HTTPS, persistence,
backup/isolated restore and current erasure/TMDB/IGDB replay after runtime changes.

## Format-2 download contract

Installation-only `bundle.py verify` is an operator check, not maintainer release
clearance. Finalization must run full release verification with every source pack,
then `verify-publication` with the complete downloads directory. No skip switch or
network source lookup is available. `verify-release` defaults its source directory
to installation staging; use `--sources-directory` for separate downloads.

The public inventory contains one `ratefreak-<version>-linux-amd64.tar`,
`sources-manifest.json`, independent `dependency-sources-NNN.tar.gz` archives,
`DEPENDENCY-SOURCES.md`, standalone `installation.tar.gz` tooling and `SHA256SUMS`.
The source index inside the installation and its public copy are byte-identical.
The outer tar contains only the installation manifest closure, with zero source
packs. Source materials are sorted and grouped greedily at 512 MiB input bytes;
a larger indivisible material goes alone. Every downloadable asset must be strictly
below 1,900,000,000 bytes. Oversize output fails preparation; no byte slices are
created. Original material bytes, notices, patches and review exceptions remain.

`SHA256SUMS` covers every public payload except itself. `publication-files.json`
is internal local/CI metadata and additionally records the checksum file's final
hash. Do not publish that inventory, staging scratch or unpacked evidence files
as extra required operator downloads. The announcement must distinguish the main
installation download from optional dependency-source downloads, with the source
index, all packs, guide and standalone tooling available from the same release.

The initial 0.1.1 upgrade baseline is the exact public five-image 0.1.0 bundle,
including its reassembled sources. Keep full format-1 validation for it. Future
format-2 baselines need installation files only. Retain stopped writers,
coordinated database/artwork/key backups and independent erasure/provider policy
records throughout upgrade and recovery; follow [self-hosting](self-hosting.md#upgrade).
The initial baseline manifest is pinned to the published 0.1.0 SHA-256 recorded
in the retained publication evidence; a version label alone is insufficient.
Interrupted promotion can be resumed only after full validation of the retained
review candidate, staged release and existing downloads. No accepted bytes are
replaced. Retained format-1 five-image candidates use an explicit historical
three-application-image baseline scope; their candidate-reference preparation
workaround cannot qualify a new five-image transition. Format 2 rejects those
legacy receipts.

Fresh qualification, source/security review and owner publication authorization
are required for every newly versioned image set.

## Publication checklist

1. Close the outstanding gates in [STATUS](STATUS.md), including provider rights,
   source delivery, security/operations acceptance and maintainer notification checks.
2. Review the exact candidate revision, notes, reports, source material and manifest.
   Audit tracked files and final payloads for secrets, user data and host configuration.
3. Verify all artifact hashes and the tag/commit/image identities. Re-run acceptance
   against these exact images if the candidate changes; never rebuild accepted bytes
   during publication. Keep the candidate and verification records durably.
4. Obtain explicit project-owner authorization to publish this exact release.
5. Run `verify-publication` against the retained installation staging and downloads. Create a GitHub release using the existing matching tag, readable release notes
   and exactly the files indexed by `downloads/publication-files.json`. The local inventory is not uploaded. Mark prereleases
   correctly; use GitHub's latest designation only for the intended stable release.
   Do not reuse a published version or silently replace its artifacts.
6. Check anonymous access and downloaded hashes/sizes for every uploaded payload, including every source pack and standalone tooling archive. Check installation instructions and subscriber notification behavior. Record publication evidence.

For `0.1.0`, `sources.tar.gz` exceeds GitHub's 2 GiB per-file limit. Publish its
two byte slices with `transport-manifest.json`, `SHA256SUMS` and
`DOWNLOAD-INSTRUCTIONS.md`. Verify that concatenation reproduces the original
manifest-listed archive exactly. Every other manifest-listed artifact and the
original `release-manifest.json` are uploaded unchanged. Consumers must reassemble
the source archive before bundle verification/loading. This is transport
splitting, not a replacement candidate or a change to the qualified payload.

Publishing the GitHub release announces availability. Operators can subscribe on
the repository using **Watch → Custom → Releases**, then configure GitHub/email
notifications in their account. No RateFreak mailing list or user email delivery
is introduced. See [GitHub release documentation](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).

## Administrator update awareness

Set `RATEFREAK_UPDATES_ENABLED=true` in the operator command's environment (or set
`Updates__Enabled: 'true'` in the protected API Compose override), then recreate
API containers through the reviewed maintenance procedure. An example env file is
documentation; it is not automatically loaded by Python or the API. Disabled is
the default, and manual checks are disabled too.

Current administrators see **Updates** in the moderation navigation once their
access is verified. The page shows installed identity, latest stable version,
check times and release/upgrade links. The server checks lazily, caches success
for 24 hours and coalesces concurrent requests. Explicit checks share a five-minute
minimum interval and longer upstream retry delays. A missing release, network
failure or stale result is explained without falsely claiming current software.
Development/custom builds do not receive a trustworthy upgrade verdict.

Only the API contacts the fixed public GitHub endpoint, without credentials. GitHub
sees the server network address and product version; no account identifiers,
instance origin or provider credentials are sent. There is no browser request to
GitHub, automatic package download, installer or notification-inbox event. The
operator follows the [manual upgrade procedure](self-hosting.md#upgrade).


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

### Portable operator supplement

For 0.1.2 and later, finalization exports the allowlisted host tools from its exact
trusted main commit into `delivery-tools.tar.gz` and `delivery-tools.json`. It
retains the tagged app revision, producer image IDs and original installation
archive. All runtime-mounted files must equal the original archive byte for byte.
The matching first-party source archive is included in the dependency source
index. The supplement and metadata are standalone checksummed downloads and
required members of the offline and online inventories.

Qualification executes the exported operator module after checking every file
against that Git export. Fresh and upgrade receipts bind its maintainer revision
and metadata hash, and `execution-identities.json` binds the original producer
IDs to the proved daemon IDs. This handles classic and containerd ID forms
without rebuilding images or moving tags. A successful unit suite does not
replace the hosted installation and upgrade checks or final owner approval.

After the final offline manifest exists, finalization runs the distributed
`bundle.py verify` and `ratefreak.py load-release` commands on a new disposable
instance with writers stopped. `operator-acquisition.json` binds the exact final
manifest and both identity maps; it is required in the public inventory outside
the manifest, avoiding a circular checksum. The anonymous hosted gate additionally
runs the distributed online `verify-online` and `pull-release` commands with a
fresh Docker credential directory and records their five-role selection. These
acquisition checks do not start, migrate or qualify the running application.
