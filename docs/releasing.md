# Versioned releases and announcements

## Current artifact policy

The owner's [release artifact policy](release-artifact-policy.md), adopted
2026-12-31, applies to 0.1.8 and subsequent releases: publish only the small
online installer, checksums and essential verification/licensing metadata.
Do not upload large source-intake parts, dependency-source packs or runtime image
archives, including to drafts. Runtime images continue to be acquired from GHCR.

The source-upload procedures below describe the existing implementation and
historical releases. They are superseded for new uploads by this policy; do not
dispatch `operation=sources` for 0.1.8 while it still uploads those assets.
The implemented publisher requires source-pack URLs and a completed receipt, so
installer-only publication needs a reviewed source-delivery and tooling change.
Do not fabricate a receipt or disable validation to bypass that requirement.

[v0.1.7](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.7) is public and
latest. The Linux amd64 online installer is **3,870,513 bytes**. Fresh HTTPS
installation and a **0.1.6 → 0.1.7** online upgrade passed. All **27** published
assets passed anonymous download and SHA-256 verification (23 canonical assets
plus four retained source-intake parts).
See [current release evidence](release-evidence/2026-12-22-release-0.1.7/README.md).

Historical release receipts retain their original scope. The v0.1.2 publication
and packaging records remain at [publication](release-evidence/2026-12-02-online-only-publication/README.md)
and [qualification](release-evidence/2026-12-02-online-only-packaging/README.md).

## Next release: 0.1.8 (preparation)

Root `VERSION` and `web/package.json` select unreleased 0.1.8. The
[draft notes](releases/0.1.8.md) describe Discogs, catalog sorting, persistent
login and outstanding gates. Published 0.1.7 remains the stable release.
`online_upgrade.py` now pins its exact installer as the next upgrade baseline:
3,870,513 bytes, SHA-256
`b847dde6f803b24113c51a46c70bc35614dc14ef5186d594cdd4406d5d07364d`,
application revision `b57383e8c416ad248a52c5f2ac4b5c80bf81f76b`.

Preparation and promotion are merged. Frozen tag `v0.1.8` identifies
`3f1f3598007bef6ad80d424b77141b24b883ef27`; official staging passed all 15 checks
and 924 backend tests. See the [candidate review](release-evidence/2026-12-31-official-0.1.8/README.md).
Local image-bound source validation passed, but the owner declined the 6.21 GB
source-intake upload. The draft has no assets. Resolve the delivery/tooling change
under the current policy before exact-installer qualification and publication.

## Promote tested changes

`main` remains the default branch. Contributions target `develop`; explicitly
select it as the pull request base. After testing the integrated
changes, open a pull request from `develop` to `main`, wait for required `verify`
CI and resolve review conversations, then use **Create a merge commit**. Preserve
the shared history of these branches; do not squash or rebase release promotions.
Bring any urgent `main` fixes back into `develop` through a merge pull request.
See the [contribution workflow](../CONTRIBUTING.md#integration-and-releases).

Tag the accepted application revision on `main` and follow the qualification and
publication steps below. Manual release workflows must still be dispatched with
`--ref main` so the release branch is explicit. Merging a pull request
does not publish a release or update any self-hosted server.

## Versions and frozen images

Root `VERSION` is authoritative and matches `web/package.json`. Preserve the
existing `v0.1.2` tag, application revision
`b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3`, migration and all five public image
digests. [The retention inventory](release-evidence/2026-12-02-online-only-packaging/source-retention.json)
records their exact mappings, index and seven dependency pack hashes. A tooling
change creates new packaging/source identities; it does not rewrite application
identity, rebuild images or amend frozen evidence.

The native `online-release.json` is format 2, kind `online-release`. It binds
three application images, two reference images, exact operator files, source
reference, notices and historical provenance. `online-files.json` closes the
installer file inventory. No runtime image archive or installation manifest is
part of the installer. `SOURCE_REVISION` identifies the app, while
`MAINTAINER_REVISION` identifies the exact operator Git export.

The operator acquires all five immutable registry digests and resolves verified
configuration, platform, ordered layers and local Docker identities. It checks
all existing targets before acquisition/selection. Backup compatibility retains
the original producer identities. Changes to image-contained entrypoints,
maintenance code or runtime mounts require image qualification; this packaging
change preserves all eight runtime file identities.

## Hosted delivery without paid storage

Use the owner-dispatched `release-registry.yml` from trusted current `main`.
The repository must be public, the actor and triggering actor must both be the
owner, and `RATEFREAK_FREE_DELIVERY_VERIFIED_UNTIL` must contain a reviewed ISO date
within seven days. Recheck current [Actions](https://docs.github.com/en/billing/concepts/product-billing/github-actions)
and [Packages](https://docs.github.com/en/billing/concepts/product-billing/github-packages)
terms and account controls before setting that attestation. Keep the owner's
$0 stopping budget, standard `ubuntu-24.04` runners, no persistent Actions caches,
and no large Actions artifacts. The code checks the attestation and admission
conditions; it cannot enforce account billing controls itself.

Each producer retains only `producer-receipt.json`, at most 4 KiB, in its named
14-day Actions artifact. Consumers authenticate the independent receipt against
the exact immutable GHCR digest, run, repository and workflow revision. An
expired/missing receipt blocks consumption. Large retained image/source inputs
remain in GHCR; the small source/publication envelopes contain no dependency
payload. Authentication uses the ephemeral Actions token and temporary Docker
configuration. No workflow publishes a GitHub release or moves a Git tag.

All registry dispatches use the existing measured format-1 `storage_profile`:
`measurement` (revision/method/measured_at), `candidate_bytes`, `source_bytes`,
`baseline_bytes`, and `build_workspace_bytes`. Values are measured nonnegative
bytes; candidate/build workspace values are positive. Existing conservative
capacity policy/headroom remains. `baseline_bytes` is retained as a storage
profile schema field, not an upgrade-baseline requirement. Use existing measured
evidence for this unchanged candidate. Do not rebuild it to obtain another
measurement. Routine installer publication additionally has a 25 MiB metadata
budget. The source operation needs room for retained packs and verification.

## Separate source operation

`operation=sources` is the sole full dependency-source operation. Supply the
original qualified `candidate_digest` from the retention inventory. The operation:

1. Authenticates the original immutable qualification and its independent producer
   receipt, restoring its small metadata and descriptor proofs.
2. Exports the current trusted workflow Git commit's operator, refusing changes
   to frozen runtime mounts. Creates a separate deterministic tooling-source tar.
3. Adopts the original image mappings and validates their existing pinned public
   descriptors without pushing or rebuilding any image.
4. Restores the original seven pack files once, checks the unchanged index,
   byte sizes and hashes, then runs the existing full source validator. Native
   build/relink inputs, notices, patches and original tooling remain unchanged.
5. Checks every destination name before uploading. Reuses exact draft assets;
   conflicts fail without replacement. Uploads absent assets only to the existing
   version draft. No historical asset is deleted.
6. After uploads succeed, stages a small `sources` envelope containing the native
   online seed, source metadata/receipt and original qualification reference.

Only this registry-workflow job has `contents: write`, guarded by exact
`operation=sources` plus the owner/public/main admission. Stage and installer publication keep
`contents: read`. All three producer jobs may write their own GHCR envelopes.

The separate draft assets are `sources-manifest.json`, every indexed
`dependency-sources-NNN.tar.gz` file, `delivery-tools.json`,
`delivery-tools-source.tar.gz`, `source-reference.json`,
`source-delivery-receipt.json`, `DEPENDENCY-SOURCES.md` and `SOURCE-SHA256SUMS`.
The receipt binds candidate/image identities, exact index/reference/operator
hashes and every source asset's size/hash/final URL. `access_mode` records
`authenticated-draft`; it does not prove anonymous public access. Current tools
are separate sources, so the immutable dependency packs never need repacking.

A source reviewer uses the matching online installer's verifier:

```bash
python3 deploy/release/bundle.py verify-sources /path/to/source-downloads
```

The existing validator checks every pack, canonical member, coverage record,
inventory snapshot, original source/notice hash and native sidecar. This checks
closure against the declared original inventories, not a new license audit or
independent binary analysis. Missing corresponding sources remain blocking.

## Routine small installer publication

Use `operation=publish-online` with the completed `sources_digest` and explicit
owner-approved `approved_source_receipt_sha256`. It authenticates the source
operation, rejects payload-bearing/oversized envelopes before fetching them,
and checks the completed receipt before any runtime descriptor access. It reads
all five already-published pinned descriptors and refuses any mapping change.

It deterministically archives the prepared native tree without dependency-source
access. The small publication contains the archive, matching extracted native
tree, source metadata and receipt, `registry-receipt.json`,
`packaging-qualification.json`, `SHA256SUMS`, and internal
`online-publication.json`. It never fetches, unpacks, repacks or uploads dependency
source payloads. `online-publication.json` indexes exact retained files and is
not self-indexed. Its full extracted tree is review/qualification staging, not
an additional public download.

The packaging sidecar binds the final installer document, current operator,
source reference/index/receipt, five image mappings and both immutable producer
proofs. Its static checks are not hosted acceptance. Original app receipts are
provenance; changed tools need their own exact-installer receipt. The sidecar is
external to avoid an indexed document hashing itself through a cycle.

```bash
python3 deploy/release/bundle.py verify-online /review/online
python3 deploy/release/bundle.py verify-online-publication /review/online-publication
```

A fresh anonymous registry gate then exercises the exact exported acquisition CLI
and complete five-image digest pulls. It has read-only permissions. Source asset
uploads do not occur in that gate. Offline finalization, combined publication,
public image tars and previous experimental-release baseline inputs are retired.
Private candidate image tars remain only for initial build/review transport and
original qualification evidence; they have no operator loading command.

For a genuinely new app-image candidate, `operation=stage` builds private review
inputs from the exact existing reviewed tag, verifies source and exports its five
image archives. Candidate output is private review material. This v0.1.2 adoption
requires no new build or complete CI run; the source operation currently pins
its original qualified candidate from the retention inventory.

### New application releases

For v0.1.3 and later new candidates, prepare reviewed image-bound source materials
after inspecting the staged component inventories, notices and serialized image
layers. Preserve historical review files under distinct names. Leave
`delivery-tools.json` and `delivery-tools-source.tar.gz` unassigned in the intake:
the source operation adds the exact current native operator under those names.
Rebind the web native sidecar only after verifying its binary/profile identity.

Upload the reviewed intake to the existing version draft using the bounded
`reviewed-source-materials-<VERSION>.tar.gz[.partNNN]` convention. Commit
`docs/releases/<VERSION>-inputs.json` with exactly `format: 1`, `version`,
`revision`, `candidate_digest`, and ordered `source_assets` records containing
string `id` and `sha256` fields. Those identities are checked before source
acquisition or publication. Dispatch `operation=sources` with that candidate
digest and matching tag/storage profile.

The new path authenticates the candidate producer, verifies its complete archive
closure and reviewed source materials, exports the current native operator,
packages dependency sources, checks all five registry destinations before pushing
absent exact images, and constructs an online-native installer tree. It uploads
the separate source assets and retains a small authenticated `sources` envelope.
Historical v0.1.2 adoption is unchanged. The packaging record preserves the actual
`candidate` build provenance; it never relabels it as historical `qualified`
application evidence. Application acceptance remains pending at this stage.

Run `publish-online` using the completed source envelope and reviewed receipt
hash, then the exact-installer acceptance workflow. v0.1.7 passed fresh synthetic
application acceptance and a nonempty online-to-online upgrade from the exact
published v0.1.6 installer, preserving original database rows, artwork and keys. The
upgrade baseline is explicitly pinned in `online_upgrade.py`: published v0.1.7
for the pending v0.1.8 qualification. The completed v0.1.7 qualification used
v0.1.6, and v0.1.6 used v0.1.5. Review the baseline for each subsequent release.
Publish the GitHub release only after
the actual installer and upgrade receipts pass, then verify public asset hashes.

## Online operational qualification

Dispatch `release-acceptance.yml` with exact `publication_digest`,
`installer_sha256`, and `source_receipt_sha256`. It authenticates and downloads
only the small publication, verifies the two owner-approved hashes, extracts the
actual installer, and executes its CLI for initialization, five-image acquisition,
preparation, explicit migration, start and status on a disposable standard runner.
It checks HTTPS setup readiness through an ephemeral operator-managed Caddy
endpoint using the documented external-ingress path. No local app containers,
image rebuilds or browser/provider matrix is part of this packaging gate. For
v0.1.3 and later, the application job also runs fresh application acceptance and
a nonempty online-to-online upgrade from the pinned published baseline (v0.1.7
for pending v0.1.8; historical v0.1.7 used v0.1.6, v0.1.6 used v0.1.5
and v0.1.5 used v0.1.3),
checking database rows, artwork and keys. Review the pinned baseline before
using this gate for another version.

A separate `draft-sources` job first downloads and hashes each final draft source
asset once, deleting each payload afterward. GitHub limits draft release listings
to push-capable access, so that job alone has ephemeral `contents: write` within
this workflow. Its named policy requires the exact owner/public/main guard and
allows only guard/source-read/summary commands; it performs GETs and cannot start
applications through its selected operation. No persistent account-token secret
is introduced. The following startup job has only read permissions and runs on a
fresh standard runner after source verification succeeds. See GitHub's
[draft listing permission](https://docs.github.com/en/rest/releases/releases#list-releases).
The source check never unpacks/recompiles/repackages those sources or uploads
large test artifacts. A source download failure keeps qualification incomplete.
Public summary receipts bind exact installer/operator/source hashes and record
bytes, elapsed time and access mode. Anonymous source URL/hash verification
passed after owner-authorized v0.1.2 publication; see the publication record above.
The `release-public-downloads.yml` workflow currently selects the checked-in
v0.1.2 inventory. For another version, call `public_downloads.verify` with that
version’s reviewed final asset inventory and retain its result. It streams final
public URLs without download credentials and verifies byte counts and SHA256 hashes.

Retain prior fresh/browser/recovery run `46978773377` and upgrade run
`46977979852` at their original application/operator scope. The new native
selection preserves producer identities and migration/backup semantics; focused
unit checks cover moved helpers, fifth-image refusal and recovery identity.
The hosted gate proves the recorded packaging/operator behavior; new-version
application and upgrade acceptance is recorded separately from historical proof.
Other Docker-store, live-provider and capacity coverage remains bounded by its
original evidence.

## Publication checklist

- Verify the source operation's completed receipt and exact dependency-pack
  inventory. Review the exact new installer, tooling-source and publication hashes.
- Verify successful anonymous runtime acquisition and exact-installer hosted
  startup plus authenticated draft source downloads. Record retained versus new
  evidence and remaining coverage limits.
- Keep the final installer archive, `SHA256SUMS`, packaging sidecar, source metadata
  and separately uploaded source assets on the selected version’s draft. Do not
  upload internal extracted trees or review envelopes as public downloads.
- Confirm draft status and review the exact asset inventory. Publish only with
  the owner’s authorization; an existing instruction to publish covers this step.
- After authorized publication, check all final source URLs anonymously with
  hash closure. Do not claim public source availability from a draft receipt.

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
