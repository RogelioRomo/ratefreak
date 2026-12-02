# Frozen v0.1.2 hosted application acceptance

Owner authorized disposable GitHub Ubuntu runner tests on 2026-12-02.
GitHub release publication remains unauthorized; v0.1.2 stays in draft.

The manually dispatched `release-acceptance.yml` runs one selected journey:

- `fresh`: exact online installer, trusted HTTPS, synthetic registration/catalog/
  artwork/export/library/access/session checks; restart persistence; saved-code
  recovery and single-use/session invalidation; coordinated backup and isolated
  restore with current erasure/TMDB/IGDB policies newer than the snapshot;
  idempotent replay and preservation of unrelated rows/artwork/keys; Chromium
  login/library/catalog/notifications and both-theme responsive administration.
- `upgrade`: published v0.1.1 offline installation with nonempty synthetic data,
  then v0.1.2 online acquisition/startup; exact original-row/schema/migration and
  artwork/key preservation checks through the frozen operator supplement.

Inputs are fixed to source revision
`b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3`, qualified envelope
`sha256:80b91f12705b8671e1dd970b97f0d3e3d41178ef5e30c03474a75fc89a2fa330`
and online publication
`sha256:ceba8f3b4f069240db240d1626c795a7fb6a9b059bbd18078b99d581a2bc5b6d`.
The driver authenticates the successful producer run/receipt, checks all package
hashes, and executes the exact exported operator files. Images are pulled
anonymously by digest; no runtime image is rebuilt or published. Baseline downloads
omit dependency source payloads and verify selected files against the published
checksums, followed by complete installation evidence/image archive validation.

The existing full CI, offline finalization, source review and anonymous image
acquisition evidence remain valid and are not rerun. Only new driver/trust checks
were run locally: 22 tests passed; workflow policy, Python syntax and browser
JavaScript syntax passed. No application image was executed locally.

The retained 2026-11-27 synthetic maintenance/browser procedures are adapted for
current frozen identities and the runner user. Online restore retains the stable
producer map and descriptor proofs, rather than treating daemon IDs as producers.
Public output uses a bounded allowlist of result JSON only; fixture credentials,
keys, journals and backups stay in private disposable runner directories. Both
application stacks are removed by always-run cleanup and the runner is discarded.
No Actions artifacts/caches are uploaded. No external provider credentials are
used, and synthetic policy replay does not prove a live provider connection.

This exercise does not qualify both backup acquisition directions, every
classic/containerd ordering, external services, large-scale capacity, or internet
TLS/domain provisioning. Those remain separate release-scope decisions/checks.
Browser newer-release states use explicitly mocked update responses; login,
library, catalog, notifications and disabled-update state use the actual app.

Hosted execution results:

- Upgrade run [46977979852](https://github.com/RogelioRomo/ratefreak/actions/runs/46977979852): success, retained without repetition.
- Fresh run [46978034441](https://github.com/RogelioRomo/ratefreak/actions/runs/46978034441): installation, HTTPS/session, restart and saved-code recovery passed; restore refused copied current policy files with runner ownership. This was a fixture adaptation error: service policy files must retain UID/GID 10001. Corrected fixture ownership with a regression check; only fresh journey is rerun. No app image change.
- Corrected fresh run [46978773377](https://github.com/RogelioRomo/ratefreak/actions/runs/46978773377): success, including real Chromium checks and successful cleanup. The app/maintenance phase took 115.027 seconds; the complete job including browser installation took approximately 3 minutes 20 seconds.

`fresh.json` and `upgrade.json` retain the allowlisted result objects from the
successful authenticated jobs' logs. Upgrade app qualification took 155.390
seconds and preserved all 36 original tables with exact original rows/schema,
migration history, artwork and keys. Fresh maintenance verified 36 tables,
nonempty post-snapshot erasure/provider policies, guarded restore, idempotent
replay, unaffected table fingerprints and artwork/key archive hashes. Chromium
verified trusted HTTPS, actual library/catalog/notifications, role denial and
both light/dark layouts at widths 1440, 768, 390 and 320.

Only the fixture correction was retested locally (6 focused tests passed).
The successful upgrade and previously completed CI/source/offline qualification
were reused. No app image rebuild or developer installation access occurred.
The final GitHub API check confirmed v0.1.2 remained `draft: true` with
`published_at: null`. Source/offline distribution decisions, cross-mode backup
qualification and full classic/containerd switching coverage remain open.
