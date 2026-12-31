# Release artifact policy

Owner decision: **2026-12-31**.

## Current release: 0.1.8

Complete 0.1.8 through the existing qualified source-delivery and installer
workflows. The owner explicitly authorized uploading the four reviewed source
intake parts (**6,209,539,018 bytes**) to the unpublished `v0.1.8` draft, followed
by the matching dependency sources and metadata required by that workflow.
This supersedes the earlier instruction to keep the 0.1.8 intake local.

Publish the small Linux amd64 online installer, matching `SHA256SUMS`, required
verification/licensing metadata and the corresponding-source assets required by
the current workflow. Operators need only the installer and matching checksums
for installation or upgrade; source downloads are separate. Runtime images stay
digest-pinned in GHCR and are acquired by the installer. Do not add runtime image
tarballs, combined offline installers, raw logs, private evidence or instance data
to the release.

Keep the existing 25 MiB installer/publication budget. The separately delivered
source assets are outside that small-installer budget. Preserve frozen tags,
image identities, source provenance, notices and qualification evidence.

The owner also accepted retaining the current Caddy version for this exact
0.1.8 release and revisiting the open finding in a later release. This is a
publication risk decision, not remediation or a claim about server exposure.

## Deferred simplification

The owner prefers future GitHub Releases to contain only the small online
installer, checksums and essential metadata. Source-upload and local-preparation
simplification are deferred to a later release; they must not delay 0.1.8.

Before adopting that change, review source-availability requirements for the
actual shipped dependencies, then update source references, receipts and hosted
acceptance together. Reuse exact existing materials or authoritative upstream
locations only where appropriate. Do not fabricate completed source delivery or
remove validation while the existing publisher still depends on those assets.
No alternative publication path is implemented or approved by this document.

Already published releases retain their historical assets and evidence. No
historical deletion, frozen tag replacement or production deployment is
requested by this policy.
