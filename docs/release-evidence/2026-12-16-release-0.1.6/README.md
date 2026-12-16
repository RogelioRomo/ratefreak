# RateFreak 0.1.6 release evidence

[v0.1.6](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.6) is public and
latest. The Linux amd64 online installer is **3,869,498 bytes**. Fresh HTTPS
installation and a **0.1.5 → 0.1.6** online upgrade passed. All **27** published
assets passed anonymous download and SHA-256 verification (23 canonical assets
plus four retained source-intake parts).

Application tag `v0.1.6`: `0d1d3c0329f712cd078699431cb4eda9c0077815`.
Maintainer/source/operator revision: `ee01505b664e5dbebb03a469ae2361c67e435913`.
No database migration was added; latest remains `20261127222703_AddSongs`.

- [Official candidate](https://github.com/RogelioRomo/ratefreak/actions/runs/49869152367): all 15 checks passed, including 67 unit, 235 provider-contract and 538 PostgreSQL integration tests, zero failures/skips; frontend lint/types/tests/build, API publish, model and operator/release/compliance checks passed.
- [Source delivery](https://github.com/RogelioRomo/ratefreak/actions/runs/49885800825): complete image-bound sources and immutable five-image mapping passed. Thirteen dependency packs, source index and two operator-source assets were delivered.
- [Packaging and anonymous acquisition](https://github.com/RogelioRomo/ratefreak/actions/runs/49891757746): exact installer closure and full credential-free digest pulls of all five images passed.
- [Exact-installer acceptance](https://github.com/RogelioRomo/ratefreak/actions/runs/49893105757): all 16 source payload assets independently downloaded/hashed; fresh HTTPS installation and genuine published 0.1.5 online upgrade passed.

The upgrade preserved original rows across 36 tables, migration history, artwork
and keys. Installer SHA-256:
`3dd738872cde5312c9aa9e89690cd00859ea3799978062d61d04babe7bc6e4ef`.

## Source and security scope

The [official candidate source review](../2026-12-16-official-0.1.6/README.md)
compares all serialized layers with the retained rc.2 candidate. All 58 changed
Ubuntu Python/Perl native fingerprints match exact binaries authenticated by
signed Ubuntu indices; complete source descriptor/member closures are retained.
Original license texts, fonts, WASM, other native payloads and migration-bundle
third-party bytes/package records match the reviewed baseline. All five image
source inventories and the rebound web native sidecar passed validation.
The reviewed intake contains 926 regular members, 5,700,583,262 bytes in four
bounded parts. Their exact IDs/hashes remain preserved alongside canonical sources.
No historical tag or release asset was deleted or replaced.

The changed API archive has 161 raw matches and no new component/advisory pairs
against the retained 2026-12-15 database. This is not a fresh advisory-database
review. Caddy TLS/IDNA GO-2026-7051 remains open; the owner explicitly accepted its
documented risk for 0.1.6 publication on 2026-12-16. No custom Caddy patch is claimed.
Broader physical mobile, provider, infrastructure, storage and capacity evidence
retains its recorded limits. Earlier receipts keep their original scope, including
pending/draft-access fields; later receipts establish subsequent gates.
The owner's server was not updated.

## Public downloads

All 27 final asset URLs were streamed without account credentials or a payload cache: **11,401,437,792 bytes** in 439.254 seconds, exact SHA-256 closure.

## Receipts

- [acceptance-validation.json](acceptance-validation.json)
- [anonymous-acquisition.json](anonymous-acquisition.json)
- [anonymous-public-downloads.json](anonymous-public-downloads.json)
- [api-scan-comparison.json](api-scan-comparison.json)
- [candidate-producer-receipt.json](candidate-producer-receipt.json)
- [final-assets.json](final-assets.json)
- [fresh.json](fresh.json)
- [journey.json](journey.json)
- [official-verification.json](official-verification.json)
- [packaging-qualification.json](packaging-qualification.json)
- [publication-producer-receipt.json](publication-producer-receipt.json)
- [publication-validation.json](publication-validation.json)
- [publication.json](publication.json)
- [reviewed-source-selection.json](reviewed-source-selection.json)
- [source-delivery-receipt.json](source-delivery-receipt.json)
- [source-delta-binding.json](source-delta-binding.json)
- [source-download-verification.json](source-download-verification.json)
- [source-intake-packaging.json](source-intake-packaging.json)
- [source-review-complete.json](source-review-complete.json)
- [sources-producer-receipt.json](sources-producer-receipt.json)
- [sources-validation.json](sources-validation.json)
- [startup.json](startup.json)
- [upgrade.json](upgrade.json)
