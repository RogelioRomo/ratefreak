# Smaller-download tooling implementation verification

Date: 2026-11-29. Scope: development implementation, not exact-image release qualification.

Implemented format-2 offline installation verification/loading, separate
source-only/full release verification, deterministic independent source packs,
uncompressed installation tar, complete publication validation, resumable
finalization, explicit five-image baseline transitions and current operator docs.
The implementation branch uses `0.1.1-dev.1`; no stable tag was created.

## Verification

The complete development verifier passed all 15 checks, including 821 backend
executions with zero skips, 1,103 frontend tests, tooling, lint/typecheck, frontend
build, API publish and EF model consistency. The allowlisted
[development summary](development-verification.json) is preserved unchanged.
It identifies the clean starting revision `9fedc61`; the run overlapped review
fixes and is **not** an exact-revision qualification receipt. Backend/application
behavior did not change during review. Raw logs/TRX remain private temporary
verification output rather than release assets.

After the final code fixes, [tooling verification](tooling-verification.json)
passed all 244 tests: 116 operator, 108 release and 20 compliance tests. Python
compilation and diff whitespace checks passed. Local documentation links were
checked. New fixtures exercise offline runtime-only verification, mandatory full
source/publication checks, exact five-image metadata/imports, source coverage and
native bindings, unsafe/duplicate archive members and JSON properties, canonical
pack names/formats, deterministic grouping, cap boundaries and interrupted resume.

Separate fresh-context standards and spec reviews identified and drove fixes
for legacy candidate resume, exact predecessor pinning, candidate storage before
baseline startup, interrupted promotion, private/source payload leakage into the
runtime closure, checksum failure handling and source archive schema/formats.
Each code correction has regression coverage observed failing then passing.
No review findings remain deferred.

## Implementation decisions

- Execute the existing design inline in an isolated managed worktree. The owner's
  implementation request supersedes earlier planning-only wording; publication
  remains separately authorized. No persistent instance was changed.
- Preserve format-1 finalization and evidence scope. Format 2 additionally requires
  hash-bound baseline identity/reference files and preservation evidence. The
  explicit historical baseline option cannot qualify format 2. If misunderstood,
  old evidence could be overclaimed; receipts and docs label its limited scope.
- Use deterministic PAX tar for long supported flat material names, preserving
  original bytes and normalized metadata. Consumers requiring USTAR are outside
  the documented archive contract.
- Keep `0.1.1-dev.1` until a stable candidate is frozen after review. Consumers
  needing a stable release must complete the qualification gates below.

## Remaining release gates

Build and tag a new exact stable 0.1.1 candidate after code integration/review.
Generate and review source/security evidence bound to those new image IDs; old
source sidecars cannot merely be relabelled. Run isolated offline fresh install,
upgrade from the complete published 0.1.0 bundle, recovery and current erasure/
provider-policy replay. Measure actual runtime/source/outer-download totals and
largest asset, prove zero dependency-source packs in the installation closure,
and run `verify-publication` on the final real files.

Retain the original published 0.1.0 manifest and full sources; its manifest SHA-256
is pinned by the initial baseline selector. Obtain fresh explicit owner
publication authorization, then verify every uploaded payload through anonymous
public downloads. No 0.1.1 build, qualification, upload or publication is claimed
by this implementation record.
