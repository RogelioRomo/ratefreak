# Portable operator tooling verification — 2026-12-02

The two remaining independent review findings are fixed in bf99c8c: packaged anonymous acquisition precedes independent pulls; acquisition receipts belong to individual finalization attempts and are copied to canonical names only inside attempt downloads. Interrupted attempts retain their files without blocking retries.

Verification: 62 focused tests, then 259 release-tooling tests passed. Workflow policy and whitespace checks passed. Prior 132 operator tests remain applicable because this continuation changed no operator implementation. No repeat source/security audit, app build or local Docker import/run.

`real-frozen-export.json` records export from exact committed tooling against the retained v0.1.2 installation archive. All eight runtime-mounted files match byte for byte; both exported CLI entry points load independently of checkout imports. The supplemental archive is 53,173 bytes. Original application revision, tag, installation archive and image/source bytes remain unchanged.

These are packaging checks. Hosted finalization and the full classic/containerd, acquisition-mode and operational matrix remain pending. No runtime registry publication or GitHub release publication is authorized by these results. Final exact qualified inventory requires owner review.

Hosted continuation: Verify run 46933758831 passed all 15 checks and 821 backend tests on cd616ef. First finalization run 46934275266 stopped before acceptance: Actions artifact ZIP endpoint returned HTTP 415 because producer_receipt sent application/octet-stream rather than the standard GitHub API Accept header. Exact live read reproduced the response and endpoint. A regression reproduces the 415; the one-line fix uses the existing request default. All 24 registry-workflow tests pass, and both actual candidate/source producer receipts download and match their expected immutable digests. Reuse preceding complete CI; skip another full application CI run for this isolated request-header fix under the owner's explicit focused-testing preference. Retry finalization is still required.
