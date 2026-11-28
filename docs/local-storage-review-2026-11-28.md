# Local workspace storage review — 2026-11-28

Status: the first cleanup batch and standalone test database dumps were approved and removed. The inventory below records the pre-cleanup review.

## Approved cleanup result

Owner authorized removing the proposed 26.2 GiB batch and the standalone test
database backups. Removed exactly **777 verified duplicate files**, **50
historical generated-output directories**, and **27 PostgreSQL test dumps**.
The dumps totaled 3,611,384 bytes (about 3.4 MiB); they were not a major storage
consumer. No database backup retention requirement applies to this testing data.
This does not change backup tooling or guidance for real self-hosted deployments.

Readable allocated `.local` usage measured **95.60 GiB before** and
**69.31 GiB after**, a **26.30 GiB reduction**. The same 87 service-owned
directory read errors apply to both measurements. Directory and symlink overhead
explains why measured reduction differs slightly from the file-only estimate.

Before removal, revalidated all duplicate/retained file sizes and SHA-256 hashes,
confirmed the dump format and hashes, checked historical Git tracking/state,
inspected build-output contents and checked visible process references and all
container mounts. Dependency symlinks in generated Next output were unlinked
without following them. No retained duplicate target was removed.

After removal, all 777 retained counterparts remained verified. Protected release
and frozen-source artifact inode/size/mtime records were unchanged, as was the
final manifest SHA-256. Historical tracked source state and Docker image IDs,
container states/mounts and volume names were unchanged. No tests/builds or Docker
mutations were performed.

The [cleanup receipt](release-evidence/2026-11-28-local-storage/approved-cleanup.json)
records exact removed paths/hashes, retained mappings and checks. Some historical
raw backup manifests and reports now refer to intentionally deleted test dumps;
they remain records of the earlier proof, not usable backup sets. Frozen packaged
release/acceptance artifacts were not edited. SQL source/migration scripts,
application data, keys and non-database backups were preserved.

The remaining ~69.3 GiB is not all declared necessary: further material
requires archive/uniqueness review. This cleanup did not authorize or perform
blanket removal of other historical directories.

## Original measured usage

The readable portion of `.local` occupies **95.60 GiB / 102.65 GB**
of allocated filesystem blocks. The scan reported 87 permission errors in
service-owned runtime/storage/independent directories; their contents are not
included completely. No permissions or ownership were changed to inspect them.
Directory sizes overlap between parents and children; never sum both.

Largest top-level areas:

| Directory within `.local` | Allocated GiB |
| --- | ---: |
| `stable-qualification-2026-11-27` | 30.40 |
| `security-clearance-2026-11-25` | 10.15 |
| `stable-candidate-2026-11-27` | 8.18 |
| `release-candidate-2026-11-23` | 7.68 |
| `release-security-update-2026-11-23` | 6.70 |
| `security-skia-update-2026-11-25` | 6.61 |
| `debian-trial-2026-11-23` | 5.88 |
| `release-compliance` | 5.45 |
| `security-runtime-guard-2026-11-25` | 4.53 |
| `release-versioning` | 3.60 |
| `worktrees` | 2.70 |
| `release-security-2026-11-23` | 1.70 |

## Approved first cleanup batch (now removed)

| Category | Exact scope | Estimated allocated GiB |
| --- | --- | ---: |
| Verified duplicate materials | 777 files in nine source-material directories; retain every matching validated copy | 17.53 |
| Historical generated outputs | 50 explicit directories: `bin`, `obj`, `.next` in three historical source clones, plus two old build-output directories | 8.67 |
| Total proposed | Disjoint paths; no blanket directory removal | 26.20 |

These are allocated-byte estimates excluding multiply linked files, not guaranteed
filesystem free-space recovery. Symlinks were not followed. Every duplicate file
was read and matched against its retained counterpart by SHA-256 and size. One
unmatched file in the old security-update source-material directory remains held.
All three historical source clones have zero tracked changes and zero tracked
files in the proposed build-output directories. No visible process cwd or command
path references were found for those historical roots, but this is not a complete
open-file audit and must be rechecked before deletion.

The [exact cleanup review](release-evidence/2026-11-28-local-storage/cleanup-review.json)
contains all proposed file paths, retained paths, hashes, per-directory estimates,
clone checks and scanner-database holds. The [directory summary](release-evidence/2026-11-28-local-storage/directory-summary.json)
records the measured top-level breakdown and incomplete-read scope.

Duplicate groups:

| Remove duplicate files from | Retain matching files in | GiB |
| --- | --- | ---: |
| `.local/release-candidate-2026-11-23/source-materials` | `.local/release-candidate-2026-11-23/validated-source-materials` | 1.18 |
| `.local/release-security-update-2026-11-23/source-materials` | `.local/release-security-update-2026-11-23/validated-source-materials` | 1.31 |
| `.local/debian-trial-2026-11-23/source-materials` | `.local/debian-trial-2026-11-23/validated-source-materials` | 1.82 |
| `.local/security-clearance-2026-11-25/source-materials` | `.local/security-clearance-2026-11-25/validated-source-materials` | 1.90 |
| `.local/security-runtime-guard-2026-11-25/source-materials` | `.local/security-runtime-guard-2026-11-25/validated-source-materials` | 1.90 |
| `.local/security-skia-update-2026-11-25/source-materials` | `.local/security-skia-update-2026-11-25/validated-source-materials` | 1.90 |
| `.local/stable-qualification-2026-11-27/sources/source-materials` | `.local/stable-qualification-2026-11-27/sources/validated-source-materials` | 1.90 |
| `.local/stable-qualification-2026-11-27/successor-sources/source-materials` | `.local/stable-qualification-2026-11-27/successor-sources/validated-app-materials` | 2.58 |
| `.local/stable-qualification-2026-11-27/successor-sources/common-source-materials` | `.local/stable-qualification-2026-11-27/successor-sources/validated-common-materials` | 3.07 |

Generated directories proposed for review:

- `.local/release-candidate-2026-11-23/source/web/.next` (0.11 GiB)
- `.local/release-candidate-2026-11-23/source/web/node_modules` (0.01 GiB)
- `.local/release-candidate-2026-11-23/source/tests/RateFreak.ProviderContractTests/bin` (0.48 GiB)
- `.local/release-candidate-2026-11-23/source/tests/RateFreak.ProviderContractTests/obj` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/tests/RateFreak.IntegrationTests/bin` (0.50 GiB)
- `.local/release-candidate-2026-11-23/source/tests/RateFreak.IntegrationTests/obj` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/tests/RateFreak.UnitTests/bin` (0.48 GiB)
- `.local/release-candidate-2026-11-23/source/tests/RateFreak.UnitTests/obj` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Api/bin` (0.98 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Api/obj` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Application/bin` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Application/obj` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Domain/bin` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Domain/obj` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Infrastructure/bin` (0.00 GiB)
- `.local/release-candidate-2026-11-23/source/src/RateFreak.Infrastructure/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/web/.next` (0.11 GiB)
- `.local/release-security-update-2026-11-23/source/web/node_modules` (0.01 GiB)
- `.local/release-security-update-2026-11-23/source/tests/RateFreak.ProviderContractTests/bin` (0.48 GiB)
- `.local/release-security-update-2026-11-23/source/tests/RateFreak.ProviderContractTests/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/tests/RateFreak.IntegrationTests/bin` (0.50 GiB)
- `.local/release-security-update-2026-11-23/source/tests/RateFreak.IntegrationTests/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/tests/RateFreak.UnitTests/bin` (0.48 GiB)
- `.local/release-security-update-2026-11-23/source/tests/RateFreak.UnitTests/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Api/bin` (0.98 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Api/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Application/bin` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Application/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Domain/bin` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Domain/obj` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Infrastructure/bin` (0.00 GiB)
- `.local/release-security-update-2026-11-23/source/src/RateFreak.Infrastructure/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/web/.next` (0.11 GiB)
- `.local/release-versioning/candidate-source/web/node_modules` (0.01 GiB)
- `.local/release-versioning/candidate-source/tests/RateFreak.ProviderContractTests/bin` (0.48 GiB)
- `.local/release-versioning/candidate-source/tests/RateFreak.ProviderContractTests/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/tests/RateFreak.IntegrationTests/bin` (0.50 GiB)
- `.local/release-versioning/candidate-source/tests/RateFreak.IntegrationTests/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/tests/RateFreak.UnitTests/bin` (0.48 GiB)
- `.local/release-versioning/candidate-source/tests/RateFreak.UnitTests/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Api/bin` (0.98 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Api/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Application/bin` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Application/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Domain/bin` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Domain/obj` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Infrastructure/bin` (0.00 GiB)
- `.local/release-versioning/candidate-source/src/RateFreak.Infrastructure/obj` (0.00 GiB)
- `.local/restore-drill/bin` (0.50 GiB)
- `.local/custom-catalog-cutover/bin` (0.47 GiB)

## Preserved and held

- Final verified release directory, candidate archives/manifests, source delivery,
  frozen source tarballs/Git bundles, both protected frozen source clones, all
  validated-material directories and original security/acceptance receipts.
- `.local/localhost`, provider runtime, uploads, keys, non-database backups, persistent
  application storage, independent policy/erasure journals and credentials.
- Registered worktrees, Git metadata, historical image archives, rejected-trial
  evidence, extraction trees and any path not explicitly inventoried above.
- All four large Trivy database files. They represent three distinct hashes;
  the original/final qualification copies share one hash. They are recorded
  security-review inputs and should not be discarded as generic cache. A later
  archive/deduplication step can preserve the exact bytes and path mapping.
- Inaccessible service-owned directories remain unclassified.

This batch preserves the release bytes while reducing repeated intermediate
copies and generated output. Historical helper scripts that expect removed
scratch paths would need to use the retained path mapping; the exact original
scratch layout is not promised after an approved cleanup.

## Approved execution procedure (completed)

Revalidate every source/retained duplicate hash and stat, ensure removal paths
cannot contain retained targets, and confirm all are ordinary files under the
project's `.local` root. For generated directories, recheck Git tracking, visible
process references and container mounts; inspect for unique private data before
removal. Preserve any changed or newly referenced path. Write per-path receipts,
retain all validated copies and protected release identities, and measure usage
after deletion. No builds or tests are needed to delete reviewed scratch files.

## Preventing recurrence

Separate future working state into explicit persistent data, immutable release
artifacts/evidence, disposable task scratch and bounded caches. Keep one retained
copy of each content hash with a manifest mapping; materialization for a task
should be temporary. Shared immutable material must never be modified in place.
Keep exact scanner databases needed to reproduce historical review inputs in the
evidence archive; treat current downloadable scanner cache separately.

Remove generated output when each temporary source checkout finishes. Expire
ordinary scratch after seven days unless explicitly held. Interrupted tasks need
the same lifecycle cleanup. Report `.local` usage at task start/end, with a
proposed 10 GiB soft budget for disposable scratch; retained releases/data have
separate accounting. Do not repeatedly copy complete build/test output trees
into frozen-source or evidence storage. Existing protected frozen clones remain
untouched by this first batch.

These future workflow changes are recommendations, not installed retention or
scheduled deletion. No Docker resources were changed during this review.
