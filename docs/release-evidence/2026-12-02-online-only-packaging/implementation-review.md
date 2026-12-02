# Online-only implementation review

Reviewed 2026-12-02. Implementation commit `1d1c68404334af516fad6550296269ae74981efa`
on isolated branch `online-only-release`; original branch base `de193a7`.
The plan requests no reviewer agents, so this is the author's review.

Local implementation is ready for trusted-main integration and hosted testing.
The release remains draft and is not ready for public publication: completed
real source uploads/receipt and hosted qualification remain outstanding.

## Verification

- Release tooling: `python3 -m unittest discover -s deploy/release` — 278 passed.
  The existing Node/Git fixture required execution outside the sandbox; no app
  containers or image builds were involved.
- Self-host tooling: `python3 -m unittest discover -s deploy/self-host` — 111 passed.
- Workflow policy checks, diff whitespace checks and original retained identity/
  evidence comparisons passed.
- [Real frozen-metadata rehearsal](native-packaging-rehearsal.json): deterministic
  installer 3,821,124 bytes; source 43,612 bytes; 24 exported files; all eight
  frozen runtime identities unchanged. These exact-commit rehearsal outputs
  are not final hosted assets. No dependency payloads were processed.

## Review focus and findings

The exported installer imports and runs without offline modules. A new regression
also runs its exact `verify-online-publication` command against the native small
publication; review found and removed its old combined-publication arguments and
imports. Neutral receipt/provenance helpers avoid pulling producer/archive
modules into that command.

All-five identity/conflict preflight, native selection and original backup
producer identities retain focused coverage. The archived descriptor reader is
private build/review/provenance transport, with no image-loading operator command.
Historical qualification and source schema readers remain to verify the retained
immutable material, not to support old installation modes.

Source tests bind the original index/packs, current operator source and completed
receipt. Native producer tests reject dependency payloads before transfer, reject
missing/wrong approval before image access, and do not stage a source envelope
when upload fails. Review added an explicit source-producer workflow-commit to
exported-operator commit binding. Upload preflight hashes prepared assets without
repeating the full source reconstruction; its regression failed before that fix.
No-clobber draft uploads preflight all conflicts and reuse exact existing assets.

Only the exact owner/public/main guarded source uploader has contents-write in
the registry workflow. Hosted testing found GitHub hides draft listings from a
read-only token, so acceptance isolates draft-source GET verification in its own
owner/public/main guarded job with ephemeral contents-write. Its policy allows
only guard/source-read/summary commands. The following application-startup job,
anonymous gate and other producers retain contents-read. Public release creation and tag mutation are absent.
The native hosted gate approves exact installer/source hashes, extracts the
actual installer and runs its CLI. Draft sources are streamed and hash-checked
with account authentication; each payload is deleted afterward.

No unresolved code findings were identified in this author pass. No deferred
minor findings. Hosted behavior and real completed source upload/download closure
are deliberately unqualified until those jobs actually pass.

## Decisions and limits

- Use an isolated `/tmp` worktree without changing repository ignore rules.
  No product impact; workspace retention is needed while hosted tasks remain.
- Use author review because the plan explicitly excludes reviewer agents.
  This has less independence than a separate reviewer.
- Preserve the original index and seven packs; add current tooling source
  separately. A new source reference/validator is required for that separation.
- Keep old acceptance as provenance and require new exact-installer acceptance.
  Old app results cannot qualify changed operator bytes.
- Preserve original format-1 tooling allowlists for immutable source validation;
  use a separate native export schema. Changing those historical allowlists would
  invalidate retained source material.
- Sequence producer-loader deletion after consumer migration. That temporary
  intermediate state is closed in implementation commit `1d1c684`.
- Retire obsolete offline/cross-mode tests and keep data backup/recovery,
  producer identity and fifth-image refusal regressions. Old installation
  behavior is intentionally outside the supported product contract.
- Record authenticated-draft access explicitly. It does not prove anonymous
  public delivery; that gate follows separately authorized public publication.
- Keep the packaging sidecar external to the indexed installer to avoid a hash
  cycle. Static sidecar validation does not constitute hosted acceptance.
- Verify the five frozen public descriptors without pushing absent images.
  An absent/changed frozen image fails for investigation instead of silently
  replacing the reviewed image set.
- Confine contents-write to the separate sources job because GitHub asset upload
  requires it. Trusted workflow code still has that API capability; exact
  operation/owner/main admission must remain enforced. The acceptance workflow
  has a separately guarded source-read-only operation with the draft-visibility
  capability; application startup keeps read permissions.
- Qualify narrow fresh startup through operator-managed ephemeral-port HTTPS
  ingress. This covers external ingress and does not newly qualify built-in
  ports 80/443. Original broader app evidence retains its original scope.

## Remaining authorized work

After owner-approved trusted-main integration, run the separate full source
operation, small publication/anonymous runtime gate, and exact-installer hosted
startup/authenticated source-download gate. Record their actual hashes, timing,
byte totals and final draft inventory. Do not rebuild images or repeat the broad
browser/provider/recovery matrix. Publishing the release still requires separate
owner authorization; anonymous final source URLs remain a post-publication gate.

The final evidence-only commit uses `[skip ci]` to honor the plan's instruction
not to repeat broad app CI when integrating this packaging change. GitHub's
[skip instruction](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)
applies to push/pull-request triggers; the explicitly dispatched release jobs
remain available. The 278 release and 111 self-host unit checks above supply the
focused local verification. No workflow or branch protection is disabled.
