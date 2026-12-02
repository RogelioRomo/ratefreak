# Online-first delivery implementation

Spec: docs/superpowers/specs/2026-12-02-online-first-delivery-design.md. Execute inline in the existing isolated worktree. No new independent reviewer is authorized; the owner already limited review to one completed branch review. The owner approved the delivery approach on 2026-12-02.

1. Add verified bounded selection reads to staging; share authenticated envelope metadata parsing with full restoration. RED selected closure/tamper/size/provenance tests, then GREEN staging tests.
2. Separate registry metadata validation from actual daemon inspection while preserving full existing validation. Add proof-based online packaging without requiring runtime/source archives; full packaging remains unchanged. RED missing/substituted proofs and metadata tests, GREEN registry/online tests.
3. Implement small online publication envelope and strict validation; record immutable references to separately retained source/offline inventory. RED closure/source-binding tests, GREEN new delivery tests.
4. Add publish-online and anonymous-online driver paths with phase timings, owner approval/provenance gates, metadata-only existing-image checks and lazy missing-image restore/push. Wire workflow dispatch without expanding permissions/artifact retention. RED driver/policy tests, GREEN affected suites and workflow checks.
5. Update operator/release delivery documentation and evidence; commit, integrate and push using existing owner authorization. Dispatch publish-online with unchanged qualified digest and approved inventory. Confirm actual new job execution and collect bounded receipts/anonymous results when complete. No GitHub release publication; remaining live operational matrix stays explicit.

Implementation evidence: Tasks 1–4 implemented inline. Selected envelope tests 10 passed; identity/online/GHCR tests 49 passed; workflow guards 17 passed; online delivery/recovery tests 7 passed. Real frozen metadata rehearsal: 27.51 seconds, 14,479,258-byte installer, 30,092,695-byte small publication envelope; no Docker operations or registry writes. Final affected-suite verification and hosted qualification remain before completion.

Task 5 complete for the delivery split: commit 4ebcf14 integrated/pushed; hosted run 46965823066 passed (publication 88s, anonymous packaged acquisition 77s). Producer receipt and source/offline bindings independently verified. See online-first.json. GitHub release remains draft and broader operational release gates remain explicit.
