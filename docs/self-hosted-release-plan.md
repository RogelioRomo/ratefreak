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

## 0.1.1 implementation and remaining qualification

Format-2 tooling separates the one installation download from independently
usable dependency-source packs. [ADR 0024](adr/0024-separate-installation-and-dependency-sources.md)
records the verification boundary. Preparation produces expanded `release/` and
validated `downloads/`; `verify-publication` is required before any upload.

A new exact 0.1.1 candidate must still pass full verification, current source and
security review, isolated offline fresh installation and five-image upgrade from
the complete published 0.1.0 bundle, recovery/policy replay and measured download
limits. Retain evidence under a new dated release-evidence directory. Old 0.1.0
receipts do not qualify rebuilt images. Fresh owner authorization is required for
publication; implementation does not authorize it.

## First online release: pending hosted qualification

Implementation now includes frozen identity binding, online packaging/acquisition,
measured disposable builders and owner-approved GHCR review staging/publication.
The legacy Actions-artifact candidate job is disabled. No live build, registry
push or release publication was performed while implementing this path.

- [ ] Verify public standard-runner/GHCR pricing and account controls blocking
  paid usage; set the short-lived free-delivery attestation only after review.
- [ ] Configure public/linkage/access settings for the review and five runtime
  packages, provide real measured capacity and reviewed source evidence.
- [ ] Obtain explicit scope authorization before hosted staging/runtime pushes;
  select a new version greater than 0.1.1 without replacing published artifacts.
- [ ] Pass actual anonymous five-digest pulls and full online fresh/nonempty
  published-0.1.1 upgrade acceptance, including HTTPS, sessions and recovery.
- [ ] Prove offline no-network loading, same-release switching both ways and
  coordinated backup/restore across delivery modes with policy/erasure replay.
- [ ] Measure online/offline archive bytes, cold/warm transfer where supported,
  installed disk use and hosted runner peak disk/time; preserve source/security gates.
- [ ] Review exact approval/inventory/provenance and combined publication closure;
  obtain separate owner authorization before GitHub release publication.
- [ ] At the next genuine release, qualify online-to-online upgrade using two
  real versions. This remains unproven until then.

See [the hosted workflow and setup](releasing.md#hosted-delivery-without-paid-storage)
and [online operator steps](self-hosting.md#online-release-downloads). Tooling test
results are implementation evidence only and do not close any live gate above.

## Duties for each operator

Verify the actual instance's ingress, secrets, durable storage/keys, staff access,
provider eligibility/registration/pacing, monitoring and capacity. Enforce the
production backup/erasure and provider-removal restore policies. The owner's local
testing-database backup cleanup does not change these deployment requirements.

Upgrades remain manual. Automatic installation and user-facing post-upgrade
“What's new” notices are deferred. Do not treat an administrator update notice
as evidence that an installation has upgraded.
