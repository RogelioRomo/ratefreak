# Release artifact policy

Owner decision: **2026-12-31**, effective for **0.1.8 and subsequent releases**.
The owner reports no current application users and wants new GitHub Releases to
contain only the small files needed to install or upgrade RateFreak.

## What to publish

Publish the Linux amd64 online installer
(`ratefreak-<VERSION>-linux-amd64-online.tar.gz`), its matching `SHA256SUMS`, and
small verification or licensing metadata required for that exact installer.
Release notes must identify the install and upgrade downloads clearly.

Keep the existing 25 MiB installer/publication budget. An unexpected size increase
requires investigation, rather than adding a large release attachment.
Runtime images remain digest-pinned in GHCR and are pulled by the installer;
they are necessary runtime downloads, not GitHub Release image archives.

## What not to upload

Do not upload these to new GitHub Releases, including unpublished drafts:

- Reviewed source-intake archives or their split parts.
- Dependency-source packs or large source/evidence bundles.
- Runtime image tarballs, combined offline installers or duplicate payloads.
- Raw build/test logs, database backups, application data or private evidence.

Do not upload the prepared
`reviewed-source-materials-0.1.8.tar.gz.part001` through `.part004`
(**6,209,539,018 bytes** total). The owner declined that upload. The locally
verified archives remain local; their existence is not authorization to upload
them elsewhere. Do not create `0.1.8-inputs.json` records implying draft assets
exist when they do not.

Already published releases and their evidence retain their historical scope.
This decision does not request deleting existing assets or moving frozen tags.

## Source and notice review

Keep exact dependency inventories, notices, source provenance and image-bound
review evidence. Minimizing release downloads does not establish that a shipped
dependency has no source-delivery requirements. Review each actual dependency's
license and chosen distribution method before distributing its binaries.

Select and validate an appropriate source-availability method separately from
the installer downloads. Reuse exact existing sources or authoritative upstream
locations only where the applicable terms and required materials permit it;
do not substitute unverified links or label incomplete delivery as complete.
Any proposal requiring new large uploads conflicts with this decision and must
be reconsidered with the owner. Application user count is context for the
artifact preference, not evidence of completed dependency review.

## Current workflow and required change

This is the accepted artifact policy, **not an implemented installer-only
publication path**. The current `sources` operation in
`deploy/release/registry_workflow.py` uploads source packs to the version draft.
`deploy/release/online.py` also requires version-specific GitHub Release source
URLs, and `online_delivery.py` requires a completed matching source receipt.
Those existing upload instructions must not be executed for 0.1.8 under this policy.

Before installer publication can resume:

1. Review a source-availability method compatible with this policy and the
   actual shipped dependencies.
2. Update source references, receipts and hosted acceptance to validate that
   method without uploading large source assets to the release.
3. Enforce the installer/essential-metadata asset set and size budget in
   publication tooling, including draft uploads.
4. Qualify the exact installer, all five digest-pinned image pulls, fresh HTTPS
   installation and the published 0.1.7 upgrade. Source-delivery redesign must
   not silently disable integrity or acceptance checks.

The 0.1.8 application tag and staged images remain frozen. Current local source
validation passed, but source delivery and exact-installer acceptance remain
pending. The open Caddy finding and publication authorization remain separate
release decisions.
