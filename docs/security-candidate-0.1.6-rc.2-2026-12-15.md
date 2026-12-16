# Local 0.1.6-rc.2 qualification — 2026-12-15

**Local rebuild and qualification passed. Release approval, publication and
deployment remain pending; the Caddy direct-TLS finding stays open.**

The Google v3 user-info correction is included in a clean disposable clone at
`eed836936adadff146862f4fac3de884bd482bea`, tagged `v0.1.6-rc.2` only in that clone.
The working branch's VERSION, existing 0.1.6 candidate, shared branches and remote
tags were not changed. The snapshot also includes the corrected Google profile
mocks, negative verification-field test and deterministic session-expiry tests.

The unmodified standard release preparer built all five images and their
archives. The [candidate manifest](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/candidate-manifest.json)
binds their exact identities and file hashes. Complete local artifacts remain
under ignored `.local/security-candidate-0.1.6-rc.2/`.

## Passed checks

- **67 unit, 235 provider-contract and 538 PostgreSQL integration tests**, with
  zero failures or skips. All standard operator, release and compliance checks,
  frontend lint/typecheck/tests/production build, API Release publish and EF model
  consistency checks passed. [Verification receipt](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/verification.json).
- Exact-image fresh HTTPS installation and published **0.1.5 → 0.1.6-rc.2**
  upgrade passed. Secure cookies, CSRF/Origin rejection, ingress-header replacement,
  registration, artwork/privacy and account export passed. Upgrade preserved
  original rows across **36 tables**, migration history, artwork and keys.
  [Fresh](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/fresh-acceptance.json)
  and [upgrade](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/upgrade-acceptance.json) receipts.
- The confined real-CLI drill passed through **86 scoped Docker requests**:
  real migration bundle, writer safeguards, coordinated backup, separate restore,
  blocked startup pending erasure replay, wrong-database rejection, idempotent
  replay, erased-owner absence, administrator login, independent provider policies
  and changed-override rejection. Chromium login, HTTPS security headers and PWA
  offline fallback passed. [Operator/browser receipt](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/operator-qualification.json).

These automated packaged-image checks use synthetic state. The earlier
[owner-observed Google/GitHub linking and repeat sign-in](release-evidence/2026-12-15-live-oauth-preflight/README.md)
used the disposable API overlay, before this rebuild. That live provider session
was not repeated against the final packaged candidate; its credentials and
synthetic database were removed after the owner's confirmation.

## Image security and complete sources

Grype 0.122.1 checked for a public database update; none was available. All five
exact archives were scanned offline using database build
**2026-12-15T06:25:18Z**. Counts remain **1,348 raw matches / 227 reviewed
component-advisory pairs**, with zero new pairs. There are 222 accepted low
practical risks, three absent affected components, one excluded compiled branch
and one open Caddy x/net **GO-2026-7051** path. Accepted does not mean patched.
[Current inventory](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/native-inventory.json).

The full serialized-layer comparison identified newer Debian shadow binaries
in web/tools. Their exact bytes match signed Debian package inputs already
retained with complete source closures. Nested original license texts matched;
notice archive byte changes were not assumed to be changed grants. Other native
payloads, fonts, WASM and third-party migration-bundle bytes/package records
matched the prior candidate. Every image identity and source mapping was checked.
[Source delta binding](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/source-delta-binding.json).

The new image-bound source coverage and exact Git-exported operator were packed
into **12 source packs, 5,441,803,381 bytes and 910 indexed materials**. Full
reconstruction validated member/pack hashes, coverage, native sidecar and operator
source. [Validation](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/source-pack-validation.json)
and [index](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/sources-manifest.json).
The initial reconstruction exceeded the 4 GiB `/tmp` limit; the identical packs
passed using candidate-local disk scratch, without rebuilding or repacking.
Source availability is local; nothing was uploaded or published.

Both ordinary synthetic acceptance directories were removed, and the confined
operator containers/volumes were verified removed. The personal development
PostgreSQL database and actual homelab were untouched. The
[compact evidence](release-evidence/2026-12-15-security-candidate-0.1.6-rc.2/evidence.json)
records provenance, corrections, hashes and cleanup.

## Next work

1. Physical iPhone/iPad and Android acceptance: browser/installed-PWA navigation,
   keyboards/safe areas, OAuth return, reauthentication, interrupted connections
   and updates with unsaved work. This requires owner interaction on real devices.
2. Continue tracking the official Caddy release fixing the open TLS/IDNA path;
   qualify that official artifact when available. No custom dependency patch or
   automatic risk acceptance is implied by these passed application checks.
3. Complete router/privileged firewall and current hosted-configuration evidence.
4. Review/integrate through the documented branch workflow, freeze the intended
   final revision and qualify its official tagged artifacts and online installer
   before publication or any controlled deployment. These local receipts cannot
   qualify different merge revisions or changed images.
