# Portable operator tooling verification — 2026-12-02

The two remaining independent review findings are fixed in bf99c8c: packaged anonymous acquisition precedes independent pulls; acquisition receipts belong to individual finalization attempts and are copied to canonical names only inside attempt downloads. Interrupted attempts retain their files without blocking retries.

Verification: 62 focused tests, then 259 release-tooling tests passed. Workflow policy and whitespace checks passed. Prior 132 operator tests remain applicable because this continuation changed no operator implementation. No repeat source/security audit, app build or local Docker import/run.

`real-frozen-export.json` records export from exact committed tooling against the retained v0.1.2 installation archive. All eight runtime-mounted files match byte for byte; both exported CLI entry points load independently of checkout imports. The supplemental archive is 53,173 bytes. Original application revision, tag, installation archive and image/source bytes remain unchanged.

These are packaging checks. Hosted finalization and the full classic/containerd, acquisition-mode and operational matrix remain pending. No runtime registry publication or GitHub release publication is authorized by these results. Final exact qualified inventory requires owner review.

Hosted continuation: Verify run 46933758831 passed all 15 checks and 821 backend tests on cd616ef. First finalization run 46934275266 stopped before acceptance: Actions artifact ZIP endpoint returned HTTP 415 because producer_receipt sent application/octet-stream rather than the standard GitHub API Accept header. Exact live read reproduced the response and endpoint. A regression reproduces the 415; the one-line fix uses the existing request default. All 24 registry-workflow tests pass, and both actual candidate/source producer receipts download and match their expected immutable digests. Reuse preceding complete CI; skip another full application CI run for this isolated request-header fix under the owner's explicit focused-testing preference. Retry finalization is still required.

## Publication connection handling

Publication run 46941554605 reported `Remote end closed connection without response` during startup. The prior driver erased request context. GHCR and GitHub read request opening now retries this specific connection closure at most three times with 1/2-second backoff; POST/PUT remain single attempt. Exhaustion reports method, hostname and path, omitting query strings and credentials. Response-body failures and HTTP errors remain failures.

Focused transport/workflow/staging verification: 44 tests passed, including regressions observed failing before the implementation. Live read-only GitHub repository and exact qualified GHCR manifest verification passed. No image download, rebuild, full-suite repeat or re-finalization: ghcr.py and registry_workflow.py are outside the exported operator allowlist. Frozen qualified envelope and approved publication inventory are unchanged. Existing full CI is reused; this transport-only commit skips unrelated CI.

## Incomplete runtime upload recovery

Run 46942778396 published API/web, then tools failed with `unknown blob`; run 46947422915 published tools, then PostgreSQL failed identically after layer upload. Live registry reads confirm unchanged API/web digests, tools digest `sha256:977618cedc4726a2ce8dabf78ba634c30a8397108c26a5887bf4e54d565816a7`, and absent PostgreSQL/Caddy version manifests.

The trusted hosted publisher now retries only the exact terminal Docker `unknown blob` error, at most three pushes, with 5/10-second delays. Before a repeat push it checks the version manifest: a visible manifest returns to the existing full identity validator instead of being overwritten. Other failures stop immediately. Output is spooled to a temporary file and diagnostic matching reads only its bounded tail. Four recovery regressions observed RED then GREEN; affected workflow/registry/GHCR suites: 63 passed. No builds, broader repeated tests, or re-finalization; frozen operator and approved inventory unchanged.

## Publication time budget

Run 46952978505 was cancelled after 45 minutes. GitHub check annotation: `The job has exceeded the maximum execution time of 45m0s`. Its log reached digest pulls for PostgreSQL and Caddy after the three application roles. Increase only the publish job timeout from 45 to 90 minutes; use existing source/application/transport test results, with workflow policy validation for this configuration-only adjustment. No frozen bytes or approval inputs change.

## Owner-approved online-first delivery

Normal `publish-online` restores only authenticated qualified metadata, reuses existing registry descriptors without layer pulls, and publishes a small installer/envelope; source and offline assets remain separately retained. Missing runtime archives are restored and verified lazily. The independent anonymous job still pulls all five immutable image digests through the shipped operator. Source/offline validation remains available through the original workflow. See `online-first.json` for actual 27.51-second read-only rehearsal timings and sizes. Final release tooling verification: 281 tests passed; workflow policy and diff whitespace checks passed. Reuse prior application/operator/source evidence. Hosted end-to-end result remains pending; no GitHub release publication authorized.

Hosted result: [run 46965823066](https://github.com/RogelioRomo/ratefreak/actions/runs/46965823066) passed. Publication job 88 seconds; independent anonymous packaged acquisition job 77 seconds. Actual payloads: 15,270,250 metadata bytes restored for publication, 30,092,695-byte small envelope, 14,479,258-byte online installer. All five complete digest pulls passed through the delivered operator. Independently retrieved producer artifact and bounded GHCR envelope/source-reference records match the unchanged approved qualified digest/inventory. Publication digest `sha256:ceba8f3b4f069240db240d1626c795a7fb6a9b059bbd18078b99d581a2bc5b6d`. GitHub v0.1.2 remains a draft; full operational matrix and usable separate source/offline links remain before actual release approval. No tests repeated for this evidence-only update.
