# Frozen 0.1.2 candidate review — 2026-11-30

The owner requested source review and final packaging; runtime publication and
the GitHub release still require review of the final qualified inventory.

Candidate `candidate-46537253001-1` is retained at
`sha256:eb61ed43db16f548654c4f097fc8e78e82b9a8a134879333814f838aeb0ab8e5`.
The successful owner staging run is
https://github.com/RogelioRomo/ratefreak/actions/runs/46537253001.
It built existing tag `v0.1.2`, revision
`b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3`, with trusted workflow
`db168c7dafa2eaff8cebd57ea3057b020c79aacc`. The tag was preserved.

The GHCR manifest/config and downloaded frozen artifacts were hash/size checked.
All serialized layers were inspected, including superseded files. Third-party
native fingerprints match the qualified 0.1.1 predecessor in both directions.
Reference raw-file changes are apt logs and generated ldconfig cache. The only
OS component change is API ca-certificates to 20261130ubuntu0.24.04.1, the
[official Ubuntu certificate update](https://ubuntu.com/security/notices/USN-9225-1).
Its new complete source and binary archives were authenticated through signed
Ubuntu security archive indices, with acquisition receipts included here.
All nested application runtime license texts match. The image-bound native
sidecar was regenerated from the complete locked 406-input source profile.

The source archive matches all 1,950 tagged Git blobs plus SOURCE_REVISION.
The migration bundle has 104 embedded files and 36 dependency-library records;
third-party bytes/package records are unchanged, with first-party version and
assembly changes recorded separately.

The refreshed pinned Trivy scanner/database reports 1,451 image associations,
none new relative to 0.1.1. All are accounted for in advisory-ledger.json under
the original supported-flow/configuration conditions and two accepted glibc
risks; this is not a claim that vulnerable bytes are absent or patched.
Caller source files and normalized serialized runtime configuration match.
The default production dependency-manifest scan reports zero findings; its
default excludes development/test dependencies. Historical execution probes
were not rerun locally; their conditions are carried only where exact native
bytes, caller source and configuration match. Fresh/upgrade acceptance remains
pending on the hosted finalization job.

Metadata updates include new MEDIUM database severity for three GnuTLS issues;
the prior specific PostgreSQL/dirmngr caller restrictions remain, without
downgrading severity: [1863](https://gitlab.com/gnutls/gnutls/-/work_items/1863),
[1868](https://gitlab.com/gnutls/gnutls/-/work_items/1868), and
[1906](https://gitlab.com/gnutls/gnutls/-/work_items/1906).
The clarified [Net::FTP PASV advisory](https://github.com/steve-m-hay/perl-libnet/commit/4e5ce1cfa901a9bc2aad2b635b5434154983ff12.patch)
retains the existing supported-Perl-caller restriction. A removed libxml2 scanner
association is a database change, not a new patched-binary claim.

Current five-image source coverage passed the existing source_evidence validator.
The 421 flat source/coverage files expand to 3,302,041,263 bytes. The deterministic
gzip tar is byte-split into three upload parts totaling 3,274,671,107 bytes;
exact names, sizes and SHA-256 values are in source-upload-manifest.json.
The real updated importer reassembled and safely extracted those actual files
using a local read-only asset adapter, then every material hash was checked.
This validates the prepared bytes; no GitHub upload, hosted source import or
finalization is claimed. Existing source capacity allowance is 13,164,611,432
bytes; actual input/expansion fit it. No complete finalization/operational peak
measurement follows from this check.

Prepared uploads are in the main repository's ignored
`.local/release-review-0.1.2-46537253001/source-upload/`. Only the three `.partNNN`
files are source-intake assets; the manifest and SHA256SUMS support review.
Next owner actions: push updated main and pass CI; save an unpublished draft
for existing `v0.1.2` with the three assets; run sources with source_asset_id=draft and the
recorded ordered hashes (the read-only lookup records the resolved IDs); then, after Docker baseline/candidate ID compatibility is verified, finalize
with the unchanged candidate digest and returned sources digest. Finalization must pass existing fresh/nonempty
upgrade/backup/recovery gates. Final release files, online qualification and
publication approval remain outstanding. No rebuild is needed.
