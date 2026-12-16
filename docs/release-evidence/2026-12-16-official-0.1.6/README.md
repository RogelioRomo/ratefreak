# Official 0.1.6 candidate review — 2026-12-16

Application tag `v0.1.6` identifies accepted main revision
`0d1d3c0329f712cd078699431cb4eda9c0077815`.
[Official staging run](https://github.com/RogelioRomo/ratefreak/actions/runs/49869152367)
passed all 15 checks, including 67 unit, 235 provider-contract and 538 PostgreSQL
integration tests, zero failures/skips. The retained producer receipt and complete
candidate file hashes were independently authenticated before local review.

Complete serialized-layer comparison against the retained local 0.1.6-rc.2
candidate found newer Ubuntu Python and Perl packages in the API image.
All 58 changed native fingerprints match exact binaries acquired through signed
Ubuntu indices. Complete corresponding-source descriptor/member closures and
index/signature evidence are retained in the reviewed intake. A refreshed signed
index was required because the first snapshot still listed the older Python.
Original license texts match; fonts, WASM, other third-party native bytes and
migration-bundle third-party bytes/package records match the reviewed baseline.
The web native sidecar was rebound to the exact official image and verified.
All five image-bound source inventories passed the complete source validator.

The changed API archive was scanned offline using the retained 2026-12-15
advisory database: 161 raw matches, no added or removed component/advisory pairs.
This does not claim a fresh advisory database review or a fixed Caddy finding.
The owner explicitly accepted documented Caddy GO-2026-7051 risk for 0.1.6
publication on 2026-12-16; the finding remains open.

The 5,700,583,262-byte reviewed intake contains 926 regular members in four
bounded parts. Every member and part hash and the concatenated archive hash
passed independent verification. Intake asset IDs/hashes are pinned in the
[release inputs](../../releases/0.1.6-inputs.json).

Hosted source delivery, exact online-installer fresh and published 0.1.5 upgrade
acceptance, stable publication and anonymous final asset checks remain pending.
Historical/local receipts retain their original scope. No server was updated.
