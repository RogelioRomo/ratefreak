# v0.1.3 PWA release evidence

Status: candidate build and full source validation complete. The three reviewed
source-intake parts are uploaded to the v0.1.3 draft, with exact asset IDs and
hashes committed in `docs/releases/0.1.3-inputs.json`. Source delivery, installer
packaging, anonymous runtime acquisition and exact-installer operational
qualification passed. v0.1.3 was published as latest on 2026-12-07 at
17:38:14 UTC; all 17 final assets passed anonymous public download verification.

Application identity: tag `v0.1.3`, revision
`7d9b38761ac7ed4072b9d363a7af81caebd89de6`, Linux amd64.
Latest migration: `20261127222703_AddSongs`; this release adds no database migration.

## Automated application verification

[Official build run 47750568762](https://github.com/RogelioRomo/ratefreak/actions/runs/47750568762)
completed successfully. `official-verification.json` records all 15 checks passing
at the clean official release identity, including 829 backend tests with no
failures or skips, frontend lint/types/tests/build, release/operator/compliance
checks, API publish and database model verification.
`candidate-producer-receipt.json` binds the immutable candidate envelope to this
run, tag identity and workflow revision. The full candidate was downloaded and
every indexed file hash verified before inspecting its serialized image layers.

The release tooling change at `88cc920` passed 309 release, 111 operator and
20 compliance Python tests, workflow policy validation and `git diff --check`.
The candidate application build remains bound to the tagged application commit;
maintainer tooling changes do not move that tag or relabel candidate provenance
as completed application acceptance.

## Exact-image source validation

`source-audit-comparison.json` records the complete serialized-layer comparison.
`os-source-update-review.json` binds all changed components and native payloads
to authenticated Ubuntu/Debian source and binary package records. The changes
are eight Ubuntu source packages and Debian OpenSSL 3.5.10. All 183 added native
fingerprints match those exact binary packages; original nested license text
bytes and the migration bundle’s third-party contents are unchanged.

The final source set contains 443 materials plus two coverage records, totaling
3,665,089,666 bytes. Full image-bound `source_evidence` validation passed for all
five candidate images. The final coverage SHA-256 is
`524f99622969b119a87f0fe5a50b84ae175a5231bfb21c84c9e355860102bc81`;
reference coverage is
`705468ea5fa48d953d764b38cac8908cebc6c5597bb99c5755e5e51648b45b97`.
Complete signed-index/descriptor/member evidence and full layer/bundle audit
records are retained in the local source intake. No unexplained delta remains.
This establishes source/notice closure, with no new security-audit claim.

`source-intake-packaging.json` records the local upload package: 3,634,165,326
compressed bytes in three parts. Every part hash and the concatenated archive
hash was checked, then all 445 regular archive members were streamed and matched
against the validated material hashes. On resumption, all three local part hashes
were checked again and uploaded sizes/API digests were matched before committing
the exact source-asset selection. The packaging receipt records the local
pre-upload verification; the committed input selection records the uploaded IDs.

## Delivery pipeline

[Source operation 47872408941](https://github.com/RogelioRomo/ratefreak/actions/runs/47872408941)
passed and uploaded seven dependency packs plus exact native operator sources.
`sources-producer-receipt.json`, `reviewed-source-selection.json` and
`source-delivery-receipt.json` bind the reviewed candidate, operator commit,
source hashes and public target URLs.

The preceding source run 47870891670 stopped before image/source publication:
new-candidate orchestration reused a historical reader that required the retired
offline archive loader. Commit `8c0283d` uses the existing strict archive reader
for the exact eight runtime files. The matching regression failed with the hosted
error before the fix, then 16 focused tests and all 310 release tests passed.
Historical adoption behavior and the frozen application/source intake are unchanged.

[Packaging and anonymous acquisition 47876501956](https://github.com/RogelioRomo/ratefreak/actions/runs/47876501956)
passed. The downloaded 8,731,615-byte publication envelope and installer closure
passed `verify-online-publication`; `publication-producer-receipt.json`,
`packaging-qualification.json` and `reviewed-publication-selection.json` retain
its exact bindings. The installer is 3,793,936 bytes, SHA-256
`e6fe9d35d6663ea870dbdceeccaf3f359971b8a8ed2681ced80fbbc27cd326d4`.
`anonymous-acquisition.json` records the fresh credential-free pull of all five
exact runtime digests through the distributed operator. The packaging receipt’s
pending acceptance field describes its original packaging-only scope; later
operational receipts establish application acceptance separately.

[Operational acceptance 47879399944](https://github.com/RogelioRomo/ratefreak/actions/runs/47879399944)
passed at qualification commit `8e2ab23`, against the unchanged installer/operator
above. `source-download-verification.json` records all 10 canonical source assets
(3,633,221,736 bytes) downloaded and hashed. `startup.json`, `fresh.json`,
`upgrade.json` and `journey.json` bind exact downloaded-CLI HTTPS startup, fresh
application acceptance and the genuine v0.1.2 online upgrade. Original rows across
all 36 tables, migration history, artwork and keys were preserved.

The preceding acceptance run 47877261617 passed source downloads and fresh
startup but stopped before baseline startup: its harness discarded the verified
baseline registry map. Commit `8e2ab23` carries a separate map from the exact
hash-verified v0.1.2 installer through initial selection. Regression tests prove
that registry identities remain rejected without their trusted map. All 33
focused and 312 release tests passed. These changes affect hosted qualification
only; the exported operator, installer, images and sources remain unchanged.

`final-assets.json` records the 17 final contract assets. The three redundant
unpublished intake parts were retired only after canonical source downloads
passed. `retired-draft-intake.json` preserves their exact IDs/hashes; local
originals remain available. Previous published releases were not modified.

## Public publication and downloads

[v0.1.3](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.3) was published
with the owner's existing authorization and marked latest. The frozen tag and
all 17 final asset IDs/sizes/API digests were reviewed before publication.
`anonymous-public-downloads.json` records all 17 final HTTPS asset URLs streamed
without account credentials or a payload cache: 3,637,037,566 bytes, exact SHA-256
closure, 129.214 seconds. The verified installer is available as
[ratefreak-0.1.3-linux-amd64-online.tar.gz](https://github.com/RogelioRomo/ratefreak/releases/download/v0.1.3/ratefreak-0.1.3-linux-amd64-online.tar.gz).
The personal server was not updated by this work.

## Scope limits

Physical iOS/iPadOS and Android testing remains outstanding, including installation,
standalone layout, keyboards, back gestures, OAuth returns, interrupted connections
and service-worker updates with unsaved work. Historical provider/browser/recovery,
storage-backend and capacity evidence retains its original scope. This release
process does not update the owner's server.
