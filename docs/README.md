# Project documentation

Start with [current status and remaining work](STATUS.md). This directory keeps
current operating guidance, accepted contracts and evidence still supporting the
qualified release. Completed task plans and obsolete handoffs live in Git history.

## Development and operation

- [Project setup](../README.md), [contributing](../CONTRIBUTING.md),
  [product scope](../PRODUCT.md) and [interface guidance](../DESIGN.md).
- [Self-hosting](self-hosting.md): installation, configuration, migrations,
  provider lifecycles, storage, backup/restore and troubleshooting.
- [Account data](account-data-operations.md), [staff access](staff-access-operations.md)
  and [custom catalog operations](custom-catalog-operations.md).
- [Architecture decisions](adr/) and [accepted specifications](specs/).
  Specifications are retained where current decisions or verification records
  cite their detailed contracts; later ADRs and implemented verification take
  precedence over an earlier feature baseline.

## Releases, security and providers

- [Release checklist](self-hosted-release-plan.md), [release tooling](releasing.md),
  [release artifact policy](release-artifact-policy.md),
  [release notes](releases/), [online delivery setup](releasing.md#hosted-delivery-without-paid-storage)
  and [current qualification](release-evidence/2026-12-16-release-0.1.6/README.md).
- [Latest local candidate qualification](security-candidate-0.1.6-rc.2-2026-12-15.md).
- [Current security report and prioritized next steps](security-validation-2026-12-15.md),
  [Security policy](../SECURITY.md), [risk assessment policy](security-risk-policy.md)
  and [qualified candidate security decisions](release-evidence/2026-11-27-successor-security/README.md).
- [Provider agreements and owner decisions](provider-agreement-evidence.md),
  [provider terms review](provider-terms-review.md) and
  [implemented provider behavior](provider-implementation-verification.md).
- [MusicBrainz search reliability](musicbrainz-search-reliability.md): separate
  artist/title search, bounded request waiting, and upstream/local diagnostics.
- [Dependency inventory](dependency-inventory.md),
  [redistribution review](dependency-redistribution-review.md) and
  [notice/source tooling](../deploy/compliance/README.md).
- [Final package review](release-evidence/2026-11-27-successor-freeze/final-bundle-review.md)
  and [release evidence](release-evidence/).

Dated verification and provenance records describe exact revisions and artifacts.
They remain where current release decisions, source/notice inputs or operator
contracts depend on them. They are not the current backlog. In particular, older
held security receipts do not override the later qualified candidate decisions.

## Current maintenance

- 0.1.1 smaller downloads: [publication](release-evidence/2026-11-29-smaller-downloads-publication/README.md),
  [qualification](release-evidence/2026-11-29-smaller-downloads-qualification/README.md), [design](specs/2026-11-28-smaller-release-downloads-design.md)
  and [implementation plan](superpowers/plans/2026-11-28-smaller-release-downloads.md).
- [Resumption handoff](release-handoff-2026-11-27.md).
- [Docker image/cache maintenance](docker-storage-maintenance-2026-11-28.md).
- [Local scratch storage review and cleanup](local-storage-review-2026-11-28.md).

## Documentation history

Completed implementation plans, superseded designs, milestone checklists and
retired research are available in Git history rather than a second archive in
this directory. Before this cleanup they were present at `77cadb8`:

```bash
git ls-tree -r --name-only 77cadb8 -- docs/
git show 77cadb8:docs/implementation-checklist.md
git show 77cadb8:docs/superpowers/plans/2026-11-27-patched-reference-release.md
```

Frozen release source archives retain their original documentation. Historical
source inventories name files as they existed at the recorded frozen revision;
those inventories do not require the same paths in the development checkout.
Do not rewrite hashed release evidence to match later documentation cleanup.

For new documentation, update the relevant current guide or status page. Add a
separate dated record only when it supplies unique verification/provenance or
supports active work. Retire a completed task plan when its decisions and results
are covered by current guidance and evidence.
