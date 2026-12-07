# PWA v0.1.3 release implementation plan

> **For agentic workers:** Use the current native session to execute these tasks. Focused investigators/builders own the explicitly assigned files.

**Goal:** Publish an online v0.1.3 installer for the existing v0.1.2 personal instance, leaving the server update to the owner.

**Architecture:** Preserve the native online release, exact five-image identity, separate dependency sources, and small publication contracts. Add native construction from an authenticated new candidate rather than routing new versions through v0.1.2-only historical adoption. Qualify the exact installer and a nonempty v0.1.2 upgrade before publication.

**Tech stack:** Existing Python release validators, Docker/GHCR and guarded GitHub Actions workflows.

**Spec:** `docs/releases/0.1.3.md`, `docs/releasing.md`, and the owner's authorization to publish v0.1.3.

## Global constraints

- App source is tag `v0.1.3`, commit `7d9b38761ac7ed4072b9d363a7af81caebd89de6`.
- Preserve the published v0.1.2 artifacts, hashes and historical evidence.
- Linux amd64, five immutable images, separate exact image-bound dependency sources.
- Standard free hosted runners, existing capacity admission, no persistent build cache or large Actions artifacts.
- Source review is specific to new artifacts; prior reviews carry forward only when their applicable component identities match.
- Physical iOS/Android testing remains explicitly outstanding for the owner.
- Do not update the personal server as part of release publication.

## Review focus

- Mismatched candidate, sources, configs or operator must fail before packaging/upload.
- New candidate provenance must never masquerade as old qualified-app evidence.
- Native operator sources must validate both in dependency packs and as separate current tooling sources.
- All five destination image tags must be checked before publishing any missing image.
- Acceptance must execute the exact installer and preserve actual pre-upgrade fixture data.

## Tasks

- [x] Prepare matching version files and release notes, preserve withdrawn local ref, push official tag, create draft and dispatch candidate build.
- [x] Add `native_candidate.prepare_native` and real fixture tests: accept a staged candidate with matching source/operator/image identities; reject mismatches and payload leakage.
- [x] Extend native source-material validation with a failing acceptance regression and identity/tampering checks; retain legacy validation.
- [x] Add new-candidate source orchestration using committed candidate/source-intake identities, existing authenticated staging, source validation and five-image publication primitives. Keep historical v0.1.2 adoption unchanged.
- [x] Permit authenticated candidate build provenance in packaging receipts without claiming historical app qualification, and select acceptance identities from authenticated publication metadata.
- [x] Download the staged candidate, inspect component/notice/native deltas, acquire changed exact OS sources and validate complete five-image source/native coverage.
- [x] Upload the prepared source intake and commit its exact candidate/source-asset identities before dispatching the sources operation.
- [ ] Produce sources and small installer, run anonymous acquisition, exact-installer fresh acceptance and nonempty online-to-online upgrade.
- [ ] Review final asset identities and relevant test results, publish the authorized release and verify final public downloads. Update release/status notes with actual evidence and the server upgrade instructions.

## Verification

Run focused new tests red then green, then the complete release/operator/compliance Python suites and workflow policy checks. Reuse the official candidate's complete app verification at the exact release commit. Hosted operational checks bind final installer/operator/source hashes and five image identities. Retain bounded public receipts and report any remaining coverage limits without claiming device acceptance.
