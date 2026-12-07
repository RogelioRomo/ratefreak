# v0.1.3 PWA release evidence

Status: candidate build and full source validation complete. The three reviewed
source-intake parts are uploaded to the v0.1.3 draft, with exact asset IDs and
hashes committed in `docs/releases/0.1.3-inputs.json`. Source delivery, installer
qualification and publication are in progress.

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

## Scope limits

Physical iOS/iPadOS and Android testing remains outstanding, including installation,
standalone layout, keyboards, back gestures, OAuth returns, interrupted connections
and service-worker updates with unsaved work. Historical provider/browser/recovery,
storage-backend and capacity evidence retains its original scope. This release
process does not update the owner's server.
