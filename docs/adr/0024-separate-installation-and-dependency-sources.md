# ADR 0024: Separate installation downloads and dependency sources

Date: 2026-11-29. Status: implementation requested by the owner; new release qualification pending.

## Context

The published 0.1.0 manifest contains 4,207,841,566 bytes, including
3,266,796,459 bytes of dependency sources. Operators need the five runtime images
and installation evidence offline; source reviewers need complete matching
materials without downloading runtime images.

## Decision

Use installation manifest format 2, binding a small `sources-manifest.json` by
hash. Offline operator verification/loading checks the full installation evidence
and source-index identity/schema without opening or fetching source packs.
Preserve format-1 verification, including its mandatory monolithic sources.
Unknown formats and review candidates fail closed for installation.

Publish one uncompressed versioned installation tar containing exactly the
manifest and its indexed files. Separately publish the same source index, source
packs, source guide and small standalone application/operator archive. Sorted
materials are greedily grouped at 512 MiB input bytes, with an oversized material
alone. Preserve original bytes and normalize archive metadata. Each downloadable
asset must be strictly below 1,900,000,000 bytes; fail rather than create slices.

Source-only verification checks all packs, canonical members, hashes, snapshots,
coverage, native sidecars and original source/notice hashes against declared
inventories. Full verification also compares index and inventory snapshot bytes
to the actual validated installation. Publication validation additionally checks
the complete upload inventory, checksum file and safely re-extracted outer tar.
`publication-files.json` is internal and is not itself uploaded or self-indexed.

New format-2 upgrade evidence binds baseline application/reference IDs and
version/revision in `baseline-images.json`, `baseline-reference-images.json` and
`baseline-identity.json`, plus the matching receipt and preservation checks.
Start the initial upgrade acceptance with all five published 0.1.0 IDs, then
switch all five to new candidate IDs. Retain legacy evidence at its original scope.

## Consequences

Operators need no dependency-source packs, source extraction, network source
lookup or registry login to verify/load format 2. Runtime notices and all evidence
remain mandatory. Maintainers must supply full matching sources before finalizing
or publishing; installation verification alone is insufficient. Every newly
versioned image set needs fresh qualification. No published 0.1.0 bytes change.

See the [design](../specs/2026-11-28-smaller-release-downloads-design.md) and
[plan](../superpowers/plans/2026-11-28-smaller-release-downloads.md).
