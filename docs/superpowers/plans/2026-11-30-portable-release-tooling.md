# Portable release tooling implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans inline. The owner authorized one independent reviewer only; do not delegate implementation.

**Goal:** Install and qualify the unchanged0.1.2 candidate across classic/containerd Docker stores using separately bound corrected operator tooling.

**Architecture:** Frozen producer IDs, source revision, image/source archives and tag remain immutable. A shared hash-checked archive/config/descriptor proof resolves actual daemon IDs; execution uses those IDs while source/backup protocols retain verified producer IDs. Finalization exports an allowlisted trusted-main operator supplement and its identical first-party source, binds it in final/source inventories, and qualifies that exact entry point.

**Tech stack:** Python standard library, existing Docker/Compose operator and acceptance harness, existing GitHub/GHCR storage and owner guards.

**Spec:** docs/specs/2026-11-29-online-release-delivery-design.md, portable identity/tooling supplement amendment below.

## Global constraints

- Preserve v0.1.2 atb4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3, all frozen image archives, original installation.tar.gz and reviewed3GBsource input.
- No new local app image builds, paid runners/storage, broad Docker prune, automatic migration/start or public release.
- Keep raw config SHA256, ordered rootfs diffIDs, full runtime configuration/platform/release labels and descriptor hashes mandatory. Only IDs proved by those exact archives/digest references may activate.
- Do not silently repurpose a frozen manifest ID: record producer and observed execution IDs separately.
- Keep existing accepted risk/source limitations and owner approval of exact final inventory.

## Review focus

- A metadata-matching but unproved daemon ID must still fail; a valid config versus descriptor ID must pass.
- A conflict on the fifth role must leave prior selection and all canonical tags untouched.
- Cross-mode backups must compare a verified stable producer map, never trust IDs merely read from backup.
- An installer byte change, extra path, missing source or mismatched maintainer revision must fail closure verification.
- Test the actual packaged operator entry point; a trusted-checkout-only pass misses the original frozen-installer bug.

### Task1: Shared portable identity proof

Files: create deploy/release/image_identity.py and test_image_identity.py; adapt deploy/self-host/release_bundle.py, deploy/release/registry.py, and their tests.
- [x] RED real-format classic/containerd config/descriptor proofs, wrong-config/diff-ID/runtime/platform/unproved-ID and descriptor substitution cases.
- [x] Implement bounded JSON-serializable proof extraction/validation and exact observed-ID resolution; preserve frozen IDs.
- [x] Integrate offline load and registry inspection; GREEN affected tests; commit.

### Task2: Portable selection and backup protocol

Files: deploy/self-host/online_release.py, ratefreak.py, deploy/release/online.py, acceptance.py, prepare.py, release_manifest.py, and focused tests.
- [x] RED five-role acquisition, existing-tag conflicts, producer versus runtime ID separation, stable backup maps and fresh/upgrade evidence binding.
- [x] Deliver small hash-checked original archive descriptor proofs online, resolve actual execution IDs, retain producer maps and verify backup maps from those proofs.
- [x] Feed observed IDs to acceptance while retaining independently checked producer/proof maps in receipts; GREEN; commit.

### Task3: Trusted operator supplement and matching source

Files: create deploy/release/delivery_tools.py and tests; adapt prepare.py, distribution.py, source_delivery.py, online.py, release_manifest.py and docs.
- [x] RED deterministic allowlist/source export, maintainer/app identity separation, tamper/extra/missing files, offline/online entry-point closure and cyclic-binding refusal.
- [x] At finalization export only reviewed host/operator files from exact trusted Git commit; record maintainer revision plus original candidate/source/image identities. Generate canonical delivery-tools.tar.gz/json and identical first-party source material, without changing original installation.tar.gz.
- [x] Bind supplemental tools and execution proofs into final inventory/source index; make corrected supplement the actual offline/online operator; preserve legacy layouts for published predecessors.
- [x] Qualify the exact exported operator using trusted-main acceptance, isolated paths and unchanged runtime-mounted files; GREEN regression/actual packaging checks; commit.

### Task4: Hosted qualification and owner review

- [x] Finish reviewed-source staging, then run finalization only with the above fixes and successful CI. Successful finalization: run 46934608988.
- [ ] Exercise published0.1.1 baseline, fresh0.1.2, HTTPS/session/recovery/provider/erasure, both acquisition modes/orders and stable backup compatibility on clean classic/containerd stores. Record actual resource peaks/times and all remaining gaps honestly.
- [x] Present exact qualified inventory for owner approval before runtime publication; never treat source staging or independent review as publication approval. Owner approved on 2026-12-02; online-first publication and anonymous acquisition passed in run 46965823066.
