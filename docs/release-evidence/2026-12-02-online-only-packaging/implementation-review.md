# Online-only implementation review

Reviewed 2026-12-02. Implementation commit `1d1c68404334af516fad6550296269ae74981efa`
on isolated branch `online-only-release`; original branch base `de193a7`.
Hosted harness corrections through `c30f0bd` are integrated into `main`.
The plan requests no reviewer agents, so this is the author's review.

Implementation is integrated into main. Source operation, small publication,
anonymous runtime acquisition, exact-installer startup/HTTPS and authenticated
draft source downloads passed. Final draft assets are uploaded and inventoried.
The release remains draft pending the owner's separate public-publication decision.
See [final qualification](README.md).

## Verification

- Release tooling: `python3 -m unittest discover -s deploy/release` — 282 passed (final hosted-harness/policy tree).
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

The author pass identified no remaining code findings. Hosted testing then exposed
an ingress alias/ID mismatch in the new harness and a draft-listing permission
boundary; both have failing-then-passing focused regressions and successful live
proof after correction. No deferred minor findings. Completed real source and
hosted results are recorded in the final acceptance receipt.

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

## Completed authorized work and remaining publication boundary

The owner approved main integration; all three hosted runs passed and final assets
were uploaded to the existing draft. The final four small assets were downloaded
again and matched their qualified byte hashes and archive closure. All source pack
identities remain unchanged. No image build, local application containers or broad
browser/provider/recovery repeat occurred. Publishing the release still requires
separate owner authorization; anonymous final source URLs remain a post-publication
gate. The genuine two-version online upgrade and original coverage limits remain.

Additional rulings during hosted execution:

- A push-capable ephemeral token is required to list draft releases. Isolate this
  capability in a guarded source-GET job; keep startup read-only. Trusted source
  read code has API write capability, so its exact command/admission policy remains
  necessary. No persistent owner token is stored and no API write is performed.
- Correct the hosted Caddy override to use the selected immutable local ID, as
  the operator requires. This harness-only fix does not change exported tools or
  source packs; the new regression exercises the real compose contract.
- Repeat the narrow changed hosted boundary after its failure, while reusing the
  successful source operation, immutable publication and older broad app evidence.
  This obtains a complete successful run without another source rebuild/upload or
  browser/provider/recovery matrix.
- Keep later hosted acceptance external to the frozen installer/publication tree.
  The uploaded acceptance JSON and final inventory bind its hash; static receipts
  remain immutable. Verification consumers must distinguish static versus live
  scopes and use the accompanying actual hosted receipt.


The final evidence-only commit uses `[skip ci]` to honor the plan's instruction
not to repeat broad app CI when integrating this packaging change. GitHub's
[skip instruction](https://docs.github.com/en/actions/how-tos/manage-workflow-runs/skip-workflow-runs)
applies to push/pull-request triggers; the explicitly dispatched release jobs
remain available. The 278 release and 111 self-host unit checks above supply the
focused local verification. No workflow or branch protection is disabled.
