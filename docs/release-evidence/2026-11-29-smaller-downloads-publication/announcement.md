# RateFreak 0.1.1

Packaging/tooling release for single-host Linux amd64. Exact frozen source:
`bc9f28398d6314320a8fcfe2bfa59c26e57996f9` (`v0.1.1`). See
[qualification and limits](https://github.com/RogelioRomo/ratefreak/blob/68c2d027cc86619fe3ad4d966f6b4ee15bdeb97e/docs/release-evidence/2026-11-29-smaller-downloads-qualification/README.md).

## Changes

One installation download, `ratefreak-0.1.1-linux-amd64.tar`, contains all five
images, runtime notices, inventories and installation evidence. Format 2 binds a
small dependency-source index. Operators can verify/load offline without source
packs. Matching original dependency sources remain separately downloadable and
fully verified before publication. See [download instructions](https://github.com/RogelioRomo/ratefreak/blob/v0.1.1/docs/self-hosting.md#downloaded-release-bundles).

**Install:** [main download](https://github.com/RogelioRomo/ratefreak/releases/download/v0.1.1/ratefreak-0.1.1-linux-amd64.tar) and [SHA256SUMS](https://github.com/RogelioRomo/ratefreak/releases/download/v0.1.1/SHA256SUMS). Follow the hash verification and extraction steps in the operator guide before running tooling.

**Dependency sources:** [source download guide](https://github.com/RogelioRomo/ratefreak/releases/download/v0.1.1/DEPENDENCY-SOURCES.md). The seven packs are independently usable archives; they are optional for installation. The standalone `installation.tar.gz` asset supplies verifier tooling for source reviewers without downloading runtime images.

## Upgrade

The qualified baseline is the exact published five-image 0.1.0 release, with its
source parts reassembled for format-1 verification. New acceptance started all
five baseline images, switched all five to 0.1.1 and preserved original rows across
36 tables, artwork and keys. Separate current erasure/provider-policy replay and
recovery acceptance passed. No previous 0.1.0 pass was reused as new acceptance.
Stop writers and retain a coordinated backup before selecting the new bundle.
Use matching tooling, then explicitly prepare, migrate and start.

## Migrations

No new schema migration is introduced by this packaging change. Existing explicit
migration acceptance remains required for the newly selected image set; startup
does not migrate or accept a replacement image implicitly.

## Recovery

Retain the previous validated bundle, exact IDs and coordinated database/artwork/
key backup. Follow [coordinated recovery](https://github.com/RogelioRomo/ratefreak/blob/v0.1.1/docs/self-hosting.md#upgrade); never roll
old images over newer user data. Preserve independent current erasure and provider
policy records, replaying them before restored data becomes readable.

## Known issues

The main tar is 946,391,040 bytes (902.55 MiB), 77.51% below the prior complete
indexed 0.1.0 payload. Seven separate source packs total 3,272,098,079 bytes;
the largest asset is 1,040,211,711 bytes. All 12 assets fit the exclusive
1,900,000,000-byte cap. Source-only verification proves
coverage against declared inventories, not independent inspection of binaries.
Current runtime security/configuration limits and two accepted low-risk glibc IDs
remain explicit in the fresh exact-image review. Tests qualify disposable supported
fixtures, not arbitrary production installations. The bundled frozen notes retain
their earlier pending wording; the linked qualification reports the completed
checks without changing accepted artifact bytes. See the linked qualification for the exact tested scope and retained limits.
