# Online-only release implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Status:** Complete for the owner-approved authenticated draft phase. Implementation is merged/pushed to `main`; real source upload, metadata-only publication, anonymous runtime acquisition, exact-installer startup/HTTPS and authenticated source downloads passed. Final assets are uploaded to the existing v0.1.2 draft and inventoried in [the evidence](../../release-evidence/2026-12-02-online-only-packaging/README.md). Public release publication remains unauthorized; anonymous source URL checks follow that separate decision.

**Goal:** Remove offline installation support and deliver an online installer with the existing verified dependency-source bundles.

**Architecture:** Decouple shared online identity/metadata verification from offline archive loading, remove offline product paths, and adopt the frozen v0.1.2 images into new hash-bound packaging. Preserve the existing dependency-source packs and verification; preserve image and data-recovery identity checks.

**Tech Stack:** Existing Python release/operator tools, Docker Compose, GHCR, GitHub Actions; no new runtime dependency or service.

**Spec:** `docs/superpowers/specs/2026-12-02-online-only-release-design.md`

## Global constraints

- Remove offline support, not merely its public download links. No legacy installation support is required.
- Keep application-data backup/restore, recovery and protected erasure/provider-policy replay.
- Keep source and installer assets in the existing v0.1.2 draft during owner-account testing; anonymous source checks follow separately authorized public publication. Publish dependency sources as separate versioned GitHub release assets. Full source preparation/verification/uploads are a separate explicit operation; routine stage/publish reads only small source metadata/receipts and never processes the dependency payloads. Preserve the current fast small-installer publish path.
- Preserve v0.1.2 tag, app revision `b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3` and the five published image digests. Create new packaging identities; never alter frozen receipts/envelopes.
- Keep the GitHub release in draft. Do not delete historical remote assets, public images or retained source/evidence.
- Preserve all seven dependency-source packs and their hashes; no source reduction, license-obligation audit or material filtering is in scope. Deliver updated first-party tooling source when the exported operator changes.
- Reuse passed checks unless changed behavior invalidates their scope. No app-image rebuild, full CI rerun, paid runner/storage/service, or local app execution is planned.
- Work in an isolated checkout. Maintain one execution ledger with current task, exact verification and decisions; no additional reviewer agents are requested by this plan.

## Review focus

- A clean downloaded installer must import without offline modules present: Task 2 isolated export test.
- A fifth-image conflict must preserve selection/migration state: Task 2 preflight regression.
- Existing dependency packs and transitive native build/relink inputs must remain unchanged: Tasks 1 and 3 inventory/hash checks.
- Old qualification must not be misrepresented as proof of changed operator bytes: Task 4 tooling-hash/evidence rejection tests.
- Source URLs must work anonymously after the job ends: Task 5 fresh-runner download/hash verification.

## Task 1: Pin the new packaging contract and retained source inventory

**Files:** Update the proposed spec with the exact online schema; create `docs/release-evidence/2026-12-02-online-only-packaging/source-retention.json` from the existing source index and verified asset inventory. No production code changes in this task.

**Interfaces:** Produces an exact five-image identity map, unchanged seven-pack source inventory, and the precise new online document/selection/source-reference schemas consumed by Tasks 2–4. Preserve existing source/backup identity keys or document their replacement explicitly.

- [x] Record the existing seven pack names, byte sizes and hashes, matching source-index hash, image map and prior verification evidence. Do not reacquire/recompile/re-audit unchanged dependency sources.
- [x] Pin exact schema keys and versions in the spec: five immutable registry mappings, canonical source/backup image identities, operator identity, retained source-index hash, optional separately indexed updated tooling source, and acceptance references. No `offline_manifest_sha256` or downloadable image-archive prerequisite in the new format.
- [x] Review that the schema supports unchanged dependency packs alongside new first-party tooling source. Record the separate GitHub release source-asset inventory and anonymous access method using existing free delivery.
- [x] Commit the inventory/schema decisions. Evidence review only: no Docker build, app tests or source repack.

## Task 2: Make the operator and exported installer online-only

**Files:** Create `deploy/self-host/release_metadata.py`; modify `deploy/self-host/ratefreak.py`, `online_release.py`, `deploy/release/online.py`, `image_identity.py`, `delivery_tools.py`, `bundle.py` and their focused tests. Retire `release_bundle.py` after migrating neutral consumers; no active offline loader remains.

**Interfaces:** Consumes Task 1 schema. `release_metadata.py` supplies the existing generic reader/version/path-validation contracts under neutral names. The public acquisition remains `pull_release(directory, inspect_image, pull_image, tag_image) -> dict`; its selection retains authenticated backup identities and all-five preflight semantics.

- [x] Add failing checks: `load-release`/offline verification commands unavailable; exact export imports/runs `--help` and online validation without offline modules; all-five conflict/unknown schema/tamper refusals; online acquisition and backup image-map verification remain valid.
- [x] Run only the new/failing cases to establish the missing behavior.
- [x] Extract shared helpers, implement the pinned online-native format, remove archive import commands/dispatch, and narrow the exported allowlist. Retain bounded descriptor proofs required by the frozen images. Avoid changing image-contained `entrypoint.py`, `maintenance.py`, Compose runtime behavior or Dockerfiles.
- [x] Run affected operator/acquisition/identity/export tests and isolated export verification. Expected: all applicable checks pass; no offline command or missing-module fallback in the shipped tree.
- [x] Commit the operator/schema change with its proof. Do not run hosted app journeys yet.

## Task 3: Preserve separately verifiable source delivery

**Files:** Modify `deploy/release/source_delivery.py`, `distribution.py` and focused tests only where online-native metadata or separate tooling source requires it. Update source guide generation and the Task 1 source-retention evidence. Existing source/compliance collectors remain unchanged.

**Interfaces:** Consumes Task 1 source inventory and Task 2 operator identity; produces a source reference/index and guide pointing to the unchanged dependency packs plus any matching updated first-party tooling source. A source verifier operates independently of offline runtime archives.

- [x] Add failing checks for missing/changed existing packs, mismatched source/image identity, missing updated tooling source and tampered source hashes. Assert all seven original dependency-pack byte identities are preserved.
- [x] Adapt source-index validation to the new online release identity. Preserve original dependency pack bytes, notices, patches and build/relink materials. Add a separately hash-bound tooling source asset when required; do not repack all dependencies to update first-party tools.
- [x] Run affected source/metadata tests and verify the real retained material/hash closure once if the validation path changes. Reuse prior compliance/build/source evidence for unchanged materials. Expected: all retained pack hashes match and new tooling source matches the exact installer export; no offline runtime archive is needed.
- [x] Record the separate source operation and its completed image/index/pack-hash-bound receipt, exact GitHub release asset names/URLs, and commit. No license audit, dependency-source reduction, native recompilation or repeated source acquisition.

## Task 4: Replace the offline preparation and publication paths

**Files:** Modify `deploy/release/prepare.py`, `registry_workflow.py`, `online_delivery.py`, `registry.py`, `workflow_checks.py`, `.github/workflows/release-registry.yml`, `.github/workflows/release-candidate.yml` and affected tests. Delete dead offline packaging branches/tests after their callers migrate.

**Interfaces:** Consumes Task 2 operator/new format and Task 3 source references. Produces a new immutable online packaging qualification and publication inventory bound to the unchanged five images and their original provenance.

- [x] Add failing checks: routine stage/publish accesses only the small source index/receipt and cannot fetch, unpack, repack or upload any dependency-source payload; absent/mismatched source receipts fail before publication; source validation/publication does not require offline installation output; retired workflow operations cannot dispatch; altered operator/source hashes invalidate old packaging acceptance; unpublished runtime conflict checks remain fail-closed.
- [x] Implement one normal online-only flow, keeping full source processing and GitHub asset uploads in the separate explicit source operation. Remove offline finalization, combined publication and offline download inventory generation. Adopt the existing qualified image metadata rather than rebuilding. Do not require previous experimental releases as an official upgrade baseline.
- [x] Retain private image transport only where the existing candidate build/review process still needs it; it must have no operator-facing archive loader or public download contract. Document any remaining internal archive purpose.
- [x] Run affected workflow/preparation/metadata tests and a read-only rehearsal on the real frozen inputs. Expected: new exported installer/source hashes validate; no offline product outputs; original image digests unchanged; no stale acceptance silently attached to new tooling.
- [x] Commit code and exact rehearsal evidence. No broad frontend/backend CI rerun.

## Task 5: Qualify final delivery, remove obsolete gates and document support

**Files:** Update `deploy/release/live_acceptance.py`, `.github/workflows/release-acceptance.yml`, related focused tests, `docs/self-hosting.md`, `docs/releasing.md`, `docs/self-hosted-release-plan.md`, ADR 0024 and the active release plans/checklists. Create final packaging evidence alongside the existing successful live evidence.

**Interfaces:** Consumes Task 4 immutable packaging and Task 3 public source inventory. Produces the exact owner-reviewable final GitHub asset inventory, qualified online installer and accessible source mapping. No release publication occurs in this task.

- [x] Remove offline installation instructions, offline support promises and cross-mode gates. Preserve historical evidence with a clear historical scope; preserve online Docker-store compatibility, backup/restore and recovery requirements.
- [x] Add focused checks for exact dispatch/input binding and authenticated draft source-download/hash verification; anonymous checks are deferred per owner clarification. Do not upload multi-gigabyte test artifacts or introduce persistent Actions caches.
- [x] On disposable public standard Ubuntu runners, download the final installer, run its exact exported CLI, pull all five digest-pinned images and perform fresh startup. Verify source assets through the authenticated draft release API with inventory/hash closure; permanent anonymous URLs are deferred per owner clarification. No local application containers.
- [x] Exercise upgrade or backup/restore again only if Tasks 2–4 changed the relevant selection/migration/backup behavior. If helpers moved without behavior change, reuse prior broader app results and run the narrower changed-boundary proof; record the rationale and exact tested operator hashes. No automatic repeat of the complete browser/recovery/provider suite.
- [x] Record evidence retained versus newly generated, remaining live-provider/store coverage, final byte/timing measurements and unchanged source-pack identities. Confirm draft status and present final assets for the owner's separate release-publication decision.
- [x] Commit documentation/evidence; do not rerun tests after evidence-only edits.

## Plan review

All requested removals map to Tasks 2, 4 and 5; source preservation/delivery to Tasks 1
and 3; unchanged-image adoption to Task 4; narrow requalification to Task 5.
This is a coordinated packaging change, not a one-line download deletion.
Task 1 pins the retained source inventory and schema before code consumers depend
on them. There is no source-obligation audit or reduction work. The second task
must not start with an unspecified packaging/backup identity contract.
