# Smaller installation downloads for 0.1.1

Date: 2026-11-28. Updated: 2026-11-29. Status: implementation requested by the owner; new release qualification pending.

## Intent and measured baseline

Operators should download only what they need to install and run RateFreak.
Matching third-party dependency sources must remain publicly obtainable and
fully verified before publication, without becoming an operator prerequisite.

The published 0.1.0 manifest indexes 4,207,841,566 bytes: 3,266,796,459 bytes in
`sources.tar.gz` and 941,045,107 bytes in other artifacts. Excluding dependency
sources reduces that measured installation payload by approximately 78%.
This is a baseline, not a promised byte count for future rebuilt images.

The owner requested a next-release plan after discussing this separation.
The owner requested implementation on 2026-11-29. The schemas, archive layout and size thresholds below are the implementation contract.

## Approaches and proposed decision

1. Make source checks optional in the existing format: smallest code change, but
   changes the meaning of published format-1 validation and makes skipped release
   evidence too easy. Reject this approach.
2. Version the installation format and separately verify linked source delivery:
   preserves old releases, keeps installation offline, and keeps full publication
   checks mandatory. Recommend this approach.
3. Move distribution to a registry or external source hosting: adds hosting,
   authentication and retention concerns without being necessary for this change.
   Defer this approach.

Scope is a 0.1.1 packaging/tooling change. Existing application behavior,
five-image selection, migrations and operator security contracts stay intact.
Do not mutate the public 0.1.0 tag, assets, manifest or qualification receipts.
Implementation is authorized by the subsequent request; publication still requires separate explicit owner authorization.

## Operator experience

Publish one main download named `ratefreak-0.1.1-linux-amd64.tar`, with its SHA-256
in `SHA256SUMS`. Use an uncompressed outer tar because it contains already
compressed image archives. Its sole root directory is
`ratefreak-0.1.1-linux-amd64/`; it contains the installation manifest and exactly
the files indexed by that manifest, including the small source index below.
The existing `installation.tar.gz` inside remains the application source/operator
tooling archive; distinguish it from third-party dependency-source downloads.

Operators verify the outer archive hash, extract it, extract the inner
`installation.tar.gz` into a separate source directory, and use that source's
`deploy/release/bundle.py verify` and operator `load-release` commands against the
expanded installation directory. Configuration and explicit migration/start steps
continue through the existing operator commands. No automatic downloader,
network lookup, registry login or source-archive extraction is needed to verify
or load the installation. Docker imports retain exact-ID and tag-conflict checks.

The approximate payload is today's 941 MB plus small metadata/outer tar overhead.
All five images, runtime notices, inventories, release notes, verification reports
and acceptance receipts remain required. This change does not remove notices or
strip checks merely to reach a size target.

## Installation manifest format 2

Keep `release-manifest.json`, increment `format` from 1 to 2, and retain current
identity, stage, application/reference image maps and `files` entries. A verified
format-2 manifest indexes exactly the required non-source artifacts plus
`sources-manifest.json` and the explicit baseline identity/reference evidence described below; additional indexed files, including dependency-source archives or transport slices, are rejected.

`sources-manifest.json` is required locally and hash-bound by `files`. Its version,
full source revision, platform and exact five image IDs must match the installation
manifest. Operator verification checks this small index and all installation
evidence; it never reads or fetches the source archives named by the index.

Format-1 verification and loading retain their current behavior, including the
required full `sources.tar.gz` check. The new tooling must accept the published
0.1.0 bundle as an upgrade baseline. Unknown formats and incomplete review
candidates still fail closed. Format-2 review candidates keep their separate
`candidate-manifest.json` and `stage: review`; source index/acceptance requirements
apply when finalizing into `stage: verified`.

## Separate dependency-source delivery

Publish `sources-manifest.json`, `DEPENDENCY-SOURCES.md`, and standalone archives
named `dependency-sources-001.tar.gz`, `dependency-sources-002.tar.gz`, etc.
Include their hashes in `SHA256SUMS` and present them in a separate source-download
section of the GitHub announcement. The index inside the installation and the
separately downloadable index must have identical bytes.

Source index schema: `format: 1`, `kind: dependency-sources`, `version`, `revision`,
`platform`, `images` and `reference_images` (role-to-image-ID maps), `files`
(archive name to SHA-256/bytes), and `materials` (original flat material name to
archive name, tar member path, SHA-256 and bytes). `coverage_file` is `coverage.json`
and `reference_coverage_file` is `reference-coverage.json`; both must be indexed
materials. Each material's canonical member path is `sources/<original-name>`.
There is no index hash back to the runtime manifest, avoiding a circular hash.
Also include the exact `source-inventory.json` and `reference-inventory.json` as
indexed materials. These small snapshots let source-only verification check
coverage against declared shipped components without downloading runtime images.
Full release verification must compare them byte-for-byte to the installation's
inventories. Reject collisions with these reserved material names unless the
existing material bytes are identical.

Retain current reviewed source payloads, patches, build instructions, provenance,
coverage records and exceptions. Reuse each distinct reviewed material filename
once; conflicting same-name contents remain an error. Do not remove coverage or
rewrite nested source packages to chase size. Existing image/component/native
bindings must remain verifiable through the material-to-archive index.

For deterministic grouping, sort material filenames and greedily group by input
byte size with a 512 MiB target. An individual material above the target is placed
alone. Keep original material bytes intact, use normalized tar metadata and
deterministic gzip headers, then require every final downloadable asset to be
strictly below 1,900,000,000 bytes. If an indivisible material or installation
archive exceeds that limit, fail preparation with its name and size; never silently
produce numbered byte slices. Audit and design any further subdivision separately.
The largest indexed 0.1.0 source material is 1,044,961,280 bytes, so the current
inputs do not require splitting a source material to meet this cap.

People inspecting or rebuilding dependencies obtain the matching index and source
archives from the same versioned public release. `DEPENDENCY-SOURCES.md` explains
the role/component mapping, retained limitations and full source-verification
command. An archive opens independently; there is no concatenation prerequisite.

## Verification boundaries and interfaces

Keep `validate_bundle(directory, manifest_name='release-manifest.json')` and
`load_bundle(...)` as operator entry points. Dispatch by explicit format; keep
format-1 source checks intact and share image/notice/acceptance checks as needed.

Add `validate_sources(sources_directory: Path) -> dict`: require only the public
source index and all indexed source packs, verifying every archive/member,
inventory snapshot, application/reference coverage, native sidecar and original
source/notice hashes. Return the source index. Report explicitly that this checks
sources against declared inventories, not independent inspection of image binaries.
All required source packs remain mandatory; missing runtime files are irrelevant.

Add `validate_source_delivery(installation_directory, sources_directory) -> dict`:
validate the installation, run `validate_sources`, compare index bytes and the
source inventory snapshots to the runtime-indexed originals, and bind the source
coverage to the actual validated image set. No network access is performed.

Add `validate_release(directory, sources_directory=None) -> dict`: for format 2,
run installation plus full source-delivery verification; for format 1, preserve
existing full verification. Return the installation manifest for both formats.

CLI contracts:

```text
python3 deploy/release/bundle.py verify INSTALL_DIRECTORY
python3 deploy/release/bundle.py verify-sources SOURCES_DIRECTORY
python3 deploy/release/bundle.py verify-release INSTALL_DIRECTORY --sources-directory SOURCES_DIRECTORY
```

`verify-release` defaults the sources directory to the installation directory when
omitted. Success messages distinguish installation verification, source-only
verification against declared inventories and full release verification. Runtime
loading never invokes the latter two commands. The source-only command requires
the published index and packs plus the small operator source archive/tooling
(`installation.tar.gz`, made separately available for source reviewers), never
the runtime image archives or the outer installation download. Include that
separately downloadable tooling archive in the public checksum/upload inventories.
Temporary source reconstruction/extraction must be isolated, path-safe and cleaned;
never expand data into the operator installation or instance storage.

## Release preparation, publication and compatibility

Preparation continues to require reviewed image-bound source materials before a
candidate can be finalized. It writes an expanded staging directory containing
installation files and source assets, invokes `validate_release`, and only then
creates the installation download and publication file list. The outer tar must
contain exactly the final installation-manifest closure, not the whole staging
directory. Validate its member safety, contents and re-extracted bundle before
declaring download preparation complete. A publication validation entry point
must verify the full staging release, complete expected upload list, source index
copy, checksums, archive contents and per-file size cap; it must not publish.
`publication-files.json` is an internal local/CI upload inventory, not an uploaded
asset, so it does not hash itself. `SHA256SUMS` covers every uploaded payload
except itself; the internal inventory also records the final checksum file hash.

Retain existing candidate resume behavior and immutable-output rules. An incomplete
source review cannot be turned into a publishable release just because runtime
verification succeeds. Workflow/manual publication must invoke full publication
validation, upload all required source assets, and check anonymous availability
and checksums before treating the release as complete. Existing manual owner
authorization for each release remains separate from preparation.

0.1.1 requires newly versioned/tagged application artifacts; do not relabel 0.1.0
images or assume their qualification transfers. Use the exact published 0.1.0
bundle, with its source parts reassembled, as the initial retained upgrade baseline.
Keep full format-1 acceptance for that baseline. Future format-2 baselines can be
loaded using installation files alone. Record baseline identity and reference-image
scope; retain existing supported upgrade and recovery behavior.

Upgrade acceptance must initially run the published baseline application AND
PostgreSQL/Caddy IDs, then switch all five to candidate IDs using the existing
stopped-writer, migration and recovery sequence. Extend the baseline selection
interface and acceptance CLI to carry separate baseline reference IDs; never
silently substitute candidate references during the baseline phase. Receipts must
record baseline version/revision, `baselineImages`, `baselineReferenceImages`,
candidate application/reference IDs and preservation checks. Format-2 runtime files include `baseline-reference-images.json` and `baseline-identity.json` alongside `baseline-images.json`, binding the receipt to retained baseline identities. Legacy three-image
evidence retains its original scope; do not claim it proves this new five-image
transition.

## Acceptance and release gates

- Offline format-2 verification and fresh installation succeed with no source
  archives on disk. Full publication verification of that same folder fails
  until all matching source assets are supplied.
- Tampered/missing runtime files, index, notices or wrong image IDs fail before
  imports or selected-instance state changes; unknown formats fail.
- Missing/corrupt sources, unsafe/duplicate members, mismatched coverage or native
  sidecars block source/publication verification. Corrupt index bytes block runtime
  verification too. No optional-source or skip-verification escape hatch is added.
- Format-1 complete bundles still pass and missing format-1 sources still fail.
- Real isolated fresh-install and 0.1.0-to-0.1.1 upgrade acceptance use exact new
  images; retain HTTPS, persistence, data preservation, recovery and policy replay
  gates appropriate to the new candidate, plus current source/security review.
- Measure actual runtime/source/download totals and compare with the 0.1.0 baseline.
  Prove source files contribute zero bytes to the installation download. If other
  changes grow runtime materially, explain the measured difference rather than
  silently asserting a fixed 941 MB budget or sacrificing required evidence.

## Deferred work and builder discretion

Image slimming, different compression formats, registries, automatic upgrades,
content rewriting and a deep audit removing duplicate packages are deferred.
The first improvement removes dependency sources from the installation path;
it need not reduce total source-download bytes. A later audit may optimize that
delivery while preserving reviewed coverage and rebuilding evidence.

The builder may choose internal helper names and fixture organization not fixed
above. Version schemas, archive cap, compatibility and verification boundaries
require an explicit design update if implementation reveals a conflict.
