# Online Release Delivery Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Do not delegate unless the owner selects a delegated execution workflow.

**Execution update (2026-11-30):** The owner authorized implementation and an
isolated worktree. Tasks 1–5 and the Task 6 acceptance adapter/docs are implemented and fixture-tested. Live hosted build/storage, registry compatibility and operational qualification remain pending. `c00430c` is already integrated
into `main`, so the historical merge prerequisite is satisfied. No builds,
registry pushes, cloud runs or release publication have been performed for this
implementation.

**Binding owner constraint:** No paid services or overages. Before hosted
execution, verify account billing controls that block paid usage and qualify the approved
GHCR staging design for the frozen candidate/source closure. Large candidate
uploads to Actions artifacts are not authorized by this plan; 14-day retention
alone does not ensure zero cost. Tasks 4–5 implement that storage/provenance adaptation; the account controls and
live backend qualification remain required before execution. Insufficient free
capacity stops delivery; no paid runner, paid storage or local-build fallback.
The legacy candidate job is now disabled and its artifact upload removed; no workflow has been run. Independent review added a narrowly bounded producer-receipt artifact (at most 4 KiB JSON, 14 days), independently binding each GHCR digest to its run. Large image/source artifacts remain forbidden and $0 account stopping controls still apply. The owner approved narrowly scoped GHCR candidate staging on 2026-11-30, with exact-content approval required before release.

**Goal:** Offer a small online installer backed by public GHCR images, preserving offline delivery and exact-image qualification while keeping release builds off the owner's PC.

**Architecture:** Publish the five frozen candidate images without rebuilding. A separate online manifest binds registry digests to qualified config/layer identities; the existing operator pulls and validates the full set before activating it. Keep ordinary CI read-only and confine owner-approved staging/runtime writes to the named registry workflow.

**Tech Stack:** Existing Python standard-library tooling/unittest, Docker/BuildKit and Compose, GHCR, GitHub Actions and GitHub release assets.

**Spec:** [Online release delivery design](../../specs/2026-11-29-online-release-delivery-design.md). Implementation is authorized as recorded above; registry pushes and release publication still require separate explicit owner authorization.

## Global Constraints

- Integrate `smaller-release-downloads` through `c00430c` before implementation, after owner merge instruction. Plan files are currently saved in the main checkout; carry them into the implementation checkout without overwriting existing files.
- Choose a new version after 0.1.1 at execution time; never replace published tags/assets or rebuild images in the registry publishing job.
- Linux amd64; exact roles api/web/tools/postgres/caddy, including our qualified reference images.
- Runtime references use immutable registry digests; no floating `latest` tags, automatic upgrades or auto-migration.
- Release builds run on standard GitHub-hosted runners; no persistent build caches, local default builds or automatic paid-runner fallback.
- Source/notice/security/operational gates remain required for both delivery modes. Every release asset remains strictly below 1,900,000,000 bytes.
- Online archive target at most 25 MiB compressed, measured without stripping mandatory notices; report any required target revision.
- Preserve offline format-1 and format-2 behavior and all existing instance safety controls.
- Keep released registry digests. Retain only small review artifacts within verified free allowance, for at most 14 days; do not upload large candidates to Actions artifact storage. No automatic registry garbage collection.

## Review Focus

- OCI index/manifest digests differ from Docker local IDs: verify actual config and ordered layer identity instead of comparing unrelated hashes.
- The fifth pull can fail after four succeeded: preserve prior selection, migration markers and running services.
- A package can be private despite a public repository: require a clean anonymous full digest pull for every role.
- Publication retries can encounter an existing conflicting version tag: abort rather than overwrite or rebuild.
- Changing a workflow guard can accidentally permit writes elsewhere: preserve strict read-only checks outside one named publishing workflow/job.

## Files and responsibilities

New files follow existing sibling module/test conventions:

- `deploy/release/registry.py`, `test_registry.py`: accepted archive-to-registry identity, push planning, remote validation and retry receipts.
- `deploy/release/online.py`, `test_online.py`: online schema, exact file closure, deterministic packaging and shared metadata checks.
- `deploy/self-host/online_release.py`, `test_online_release.py`: local validation and digest pull/inspection orchestration, returning an existing-compatible selection.
- Existing `deploy/self-host/ratefreak.py`, `test_operator.py`: command parsing/locking/activation.
- Existing `deploy/release/distribution.py`, `bundle.py`, tests: combined online/offline upload inventory and explicit online validation CLI.
- Existing `workflow_checks.py`, `test_workflows.py`, `release-candidate.yml`; new `release-registry.yml`: bounded runner builds and isolated publishing permission.
- Current self-hosting/releasing/checklist docs, documentation index and a new dated evidence directory: operator guide, maintainer setup and proof.

### Task 1: Bind registry identities to frozen candidate content

**Files:** Create `deploy/release/registry.py`, `deploy/release/test_registry.py`; read existing archive checks in `deploy/self-host/release_bundle.py`.

**Interfaces:** `qualified_identity(archive: Path, image: dict, release: dict) -> dict` returns qualified archive ID, config digest, ordered diff IDs, runtime config, version/revision/platform. `validate_registry_identity(qualified: dict, remote: dict) -> dict` validates content and returns repository, registry manifest digest and expected local identity mapping. Network/CLI adapters are injected in tests; no writes in these functions.

- [x] Write failing tests `test_registry_digest_is_not_local_id`, `test_changed_config_is_rejected`, `test_reordered_layers_are_rejected`, `test_wrong_platform_or_labels_are_rejected`, `test_index_must_resolve_one_linux_amd64_manifest`. Assert serializer differences alone do not reject identical config/diff IDs and runtime configuration.
- [x] Run `python3 -m unittest discover -s deploy/release -p test_registry.py`; confirm failures identify missing new behavior. Add `test_local_id_must_equal_offline_qualified_id` to prevent config/layer equality from masking an incompatible selected identity.
- [x] Implement identity extraction using the existing safe archive parsing rules. Resolve descriptors with bounded depth/size and hash verification; do not infer local ID from a registry digest. Require every mapped `local_id` to equal its frozen offline image `id`. Preserve descriptors where needed; fail unsupported backend mappings explicitly.
- [x] Run the focused suite; require PASS. Record fixture cases for both Docker archive and OCI descriptor layouts supported by existing qualified bundles.
- [x] Commit `feat: bind registry manifests to qualified image content`.

### Task 2: Package and validate a small online release

**Files:** Create `deploy/release/online.py`, `test_online.py`; modify `distribution.py`, `test_distribution.py`, `bundle.py`; factor shared evidence validation in `deploy/self-host/release_manifest.py` only as necessary.

**Interfaces:** `validate_online(directory: Path) -> dict` is read-only and network-free. `package_online(directory: Path, registry_receipt: dict, output: Path) -> dict` consumes a fully verified offline release and Task 1 mappings, returning online archive metadata. Add `bundle.py verify-online DIRECTORY`; preserve existing verify commands. `validate_publication` gains keyword-only `online_directory: Path | None = None` so historical layouts stay verifiable. Define `validate_online_publication(directory: Path, downloads_directory: Path, online_directory: Path) -> dict` as the mandatory final registry-release gate: it checks both layouts and their combined inventory, requires the online argument and cannot fall back to offline-only verification. Before pushing, validate the original offline/source inventory and bind its SHA-256 to approval; after pushing, generate and verify a separate combined inventory referencing that original hash.

- [x] Write failing tests for exact five-role schema, duplicate/unknown keys and formats, safe closed file inventory, tool/evidence/source-index hashes, wrong release/revision, deterministic archive bytes and exclusion of image/source-pack payloads. Assert the offline validator rejects online-only directories. Assert `verify-online` makes no network/Docker calls.
- [x] Run `python3 -m unittest discover -s deploy/release -p test_online.py`; confirm expected failures.
- [x] Implement format-1 online documents exactly as the spec describes. Reuse archive safety and metadata/notice checks without weakening full offline evidence checks. Package an allowlisted closure with normalized tar metadata and gzip headers. Include the online archive in SHA256SUMS/upload inventory without changing historical layouts.
- [x] Run focused tests plus `test_distribution.py`, `test_reference_manifest.py` and self-host `test_release_bundle.py`; require PASS. Measure a real metadata-only packaging sample against 25 MiB target without builds.
- [x] Commit `feat: package verified online release downloads`.

### Task 3: Pull and activate a complete online image set

**Files:** Create `deploy/self-host/online_release.py`, `test_online_release.py`; modify `ratefreak.py`, `test_operator.py`.

**Interfaces:** `pull_release(directory: Path, inspect_image, pull_image, tag_image) -> dict` consumes Task 2 metadata and returns the existing selection schema with canonical local version tags/IDs. Callbacks accept digest references for pull/inspection and `(source, target)` for tagging. Add `pull-release --bundle PATH` under the existing `--instance-dir` CLI; activate only through existing `activate_selection` inside `instance_lock`.

- [x] Write failing tests: valid five-image pull/activation; invalid metadata triggers no Docker command; fifth pull failure leaves previous selection and migrated marker byte-identical; identity mismatch and local tag conflict abort; interruption/retry reuses matching images; operator lock prevents simultaneous selection; successful activation invalidates migration acceptance. Assert no start/migrate/build/prune commands are emitted.
- [x] Run `python3 -m unittest discover -s deploy/self-host -p test_online_release.py`; confirm expected failures.
- [x] Implement digest-only `docker pull --platform linux/amd64`, inspect config/layer/platform/label mapping, preflight/recheck existing local tag conflicts and assign canonical tags after the complete set verifies. Preserve existing selection mode/schema unless a compatibility test proves a new value is necessary. Do not add a second Compose stack.
- [x] Run new tests and existing `test_operator.py`, `test_reference_selection.py`, `test_release_bundle.py`; require PASS. Confirm prepare/migrate/start continue to use local immutable selections with no registry lookup.
- [x] Commit `feat: add verified online release selection`.

### Task 4: Make hosted candidate builds disposable and capacity-aware

**Files:** Modify `.github/workflows/release-candidate.yml`, `deploy/release/prepare.py`, `test_prepare.py`, `test_workflows.py`; create `deploy/release/runner_storage.py`, `test_runner_storage.py` for capacity/cleanup policy.

**Interfaces:** `check_capacity(path: Path, required_bytes: int) -> dict` records available/required bytes and rejects insufficient space. `required_bytes` derives from measured candidate + source + baseline staging needs with 20% headroom, persisted in the receipt; no fictitious universal constant. `cleanup_owned_resources(builder_name: str, task_directory: Path) -> dict` accepts only the job's generated builder and allowlisted task scratch. Builder environment is passed explicitly into existing build commands.

- [x] Write failing tests for insufficient capacity, measured budget receipt, failure cleanup ownership and refusal of global prune. Workflow assertions forbid persistent cache import/export, `actions/cache`, self-hosted/paid runner fallback and image rebuild during resume.
- [x] Run `test_runner_storage.py`, `test_prepare.py`, `test_workflows.py`; confirm expected new failures.
- [x] Add disk preflights at build/finalization/baseline boundaries and a dedicated job builder with cache disabled and bounded GC targets. Use `always()` cleanup for task-owned builder/scratch; retain required exact candidate outputs for review. Include a portable disk-use receipt. The owner approved GHCR candidate staging on 2026-11-30; disable the legacy Actions-artifact candidate job until its GHCR replacement is implemented in Task 5. Do not upload large candidate artifacts or enable paid fallback.
- [x] Run focused suites; require PASS. Qualification later measures real peak usage/time before asserting a standard runner is adequate. If it fails, split exact-artifact stages and remeasure without introducing local builds or silently paying for larger runners.
- [x] Commit `ci: isolate release builds and bound temporary storage`.

### Task 5: Publish approved candidates through a dedicated workflow

**Files:** Create `.github/workflows/release-registry.yml`; extend `registry.py`, `test_registry.py`, `workflow_checks.py`, `test_workflows.py`; modify `docs/releasing.md` with first-time package setup.

**Interfaces:** `publish_candidate(directory: Path, expected_inventory_sha256: str, registry_client) -> dict` requires the fully verified pre-push offline/source publication closure and returns five Task 1 mappings plus candidate/tag/artifact/run/approval identities. The client inspects existing version refs, pushes accepted loaded images and reads remote descriptors. Owner-approved revision: CLI takes an immutable GHCR envelope digest and expected inventory hash via environment variables; producer run/attempt/repository/actor provenance is corroborated against GitHub API. Workflow checks add a named policy for only `.github/workflows/release-registry.yml`; default `check(path)` remains read-only for other paths.

- [x] Write failing tests for incomplete sources, artifact/repository/run/tag/hash substitution, unapproved inventory, existing matching tag retry, existing conflicting tag rejection, interrupted push receipt and no rebuild. Add owner-only dispatch/rerun tests: reject a nonowner actor, nonowner triggering actor and mismatched approved inventory hash, even when an artifact claims approval. Assert package write permission occurs only in the approved publishing job; reject write permissions elsewhere and untrusted dispatch refs.
- [x] Run registry/workflow suites; confirm expected failures.
- [x] Implement trusted main workflow revision validation, exact artifact provenance and the pre-push offline/source publication verification before push. Require the combined online/offline publication check after mapping/package creation and before release readiness. Gate publishing on owner review of the bound inventory. Use a protected environment when supported; implement the explicit `RogelioRomo`-only manual dispatch fallback with both actor/triggering-actor checks and the approved inventory hash input. Record actor ID, repository ID, run ID, artifact ID and hash; artifact-embedded approval claims have no authority. Bind shell inputs through environment variables; full-SHA action pins; `GITHUB_TOKEN` with package-write permission only in the write job. Run trusted main-revision publication code, never candidate-supplied scripts, in that job.
- [x] Implement idempotent per-role push/inspect/receipt, followed by online metadata preparation. Keep the legacy candidate job disabled and ordinary CI read-only; the owner-approved staging exception is confined to the `stage` job of the same named registry workflow. Do not publish a GitHub release from this workflow. Retain review receipts in free job summaries and stage combined outputs in GHCR, preserving offline/source candidate bytes.
- [x] Document first-time owner package visibility/repository linkage setup and implement the separate fresh runner/job requiring all five anonymous full digest pulls without registry credentials. Live proof remains Task 6. A private package blocks readiness. Do not patch frozen image labels to fix linkage.
- [x] Run focused tests; require PASS. Commit `ci: publish approved release images to ghcr`.

### Task 6: Qualify both delivery modes and document operation

**Files:** Extend `deploy/release/acceptance.py`, `test_acceptance.py`, `test_online_release.py`; modify `docs/self-hosting.md`, `docs/releasing.md`, `docs/self-hosted-release-plan.md`, `docs/README.md`; create `docs/release-evidence/YYYY-MM-DD-online-delivery/` during actual qualification.

**Interfaces:** Acceptance adds an explicit online acquisition adapter that calls Task 3, then reuses the existing five-image application/reference selection and operational assertions. Retain separate receipt fields for acquisition mode, anonymous status, exact digest/config/layer mapping, baseline identity and tested operations.

- [x] Write failing integration assertions for online acquisition reaching the existing exact-image acceptance harness, a real offline-to-online five-image transition and source/publication gate preservation. Require the final combined validator to reject a missing online directory/asset; the pre-push validator must still validate the complete original offline/source closure without registry access. Add missing/private digest and registry-unavailable failure cases preserving the old instance selection.
- [x] Run focused acceptance and online suites; confirm expected failures, then implement the adapter and receipt fields.
- [x] Run all tooling suites: `python3 -m unittest discover -s deploy/self-host -p 'test_*.py'`, then equivalent commands for `deploy/release` and `deploy/compliance`; require PASS. Run the existing full release verifier when qualifying new images, not merely for these planning documents.
- [ ] On disposable hosted infrastructure, qualify anonymous fresh online install and real nonempty 0.1.1 offline-to-online upgrade, all five IDs, supported HTTPS, recovery/session/persistence, backup/restore and provider/erasure replay. Use retained published artifacts as the baseline. Keep the existing full source/security/offline qualification gates. Prove same-release offline-to-online and online-to-offline selection compatibility with identical local IDs, then restore an online-created backup using offline images and the reverse, without bypassing existing compatibility checks.
- [ ] Measure online/offline attachment bytes, cold/warm pull transfers where measurable, installed disk use and runner peak storage/time. Record unsupported measurements explicitly. Re-run offline no-network loading with the new release. Never claim the 25 MiB installer target describes total runtime download size.
- [x] Write operator steps for download provenance/checksum verification, online extraction, init, pull-release, prepare/migrate/start, explicit upgrades and coordinated restore. Explain release-image retention, retries, first-time package setup and cache policy. Validate commands against the real CLI.
- [x] Commit the implemented adapter/operator docs as `feat: connect online acquisition to release acceptance`. Full live qualification/evidence remains incomplete; do not mark Task 6 complete or invent a dated qualification directory.

### Task 7: Review and roll out the first registry-backed release

**Files:** New versioned release notes and current status docs; exact version selected only after plan approval. No changes to published 0.1.0/0.1.1 evidence.

- [ ] Review the complete diff and acceptance receipts against the spec, especially config/manifest/local ID mapping and the workflow write exception. Close blockers and rerun only affected checks.
- [ ] Stage the new online asset alongside the qualified offline/source uploads and validate the complete upload inventory. Verify registry digest pulls anonymously, online archive checksums and release-page links before requesting actual publication authorization.
- [ ] Present measured sizes/storage, all five image mappings, source/security/operational results and retained limitations for owner review. Actual registry pushes and release publication require explicit scope authorization as described in the spec; plan approval alone is not a publish instruction.
- [ ] After authorized publication, anonymously verify new release assets and registry images, retain small public receipts and update STATUS/release notes. Preserve older registry versions; no global Docker cleanup.
- [ ] At the next genuine release, prove online-to-online upgrade using two real qualified versions and record warm-layer download behavior. Until then, label that specific path unproven rather than synthesizing a second version.

## Plan self-review

Spec coverage maps identity to Task 1, packaging to Task 2, operator safety to
Task 3, storage to Task 4, publication trust/visibility/retries to Task 5,
operational/source compatibility to Task 6 and release authorization/retention to
Task 7. Each Review Focus item has a named negative test or explicit live gate.
All new files/interfaces above are proposed additions, not claimed existing APIs.
Builder review identified and this draft resolves: separate pre-push/final gates,
an enforceable owner-only approval fallback, and mandatory same-release identity
and backup compatibility across delivery modes. These are proposed engineering
defaults for the owner to review, not claims of previously approved choices.

## Existing tag correction (2026-11-30)

The owner confirmed that existing v0.1.2, with no GitHub release yet, is the next
release. Preserve its exact commit. The prior 0.1.3 preparation is withdrawn.
Trusted main may stage a reviewed ancestor tag only when differences are
confined to docs/, .github/workflows/, deploy/release/ and the exact host archive
validator deploy/self-host/release_bundle.py and its test_reference_selection.py
regression test (neither an image build input); reject any changed
application/dependency/version/runtime build input. Build in a clean temporary
detached checkout, with the verification driver from trusted main explicitly
targeting tagged source. Preserve current-main owner/public/billing dispatch
guards, provenance and frozen-candidate finalization/publication rules.

Regression proof: real Git fixtures preserve tag/main identity and exact source,
reject unrelated/missing refs and changed build inputs, clean temporary Git
metadata on success/failure, and prove verification uses the main driver with
the tagged source path. No additional review agent or live cloud action.


## Live qualification follow-up: split reviewed-source intake

1. Reproduce absent split support with ordered-input, reassembly, wrong owner/name/
   size, aggregate capacity and checksum tests. Preserve single-file compatibility.
2. Implement strict CSV input parsing (at most 32 parts), all-asset metadata
   preflight, bounded hash-verified reassembly and existing safe extraction.
3. Describe exact owner inputs in workflow/help; run source-intake and full release
   tooling checks. Prepare actual reviewed files only after payload/source review
   passes; record all part hashes/sizes. Do not upload, finalize or publish without
   required source evidence and the existing owner workflow actions.

UI source-upload follow-up: support explicit source_asset_id=draft as a read-only
lookup of exact owner-uploaded names on the matching owner-created unpublished
version draft. Still require ordered explicit hashes and full asset checks;
record resolved IDs. RED valid owner-draft import, then GREEN including wrong
author/tag/state, missing/duplicate parts and malformed hashes. No publishing
or new token permission; this avoids asking the owner to extract opaque IDs.
