# Release storage measurement implementation plan

> **For agentic workers:** Execute inline using superpowers:executing-plans. No delegation.

**Goal:** Bootstrap honest build-storage evidence on a standard hosted runner without publishing a candidate or requiring an invented capacity profile.

**Architecture:** A separate owner-only manual read-only workflow measures the current main revision. A supervisor samples the filesystems containing checkout, runner scratch and Docker's data root once per second while a worker verifies source, builds the same five Dockerfiles without cache and exports their archives. Only a bounded JSON report is printed in the job summary; all generated payloads expire with the runner. The existing staging capacity requirement remains unchanged.

**Tech Stack:** Python standard library, existing release build helpers, pinned GitHub Actions, ubuntu-24.04.

**Spec:** Existing online release delivery design; owner explicitly requested the one-time cloud measurement on 2026-11-30 after being told that historical peaks were missing.

## Constraints and decisions

- Existing owner/public/current-main and recent $0 attestation validation applies to this separately named workflow. No registry login, package writes, source upload, cache publication or Actions artifact upload.
- Build measurements include source verification, five builds, archive exports and disposable builder cleanup. They exclude source review/finalization and baseline/operational qualification; the report must not be accepted as a complete capacity profile.
- Measurement images use run-specific temporary tags and official=false labels. No release tag required or consumed. No accepted candidate is rebuilt.
- Sampled peaks are lower bounds, not hard peak guarantees. Record elapsed time, per-filesystem initial/minimum free space, per-phase samples, archive sizes, success/failure and gaps.
- Abort below 2 GiB free space on any monitored filesystem, kill the worker process group, remove only the owned builder/scratch. The reserve is an emergency stop threshold, not a fabricated capacity estimate. Workflow timeout is 90 minutes; worker deadline is 80 minutes.
- Reuse the existing approved worktree. A release tag created before this tooling change may not identify the eventual current-main candidate; never move a remote tag automatically.

## Task 1: Measurement and workflow

- [x] Write failing tests for measured high-water tracking on distinct filesystems, low-space stop, subprocess failure/timeout, bounded report and dispatch/workflow policy substitution.
- [x] Add supervisor/worker/report CLI and read-only workflow; extend the shared dispatch guard to admit only the explicit measurement workflow when requested, preserving registry defaults.
- [x] Run focused measurement/trust tests, release suite, self-host and compliance regressions, workflow policy and whitespace checks.
- [x] Document dispatch instructions and remaining measurement gaps, commit the tested change, and integrate under the existing owner authorization. Actual dispatch requires the owner's authenticated GitHub session, which this environment lacks.

## Hosted execution

- [ ] Owner pushes integrated main and manually dispatches **Measure release build storage** from main. Inspect the resulting summary; no live measurement has run in this coding session.
