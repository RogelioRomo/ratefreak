# RateFreak 0.1.1 publication

The owner explicitly authorized this exact release on 2026-11-29. [RateFreak 0.1.1](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.1) is published as the latest stable release. Frozen source: `bc9f28398d6314320a8fcfe2bfa59c26e57996f9`; public qualification snapshot: `68c2d027cc86619fe3ad4d966f6b4ee15bdeb97e`. UTC publication/verification times are in the receipts; the evidence directory uses the owner's local date.

## Verification

Full local `verify-publication` passed again immediately before upload. All 12 draft asset names, GitHub server SHA-256 digests and sizes matched the immutable local upload inventory. The source tag and exact announcement matched before publication. The release was made public only after these checks.

The main download is **946,391,040 bytes (902.55 MiB)**, 77.51% below the complete indexed 0.1.0 payload. It contains no dependency-source packs. Seven independently usable source packs total 3,272,098,079 bytes. Every public asset is strictly below 1,900,000,000 bytes; the largest is 1,040,211,711 bytes. The source index, every pack, source guide, standalone tooling and checksums are all available with the same release.

After publication, anonymous API checks confirmed the exact source tag, stable/latest state and announcement. Every one of the 12 public assets was fully streamed without credentials; SHA-256 hashes and byte counts matched the qualified inventory. Downloads were hashed in memory without retaining additional payload copies. See [complete anonymous verification](public-verification.json), [draft upload verification](upload-verification.json) and [fresh prepublication verification](prepublication-verification.json).

The public 0.1.0 source tag, release body, all 26 asset IDs, server hashes/sizes and original publication identity remain unchanged. No published tag or asset was replaced. No image was rebuilt and no persistent installation was changed. The implementation/qualification branch was pushed; `main` was not merged or rewritten.

## Instructions and retained scope

Use the [announced installation and source instructions](https://github.com/RogelioRomo/ratefreak/blob/v0.1.1/docs/self-hosting.md#downloaded-release-bundles). After extraction, the operator guide is `<tooling>/docs/self-hosting.md`. The main tar's frozen `RELEASE-NOTES.md` is its original prequalification snapshot, including pending wording and source-tree relative links. The public [announcement](announcement.md) and [qualification](../2026-11-29-smaller-downloads-qualification/README.md) report the actual completed checks without changing accepted bytes.

Source/legal/provenance limits, supported configuration exclusions and two accepted low-risk glibc IDs remain explicit in qualification. Publication does not qualify arbitrary installations or broaden provider rights. Normal GitHub publication was used; actual release-subscriber notification delivery was not independently observed.

## Authorization and storage

See [owner authorization](authorization.json). The API token's missing workflow scope initially prevented the source push, so the owner explicitly authorized reuse of their existing SSH agent and unlocked their key locally. SSH authenticated as the repository owner for the exact source-tag/qualification-branch push; existing API credentials handled release assets. No private key/passphrase/token was read into chat or saved in these receipts. See [agent authorization scope](ssh-agent-authorization.json).

Publication reused the qualified archives. There were no Docker builds or additional build cache. The temporary builder/scanner cache had already been removed during qualification. Five release images and the qualified artifacts remain deliberately retained; anonymous verification created no duplicate downloads.
