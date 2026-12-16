# Local 0.1.6 security candidate qualification — 2026-12-15

**Local qualification passed. Official release and deployment approval remain
pending.** Work is on `security/remaining-validation`; neither `develop` nor
`main` was changed. Nothing was pushed, published or deployed, and no homelab
command was run.

## Frozen scope

The standard `deploy/release/prepare.py` ran from a clean disposable Git clone at
`33a1bf6b60384497b5ecc43415b35695382168c7`, version **0.1.6**. Its `v0.1.6` tag
exists only in that disposable clone; no release tag was created in the working
repository or remotely. All five images used the unmodified release Dockerfiles,
including their pinned official Node 24.24.0 and SDK 10.0.405 inputs and official
distro package updates. This replaces the earlier temporary-image packaging
qualification gap for this local revision.

The [candidate manifest](release-evidence/2026-12-15-security-candidate-0.1.6/candidate-manifest.json)
binds exact image IDs, image-archive hashes, installation source snapshot,
component inventories, notices and verification report. Images and complete
sources remain under ignored `.local/security-candidate-0.1.6/`.

## Passed verification and acceptance

- Standard pre-build checks: **67 unit, 235 provider-contract and 535 PostgreSQL
  integration tests**, with no failures or skips; **111 operator, 316 release and
  20 compliance tests**; frontend lint, typecheck, tests and production build;
  API Release publish and no pending EF model changes. The actual tools image
  built its real EF migration bundle. [Verification receipt](release-evidence/2026-12-15-security-candidate-0.1.6/verification.json).
- Exact-image fresh HTTPS installation and application acceptance passed using
  synthetic accounts, uploads and exports. Authentication, secure cookies,
  CSRF/Origin rejection, ingress-header replacement and content isolation passed.
- A real upgrade from the exact published **0.1.5** installer passed. The baseline
  archive was independently size/hash checked and its five immutable images
  acquired anonymously through the verified operator path. Upgrade preserved
  original rows across **36 tables**, migration history, artwork and keys;
  stale migration acceptance did not survive image replacement.
  [Fresh](release-evidence/2026-12-15-security-candidate-0.1.6/fresh-acceptance.json)
  and [upgrade](release-evidence/2026-12-15-security-candidate-0.1.6/upgrade-acceptance.json) receipts.
- The confined real-CLI drill passed through **86 scoped Docker requests**:
  init/prepare/migrate/start, writer safeguards, coordinated backup, post-snapshot
  account deletion, separate restore, startup blocked pending replay, wrong-database
  rejection, idempotent replay, erased-owner absence, unrelated administrator
  login, independent provider-policy preservation and changed-override rejection.
  Real Chromium login/private artwork/PWA offline fallback and six HTTPS security
  header routes also passed. [Drill receipt](release-evidence/2026-12-15-security-candidate-0.1.6/operator-qualification.json).

The confined drill used only isolated loopback networking, synthetic state,
resource limits and explicit fixture mounts. Target processes received no Docker
socket or personal credentials. Fresh/upgrade acceptance used the standard
disposable Compose harness with a unique loopback HTTPS port and fixture CA.
All test containers/volumes were removed; three retained synthetic acceptance
directories, including keys and backups, were subsequently removed. The personal
development PostgreSQL container remains unchanged.

## Image scans and native review

Grype 0.122.1 refreshed its public database, then scanned every exact candidate
archive offline. Selected database build: **2026-12-15T06:25:18Z**.

| Image | Raw matches | Scanner Critical | Scanner High |
| --- | ---: | ---: | ---: |
| API | 161 | 0 | 0 |
| Web | 305 | 4 | 83 |
| Tools | 351 | 4 | 96 |
| Caddy | 194 | 0 | 60 |
| PostgreSQL | 337 | 1 | 90 |

There are **1,348 repeated package matches / 227 component-advisory pairs**.
Comparison with the individually reviewed December 15 fixture found **zero new
component-advisory pairs**. Updated dpkg/shadow version matches were reassessed
against their supported caller restrictions; no package is described as fixed
merely because it was updated. Current versions, image IDs and every disposition
are retained in the [candidate native inventory](release-evidence/2026-12-15-security-candidate-0.1.6/native-inventory.json):
222 low practical risks accepted under the owner policy, three affected components
absent, one compiled branch excluded and **one finding still open**.

That open finding remains Caddy `golang.org/x/net` **GO-2026-7051**, reachable in
direct TLS SNI/IDNA handling. The official Caddy binary remains unchanged. Per
the owner's policy, wait for an official Caddy release rather than maintaining
a custom build or dependency patch. Waiting is not a risk acceptance or release
approval. Actual deployment exposure and any supported configuration mitigation
need their own assessment. [Underlying review](security-native-triage-2026-12-15.md).

## Complete source and license delivery preparation

The full serialized-layer comparison verified image identities and identified
these changes against 0.1.5:

- Ubuntu dpkg, GCC 14 runtime and GnuPG 2 packages: five changed binary packages
  from three source families.
- Debian shadow: two changed binary packages in PostgreSQL/Caddy.
- Official Node 24.24.0 binary and its complete composite license/source.

Every changed OS native addition matches an exact official binary downloaded
through signed Ubuntu/Debian indexes. Complete matching source descriptor/archive
closures are retained. Original OS license texts remain unchanged. Node's actual
binary, source archive and updated composite license match recorded hashes.
No third-party project was locally patched or rebuilt.

Fonts, WASM, Sharp's native aggregate and the migration bundle's third-party
embedded bytes/package records match the baseline. **869 retained material files**
passed hash verification before reuse. All final component versions and serialized
OS layer source identities are covered; the native source sidecar names the actual
web candidate image. [Source review](release-evidence/2026-12-15-security-candidate-0.1.6/source-review.json)
and [changed-file bindings](release-evidence/2026-12-15-security-candidate-0.1.6/source-delta-binding.json).

The normal source packer produced **12 packs, 5,090,050,288 bytes, 892 indexed
materials**, including an exact Git-exported operator and its deterministic
source archive. Full reconstruction verified pack/member hashes, both coverage
records, all five image identities, native source/profile binding and operator
source. [Pack validation](release-evidence/2026-12-15-security-candidate-0.1.6/source-pack-validation.json)
and [complete index](release-evidence/2026-12-15-security-candidate-0.1.6/sources-manifest.json).
These are local artifacts, not evidence of public source availability.

## Qualification corrections

The stricter fixture initially ran Caddy as root with all capabilities dropped;
that UID could not read the ingress key owned by UID 10001. An explicit fixture
UID/GID of 10001 resolved the mismatch without changing images.

The first upgrade reached Compose startup before Caddy's replacement TLS listener
was ready, resetting the first authenticated request. Maintainer commit
`2100234db147e781c53f10d2db60af8c9f306c6c` adds an explicit HTTPS setup-status wait
after upgrade. The full targeted upgrade rerun passed; 29 focused acceptance tests
and two baseline-pin tests also passed. This test-harness change is outside the
frozen runtime images and distributed operator file set.

Scanner input required expanding the gzip image archive first. Source assembly
needed a null optional dpkg `Source` field to fall back to the package name. The
initial source-pack reconstruction exceeded the 4 GiB `/tmp` tmpfs; the same
completed pack bytes passed validation on candidate-local disk scratch, without
rebuilding or repacking. These corrections are retained in the
[evidence record](release-evidence/2026-12-15-security-candidate-0.1.6/evidence.json).

## Subsequent authentication validation

The [focused source-level follow-up](release-evidence/2026-12-15-authentication-validation/README.md)
passed 99 backend and 174 frontend checks for recovery, session expiry/renewal,
OAuth handler/proxy behavior and safe return paths. Two new expiry tests use a
test-only clock. Runtime source is unchanged; this does not requalify the frozen
images or establish real provider consent/callback or physical mobile acceptance.

## Remaining release gates

1. Review and integrate into `develop`, promote to `main` through the documented
   merge workflow, and tag the final intended revision. Local candidate receipts
   do not automatically qualify the different final merge revision/image labels.
2. Run official staging and current source/registry/online-installer preparation
   against that exact revision, then final packaged-installer acquisition, startup
   and predecessor-upgrade qualification. Existing 0.1.5 receipts cannot qualify
   changed images; local source packs have not been uploaded.
3. Resolve or explicitly assess the open Caddy exposure before release approval;
   await its official update. Live OAuth/provider acceptance,
   physical mobile acceptance and actual homelab/GitHub/Cloudflare controls remain
   separate recorded coverage limits.
4. Publication and any homelab upgrade remain separate actions. No release or
   deployment was changed by this qualification.
