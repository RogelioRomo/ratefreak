# Self-hosted release checklist

Updated: 2026-11-28. Scope: MIT-licensed software others run on their own
infrastructure, following [ADR 0020](adr/0020-self-hosted-open-source-distribution.md).
The supported reference is one Linux amd64 host with Next.js, .NET, PostgreSQL
and optional Caddy HTTPS ingress. No project-owned hosted service is required.

## Completed for the frozen 0.1.0 candidate

- Production packaging for the exact five-image reference set, installation,
  explicit migration/upgrade and coordinated isolated recovery tooling.
- Provider credits, package/native/OS notices and matching source delivery,
  documented provider conditions and optional default-disabled adapters.
- Immutable source/version/image identity, release notes, verification workflows,
  administrator version display and bounded manual/cached update checks.
- Exact artifact/source/security acceptance, browser/session/recovery behavior,
  upgrade preservation, 36-table restore/replay and representative capacity.

See [current qualification](stable-candidate-qualification-2026-11-27.md),
[final package review](release-evidence/2026-11-27-successor-freeze/final-bundle-review.md)
and [STATUS](STATUS.md). Earlier candidate and trial receipts are historical inputs;
they do not reopen completed gates or qualify different image bytes.

## Before publication

- [x] Verify maintainer receipt of a private security-report notification. The
  owner confirmed email receipt of the labeled test on 2026-11-28; see the
  sanitized [receipt](release-evidence/2026-11-28-maintainer-notification/receipt.json).
- [x] Confirm GitHub authentication and reviewed source synchronization. SSH
  authenticates as `RogelioRomo`; live remote `main` matches local `HEAD` at
  `77cadb8` on 2026-11-28. Uncommitted documentation remains local. API identity,
  publishing permission and release upload were subsequently verified. See the
  [access receipt](release-evidence/2026-11-28-github-access/receipt.json).
- [x] Obtain explicit owner authorization for remote tag/artifact/release
  publication. Owner authorized 0.1.0 publication on 2026-11-28. The frozen
  candidate, sources/notices and recorded risk/compatibility limits are preserved.
- [x] Publish a versioned announcement with changes, supported upgrade baseline,
  configuration/migration steps, recovery limits and matching artifact checksums.
  Operators can subscribe through GitHub release watching.

Published: [RateFreak 0.1.0](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.0).
See the [publication record](release-evidence/2026-11-28-publication/README.md).

Use the [release tooling guide](releasing.md) for commands and artifact contracts,
[release notes](releases/) for announcement content and
[self-hosting](self-hosting.md) for installation/upgrade instructions. Workflows
prepare/verify artifacts; they do not authorize publication or install updates.

## Current release: v0.1.3

Published 2026-12-07. See the [release evidence](release-evidence/2026-12-07-pwa-release/README.md)
for exact application/operator/installer/source identities and bounded receipts.

- [x] Official tagged application verification and all-five exact-image source/native coverage.
- [x] Separate source delivery, small installer and anonymous five-image acquisition.
- [x] Exact downloaded-CLI fresh HTTPS and real v0.1.2 online upgrade; original
  rows across 36 tables, migration history, artwork and keys preserved.
- [x] Owner-authorized publication and anonymous SHA-256 verification of all 17 final assets.
- [ ] Physical iPhone/iPad and Android PWA acceptance on the owner's HTTPS instance.

<a id="current-online-only-v012-packaging"></a>

## v0.1.2 online-only packaging (historical)

Updated 2026-12-02. Published 0.1.0/0.1.1 evidence above remains historical.
The v0.1.2 candidate keeps its original tag, app revision, migration, five
published image digests and seven dependency-source packs. Publication and
anonymous source verification are complete; see the [publication record](release-evidence/2026-12-02-online-only-publication/README.md).

- [x] Native online operator and all-five conflict/identity preflight; original
  backup producer identities preserved. Offline CLI/loader and finalization,
  combined publication and previous-experimental-release baseline gates retired.
- [x] Separate full source operation and tooling-source export; routine installer
  publication consumes only small authenticated metadata and a completed receipt.
- [x] Owner/main/public guarded workflows and focused unit checks for exact
  installer/source approval, source upload conflicts and changed-tooling binding.
- [x] Complete the separate real source validation/upload operation and retain
  its exact source envelope/receipt. All original pack hashes must match.
- [x] Run the small publication and fresh anonymous five-digest acquisition gate.
- [x] Qualify the downloaded exact CLI's fresh startup and authenticated draft
  source downloads on a disposable standard Ubuntu runner. Retain bytes/timing
  and exact new installer/operator/source hashes.
- [x] Prepare the [final draft asset inventory and qualification evidence](release-evidence/2026-12-02-online-only-packaging/README.md)
  for owner review. Public release publication requires separate authorization.
- [x] Owner authorized publication; all 18 final contract assets passed anonymous URL/hash verification.
- [x] Online-to-online upgrade with two real versions was subsequently qualified
  for v0.1.3 above. Other store/provider coverage retains its recorded limits.

Prior browser/recovery run `46978773377` and upgrade run `46977979852` remain
unchanged app evidence; they do not qualify changed installer bytes. New
packaging qualification does not automatically repeat that complete matrix.
See [release tooling](releasing.md), [online operator steps](self-hosting.md#online-release-downloads),
and the [implementation plan](superpowers/plans/2026-12-02-online-only-release.md).

## Duties for each operator

Verify the actual instance's ingress, secrets, durable storage/keys, staff access,
provider eligibility/registration/pacing, monitoring and capacity. Enforce the
production backup/erasure and provider-removal restore policies. The owner's local
testing-database backup cleanup does not change these deployment requirements.

Upgrades remain manual. Automatic installation and user-facing post-upgrade
“What's new” notices are deferred. Do not treat an administrator update notice
as evidence that an installation has upgraded.
