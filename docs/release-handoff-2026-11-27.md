# Release and maintenance handoff

Updated: 2026-11-28. Current backlog: [STATUS](STATUS.md).
Documentation: [index](README.md). Completed run details are in the linked
receipts and Git history rather than repeated superseded handoff entries.

## Repository and authorization

Main is integrated at `77cadb8`; a live SSH check on 2026-11-28 confirmed GitHub
authentication as `RogelioRomo` and remote `main` at the same revision. The release feature
branches were removed after merging. The frozen successor clone is detached.
Documentation maintenance and next-release planning are tracked separately from
the frozen release. The owner separately
authorized release publication on 2026-11-28; the exact `v0.1.0` tag and stable
GitHub release are now public. Cleanup tasks do not authorize external
messages/security reports or persistent installation changes. The owner requested no new tests/builds
for integration/maintenance; do not rerun completed qualification without a reason.

Documentation cleanup removed 91 completed/superseded documents, moved 12 actively
cited accepted specifications into `docs/specs/`, repaired references and condensed
the status/release checklist/handoff. The [documentation index](README.md) identifies
current guides and explains how to retrieve removed history from `77cadb8`.
All 710 existing release-evidence files remain byte-identical.

## Frozen release — preserve unchanged

Private root `Q = .local/stable-qualification-2026-11-27`.
Frozen source `Q/successor-source` at
`9eea2c76550fe03920dd999f1677565e4f43d12b`, now published as `v0.1.0`.
Preserve the source tar, Git bundle, freeze receipt and exact image archives.
Main retains development `VERSION=0.1.0-dev.1`.

Final bundle: `Q/successor-candidate/release/`, `release-manifest.json` stage
`verified`; 21 indexed artifacts, 4,207,841,566 bytes. Manifest SHA-256:
`a111f38944c21395bb3d7fd8303457aa066b276e3f853b9374f9d98ac58a1463`.
Verified packaging does not authorize publication. Do not rebuild candidate
images, edit the frozen source or rerun the completed finalizer.

| Role | Exact image ID |
| --- | --- |
| API | `sha256:238c0ff9aa756644534d2626fd002047d7d5e5a3afc4247b7b0ad75197baaf56` |
| Tools | `sha256:e17b647a8bc72431576993405649a1f357ce4d76fdc16a3d0507dbdc7cb9b4cc` |
| Web | `sha256:b34486f80782118b4312836bb698453deaeedb710bb53e4f742190d9551cb45e` |
| Caddy | `sha256:7349e81f654a5ac6f62ef54787927147be972e8ecaff3499596796c19e4c0189` |
| PostgreSQL | `sha256:edc4f2f5cac78cceca02088e84032e9db9d102f26c84b41f6ccb28b7922ca221` |

Qualification: 2,128 recorded tests / 15 checks; all 21 artifact byte/hash readbacks,
404 source archive members / 880 components, zero unaccepted security blockers,
fresh/upgrade trusted HTTPS/browser acceptance, nonempty 36-table restore/replay
and representative 720-operation capacity. Limits and accepted risks remain in
[qualification](stable-candidate-qualification-2026-11-27.md),
[security](release-evidence/2026-11-27-successor-security/README.md) and
[final package review](release-evidence/2026-11-27-successor-freeze/final-bundle-review.md).

Preserve the original `f54048c` candidate separately under
`.local/stable-candidate-2026-11-27/`, its archives/bundles and the
`freeze-2026-11-27-f54048c` image tags. Do not confuse its historical qualification
with the final successor. Preserve required baseline IDs and validated source copies.

## Completed storage maintenance

Owner approved the exact 53 historical image removals. Image count 96 → 43;
Docker-reported image storage 48.5 → 23.93 GB. All other image IDs/tags, containers,
mounts and volumes were preserved. Build cache remains 82 records / 8.688 GB;
no cache pruning or Docker settings changes. Developer `ratefreak-postgres-1`
remains running; two historical acceptance containers remain stopped.

Owner also approved the first filesystem batch: 777 hash-verified duplicate files,
50 historical build-output directories and 27 standalone PostgreSQL test dumps.
Readable allocated `.local` usage fell 95.6 → 69.3 GiB (26.3 GiB reduction).
The same 87 service-owned permission errors limit both measurements. All retained
duplicate copies, frozen artifacts, tracked source and Docker state were preserved.
The local database is testing data; the owner does not require its dump backups.
SQL migration source, live database files, keys and non-database backups remain.
Historical raw backup manifests now refer to intentionally retired standalone
dumps; packaged release/acceptance archives remain unchanged.

Receipts: [Docker cleanup](release-evidence/2026-11-28-storage-maintenance/approved-removal.json)
and [filesystem cleanup](release-evidence/2026-11-28-local-storage/approved-cleanup.json).
Private raw snapshots are under `Q/storage-maintenance-2026-11-28/` and
`.local/storage-review-2026-11-28/`. Further retention/baseline-reuse proposals are
in the [Docker review](docker-storage-maintenance-2026-11-28.md) and
[filesystem review](local-storage-review-2026-11-28.md). They are not implemented
retention automation or authorization for blanket deletion of remaining files.

## Next work and external gates

- Private security-report notification delivery is verified by owner-confirmed
  email receipt on 2026-11-28; see the sanitized
  [receipt](release-evidence/2026-11-28-maintainer-notification/receipt.json).
  This supersedes the unsent status in the local test draft and the historical
  acceptance notification gate. Private test closure has not been confirmed.
- GitHub SSH authentication and live remote `main` synchronization are verified;
  see the [access receipt](release-evidence/2026-11-28-github-access/receipt.json).
  Documentation maintenance is separate from the frozen release. API identity and publishing permission
  were subsequently verified and the release upload succeeded.
- Owner-authorized `0.1.0` publication is complete; see the
  [publication record](release-evidence/2026-11-28-publication/README.md).
  The source archive is byte-split for GitHub transport; consumers must reassemble
  it before bundle validation/loading. No candidate bytes were changed.
- Separately implement validated baseline reuse and scoped scratch/image
  lifecycle policies if requested. Existing frozen artifacts stay untouched.

All release qualification work is complete. Maintain commentary updates within
60 seconds and checkpoint at 20% allowance remaining if current telemetry is
available. Prior historical session percentages do not establish current usage.
