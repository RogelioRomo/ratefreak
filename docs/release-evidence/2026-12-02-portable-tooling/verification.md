# Portable operator tooling verification — 2026-12-02

The two remaining independent review findings are fixed in bf99c8c: packaged anonymous acquisition precedes independent pulls; acquisition receipts belong to individual finalization attempts and are copied to canonical names only inside attempt downloads. Interrupted attempts retain their files without blocking retries.

Verification: 62 focused tests, then 259 release-tooling tests passed. Workflow policy and whitespace checks passed. Prior 132 operator tests remain applicable because this continuation changed no operator implementation. No repeat source/security audit, app build or local Docker import/run.

`real-frozen-export.json` records export from exact committed tooling against the retained v0.1.2 installation archive. All eight runtime-mounted files match byte for byte; both exported CLI entry points load independently of checkout imports. The supplemental archive is 53,173 bytes. Original application revision, tag, installation archive and image/source bytes remain unchanged.

These are packaging checks. Hosted finalization and the full classic/containerd, acquisition-mode and operational matrix remain pending. No runtime registry publication or GitHub release publication is authorized by these results. Final exact qualified inventory requires owner review.
