# Smaller Release Downloads Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking. Delegation requires an explicitly selected execution workflow.

**Goal:** Ship 0.1.1 with one installation download that excludes dependency sources, while separately delivering and verifying matching sources.

**Architecture:** Version the installation manifest to format 2 and hash-bind a small source index. Keep runtime verification offline and separate from mandatory full source/publication verification. Package the runtime manifest closure into one downloadable tar and sources into independently usable archives.

**Tech Stack:** Existing Python standard-library release/operator tools, Docker Compose, GitHub release assets and existing unittest suites.

**Spec:** [Proposed design](../../specs/2026-11-28-smaller-release-downloads-design.md). Status: owner requested implementation on 2026-11-29. Tooling, documentation and exact local candidate qualification complete; owner-authorized publication and all remote/anonymous asset checks are complete.

New runtime/source integration fixtures live in `deploy/release/test_source_delivery.py` with reusable `source_delivery_fixture.py`; existing format-1 operator tests remain unchanged. See [implementation verification](../../release-evidence/2026-11-29-smaller-downloads-implementation/README.md).

## Global Constraints

- Target 0.1.1; single-host Linux amd64; retain all five image roles and existing operator safety requirements.
- Preserve published 0.1.0 bytes, tags and receipts. Format-1 validation retains its full source requirement.
- Runtime verification needs no source archives and performs no network access.
- Release preparation/publication requires complete source verification; no skip switch.
- Every public asset must be strictly below 1,900,000,000 bytes. Source grouping target: 512 MiB input bytes; oversized individual materials go alone and must fit the final asset cap.
- Original material bytes and original notices remain preserved. No deeper source deduplication or image slimming in this scope.
- The owner requested implementation on 2026-11-29. Develop on the isolated implementation branch. Do not touch persistent instances or publish without separate authorization. Promote development version to stable only when freezing the reviewed exact candidate.

## Review Focus

- A runtime-only directory must install offline but must never pass full publication validation.
- A published format-1 bundle must remain usable as the 0.1.1 baseline without bypassing its source checks.
- Cross-release source indexes, archives and native sidecars must fail before release finalization.
- An outer install tar must not accidentally include source packs, private scratch data or unsafe members.
- Interrupted source packaging/resume and a partial upload list must never yield a publishable release or overwrite retained artifacts.

## Files and responsibilities

- `deploy/self-host/release_bundle.py`: version dispatch and unchanged operator loading boundary.
- `deploy/self-host/release_manifest.py`: shared runtime/evidence checks and preserved format-1 contract.
- New `deploy/release/source_delivery.py`: source index validation, archive/material mapping and existing coverage/native verification integration.
- New `deploy/release/distribution.py`: deterministic source grouping, runtime outer archive, upload inventory and publication validation.
- `deploy/release/prepare.py`: candidate/finalization orchestration using full release checks.
- `deploy/release/acceptance.py`: explicit baseline/candidate reference selection and upgrade receipts.
- `deploy/release/bundle.py`: operator/source/release/publication verification CLI.
- Tests beside these modules; existing compliance validators remain authoritative.
- Workflow and current release/operator guides: expose the new download and full-release verification contracts.

### Task 1: Versioned runtime verification

**Files:** Modify `deploy/self-host/release_bundle.py`, `deploy/self-host/release_manifest.py`, `deploy/release/bundle.py`; create `deploy/release/source_delivery.py` and `deploy/release/test_source_delivery.py` for the small index parser; extend `deploy/self-host/test_release_bundle.py` and `deploy/release/test_reference_manifest.py`.

**Interfaces:** Preserve `validate_bundle(directory: Path, manifest_name='release-manifest.json') -> dict` and `load_bundle(...)`. Produce `validate_source_index(index: dict, installation_manifest: dict) -> None` in the new source module, checking index schema/identity without accessing source packs. Add format-2 dispatch; factor shared runtime evidence checks without altering format-1 semantics.

- [x] Write failing tests: `test_format_two_runtime_bundle_needs_no_source_archives`, `test_format_one_still_requires_sources`, `test_source_index_is_required_and_hash_bound`, `test_format_two_requires_five_images`, `test_unknown_format_is_rejected`, `test_format_two_review_candidate_is_not_installable`. Assert source checks are absent only for verified format 2, and wrong index version/revision/platform/image IDs fail.
- [x] Run `python3 -m unittest discover -s deploy/release -p test_source_delivery.py`; confirm the new format-2 cases fail for unsupported-format behavior. Keep `deploy/self-host/test_release_bundle.py` unchanged as the legacy regression proof.
- [x] Implement explicit format branches and required non-source file sets, maintaining runtime notices, inventories, reports, fresh/upgrade evidence, image identities and pre-import tag checks. Keep source-dependent format-1 validation separate from runtime checks.
- [x] Extend loader tests: valid format 2 imports five exact images; corrupt runtime/index metadata invokes no imports and preserves selected-instance state. Add CLI success-text assertions that describe installation verification accurately.
- [x] Run focused bundle, source-index and reference-manifest tests; all existing format-1 fixtures and new format-2 runtime/index cases must pass. Commit the coherent runtime/index slice without weakening existing tests.

### Task 2: Source index and full verification

**Files:** Extend `deploy/release/source_delivery.py` and `deploy/release/test_source_delivery.py`; modify `deploy/release/bundle.py`, `deploy/self-host/release_manifest.py` and relevant source/reference tests.

**Interfaces:** Consume Task 1's `validate_source_index(index: dict, installation_manifest: dict) -> None`. Produce `validate_sources(sources_directory: Path) -> dict` returning the source index, `validate_source_delivery(installation_directory: Path, sources_directory: Path) -> dict` and `validate_release(directory: Path, sources_directory: Path | None = None) -> dict`. The latter returns the installation manifest after full verification. CLI `verify-sources SOURCES_DIRECTORY` needs no runtime directory; `verify-release INSTALL_DIRECTORY` takes optional `--sources-directory`, defaulting to the install directory. Use lazy imports/separate helpers to avoid validator import recursion.

- [x] Write failing fixture tests: full verification fails on missing packs even when runtime verification passes; source-only verification passes without runtime images/outer install tar; matching separate-directory sources pass full verification; wrong release/index identity, inventory snapshot mismatch, wrong member bytes, omitted coverage, reference mismatch and mismatched web native sidecar fail.
- [x] Add unsafe filename, symlink, path traversal, duplicate/extra member and repeated JSON-property cases. Assert isolated extraction never writes into the installation/instance directories and temporary material is cleaned after success/failure.
- [x] Run `python3 -m unittest discover -s deploy/release -p test_source_delivery.py`; verify expected failures before implementation.
- [x] Implement the exact source-index schema in the design, safe member mapping and hash/size checks. Reuse existing `source_inventory`, `reference_sources` and compliance/native validators; retain original source review/exception semantics. Keep runtime validation limited to the small source-index identity/schema checks.
- [x] Implement full verifier wrappers and CLI dispatch; format-1 `verify-release` delegates to existing full validation. Source-only verification uses the indexed application/reference inventory snapshots; full verification compares those snapshots and source-index bytes to the validated installation copies. Add CLI tests for offline source-only verification without image files and success text that distinguishes declared-inventory coverage from actual image inspection.
- [x] Run both Task 1 and Task 2 focused suites; all existing format-1 fixtures and new format-2 cases pass. Commit the runtime/index/full-verification slice.

### Task 3: Source archives and one installation download

**Files:** Create `deploy/release/distribution.py`, `deploy/release/test_distribution.py`; use Task 2 validation APIs.

**Interfaces:** Produce `package_sources(materials_directory: Path, output_directory: Path, identity: dict, images: dict, reference_images: dict) -> dict` returning the source index; `package_installation(directory: Path, output: Path) -> Path` producing the versioned outer tar; `validate_publication(directory: Path, downloads_directory: Path) -> dict` returning measured sizes and expected upload identities. Output directories/files must be fresh and never replace retained output.

- [x] Write failing tests for deterministic sorted grouping, original material byte preservation, an above-target material placed alone, indexed coverage/reference records and conflicting source names. Use small configurable internal fixture thresholds to exercise boundaries without multi-GB tests; production defaults remain exact design values.
- [x] Add tests asserting the installation tar contains exactly one versioned root with `release-manifest.json` plus its indexed files, including the small source index. It must contain no dependency-source packs, unrelated files, symlinks, private directories or byte slices.
- [x] Add cap tests: an asset at 1,900,000,000 bytes is rejected; a smaller fixture passes. Test interrupted packaging leaves no completed upload inventory, and rerunning into existing finalized output refuses overwrite.
- [x] Run `python3 -m unittest discover -s deploy/release -p test_distribution.py`; confirm expected failures.
- [x] Implement deterministic tar/gzip metadata, source archive mapping, full runtime closure packaging and safe re-extraction verification. Include exact application/reference inventory snapshots in the source packs. Produce `DEPENDENCY-SOURCES.md`, `SHA256SUMS` and local-only `publication-files.json` with every expected upload name, bytes and SHA-256. The checksum file covers all uploaded payloads except itself; the internal inventory additionally hashes that final file and is not uploaded or self-indexed. Publish the outer runtime tar, source index/packs, source guide, checksums and a separate copy of `installation.tar.gz` so source reviewers obtain verifier tooling without images. Other unpacked staging files are not additional required downloads.
- [x] Implement `validate_publication`: invoke `validate_release`, compare upload inventory, source-index copy, checksum list, archive contents and asset caps. Require complete source upload coverage even when runtime closure is valid. Never contact GitHub or publish.
- [x] Run source-delivery/distribution tests; verify two runs from equivalent clean inputs produce identical source packs and index. Commit this packaging slice.

### Task 4: Candidate finalization and workflow integration

**Files:** Modify `deploy/release/prepare.py`, `deploy/release/acceptance.py`, `deploy/release/bundle.py`, `deploy/release/test_prepare.py`, `deploy/release/test_acceptance.py`, `deploy/release/test_workflows.py`, `deploy/release/workflow_checks.py` if needed, and `.github/workflows/release-candidate.yml`.

**Interfaces:** Existing `prepare`, `resume_candidate` and `--baseline-bundle` interfaces remain. They produce format-2 installation staging under `candidate/release/` and publication downloads under `candidate/downloads/`. Add CLI `verify-publication INSTALL_DIRECTORY --downloads-directory DOWNLOADS_DIRECTORY`, using Task 3's validator. It performs no publication.

Add `baseline_selection(repository: Path, identity: dict, bundle: Path | None = None) -> dict` returning `images`, `reference_images`, `version`, `revision`; use it for new finalization instead of discarding reference IDs through the old `baseline_images` map. Extend acceptance `run(identities, reports, baseline=None, keep=False, reference_images=None, baseline_reference_images=None, baseline_identity=None)` and CLI `--baseline-reference-images-json` / `--baseline-identity-json`. A five-image upgrade requires both baseline maps and identity; fixtures for the old synthetic baseline keep their explicitly historical scope.

- [x] Write failing finalization tests: missing/corrupt source materials block completion; valid reviewed sources produce both layouts; resume reuses exact retained image archives; incomplete packaging cannot leave a finalized/downloadable release. Assert format-2 review candidates stay noninstallable.
- [x] Add format-1 baseline tests using an exact-identity fixture with required sources; omitted legacy sources must fail. Add format-2 baseline tests that need only runtime files. In `test_acceptance.py`, assert initial startup uses baseline application and reference IDs, the transition switches all five to candidate IDs, missing baseline references fail before startup, and receipts retain baseline version/revision plus `baselineImages`/`baselineReferenceImages` and candidate maps. Test the predecessor identity contract.
- [x] Run `python3 -m unittest discover -s deploy/release -p test_prepare.py`; verify the new layout/source-boundary tests fail before changing orchestration.
- [x] Replace monolithic final source wrapping with Task 3 packaging after existing reviewed-material checks. Create/hash-bind the source index, perform full verification and exact candidate acceptance, then create and validate downloads before declaring finalization complete. Use atomic promotion of completed outputs; preserve the original review candidate and immutable-output rules.
- [x] Update workflow retention to include both review/staging and download outputs, and invoke full publication validation on successful finalization. Preserve provenance checks, immutable artifact IDs, read-only permissions and the rule that workflows never publish automatically.
- [x] Run prepare/workflow tests and the three tooling suites: `python3 -m unittest discover -s deploy/self-host -p 'test_*.py'`, `python3 -m unittest discover -s deploy/release -p 'test_*.py'`, `python3 -m unittest discover -s deploy/compliance -p 'test_*.py'`. Commit after all pass; resolve failures at their responsible layer.

### Task 5: Document the download paths and prepare 0.1.1

**Files:** Modify `docs/self-hosting.md`, `docs/releasing.md`, `docs/self-hosted-release-plan.md`, `docs/releases/0.1.1.md`, `docs/README.md`, `docs/STATUS.md`, `VERSION`, and `web/package.json` at release preparation time only. Add an ADR recording the runtime/source verification boundary.

**Interfaces:** Documentation must use the exact archive names, source index and CLI commands established above. Version changes align application/tool/image provenance; no reuse or relabeling of published images.

- [x] Write the installer walkthrough: download main tar and checksums, verify, extract, locate operator tooling, verify runtime, configure, load, explicitly prepare/migrate/start. Give a separate optional source-download/verification walkthrough and explain why the sources are not runtime prerequisites.
- [x] Update release preparation instructions to require `verify-publication` and every source asset before publishing. State that `verify` alone is not maintainer release clearance. Keep the legacy 0.1.0 reassembly instructions labeled for that version.
- [x] Document migration from 0.1.0 with the retained complete baseline, supported recovery and policy replay. Record next-release scope in STATUS; retain the published 0.1.0 evidence and links.
- [x] Promote `0.1.1-dev.1` to stable `0.1.1` and freeze a new exact candidate at release preparation time. Stable version/tag frozen locally at `bc9f283`; exact candidate qualification is recorded below. No push/publication occurred.
- [x] Run versioning tests and document-link/format checks; commit only the intended changed files, preserving unrelated maintenance edits.

### Task 6: Qualify the new release and measure the improvement

**Files:** Add dated 0.1.1 qualification/download evidence under `docs/release-evidence/`; update current qualification/release status when the work actually passes.

**Interfaces:** Use the new download artifact and exact candidate identity; use the retained published 0.1.0 baseline. Fresh and upgrade receipts bind the new application/reference image IDs.

- [x] Run the existing complete release verifier for the new revision, then current source/notice/security and operational qualification appropriate to the candidate. Do not reuse old passes as qualification for newly versioned images.
- [x] Extract only the main installation tar into an isolated directory with no dependency-source packs and no outbound network for verification/loading. Use already provisioned test tooling and explicit Docker image imports; prove no validation step tries to fetch sources. Run an isolated fresh install with disposable data.
- [x] Run the supported 0.1.0-to-0.1.1 upgrade and recovery/policy-replay acceptance. Compare data/artwork/key preservation and exact image selection. No production installation is involved.
- [x] Separately run `verify-publication` with all source packs present; delete/corrupt one pack in a disposable copy and prove full validation fails while the unchanged runtime-only copy still verifies. Restore fixtures by recreating the disposable copy, not editing frozen evidence.
- [x] Record runtime bytes, dependency-source bytes, outer-download bytes, largest asset and fraction saved against the measured 941,045,107-byte runtime / 3,266,796,459-byte source baseline. Assert no source pack is in the installation closure and every asset fits the cap.
- [x] Review exact artifacts, instructions and upgrade evidence. Independent artifact review and proof corrections are recorded in [qualification](../../release-evidence/2026-11-29-smaller-downloads-qualification/README.md).
- [x] Obtain fresh explicit owner authorization for 0.1.1 publication; the 0.1.0 authorization does not authorize this release.
- [x] When separately authorized, upload all expected assets to a draft, compare server hashes/sizes and source availability, publish without replacements, then verify anonymous download access and checksums for the full upload inventory. Save sanitized receipts and update STATUS.

## Plan review and handoff

The owner requested execution on 2026-11-29. The original proposal is retained as the implementation checklist. Tasks 1–5 and local Task 6 qualification are complete. The exact local tagged candidate, matching reviewed sources, offline/operational proof and download measurements are recorded; owner-authorized publication and actual remote/anonymous verification are complete; see [publication](../../release-evidence/2026-11-29-smaller-downloads-publication/README.md).
Review the two-manifest boundary, the single main download and separately usable
source archives first. Execution is inline in an
isolated checkout, retaining the current workspace's unrelated maintenance edits.
Do not commit the current mixed working tree wholesale.
