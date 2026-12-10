# Current project status

Updated: 2026-12-10. See the [documentation index](README.md) for current guides.

The first-release product scope and online-only release implementation are
integrated into `main`. Implementation and qualification of the
[online-only release plan](superpowers/plans/2026-12-02-online-only-release.md)
are complete.

## Current release: 0.1.3

[v0.1.3](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.3) is public
and marked latest on GitHub. It includes PWA installation, mobile navigation,
loading/retry feedback, review-draft recovery and touch-rating improvements.
Installation supports single-host Linux amd64 and online acquisition of five
images by immutable GHCR digest. The installer is **3,793,936 bytes**; runtime
images are additional downloads. Seven dependency source packs and matching
operator sources are separate release assets.

The official application build passed all 15 verification checks and 829 backend
tests. The exact downloaded installer passed anonymous five-image acquisition,
fresh HTTPS installation and a genuine v0.1.2-to-v0.1.3 online upgrade, preserving
original rows across 36 tables, migration history, artwork and keys. All 17 final
release assets passed anonymous public download and SHA-256 verification. See the
[release evidence](release-evidence/2026-12-07-pwa-release/README.md).

The five v0.1.0 runtime image archives and the v0.1.1 combined offline installer
were removed from GitHub Releases. Historical sources, notices, public
qualification records, tags and GHCR images remain available. The original
v0.1.1 notices and manifest are now standalone assets. Historical manifests and
checksums still describe withdrawn runtime files; use v0.1.3 for installation.

## Next release: 0.1.5

[0.1.5](releases/0.1.5.md) is being prepared with rating, collection, mobile and
session improvements plus the Identity/runtime security update. It supersedes
the unpublished 0.1.4 candidate while preserving that tag and its evidence.
Fresh candidate, source delivery, installer and v0.1.3 upgrade qualification
remain required before publication. v0.1.3 remains the latest stable release.

## Current instructions

- Follow the [online installation and upgrade guide](self-hosting.md#online-release-downloads).
  Verify the installer and acquire the complete digest-pinned image set before
  explicitly preparing, migrating and starting the instance. Upgrades are manual.
- Follow the [release procedure](releasing.md) for future packaging work.
  Full dependency-source processing is a separate explicit operation; routine
  installer publication consumes small metadata and completed source receipts.
- Preserve frozen release identities and evidence. Historical receipts apply
  only to their recorded versions, configurations and test scope.
- Verify each deployed instance's HTTPS/proxy trust, OAuth, sessions, durable
  storage/keys, monitoring and capacity. Maintain coordinated backups and replay
  current erasure/provider-removal policies before exposing restored data.
  See [account operations](account-data-operations.md) and
  [staff operations](staff-access-operations.md).

## Implemented product scope

- Accounts, first-run Admin setup, saved-code recovery, optional Google/GitHub
  sign-in, account export/deletion and durable erasure replay.
- TMDB movies/TV, IGDB games, MusicBrainz albums/songs, Open Library books,
  custom catalog items, protected artwork and ordered collections.
- Private libraries/history, ratings/reviews/comments, profiles/avatars,
  follows, Following/Community feeds and notifications.
- Reporting/moderation, staff management and last-Admin protection.
- Installable PWA, mobile navigation, loading/retry states, review-draft recovery
  and touch half-star ratings.
- API/web/tools/PostgreSQL/Caddy deployment, HTTPS ingress, explicit migrations,
  recovery tools, credits and source/notice delivery.

Provider adapters are optional and default off. Enabled installations must meet
provider eligibility, registration/contact, pacing, attribution, removal and
rights requirements. See [provider agreement evidence](provider-agreement-evidence.md)
and the [architecture decisions](adr/).

## Remaining work and coverage limits

Physical iPhone/iPad and Android acceptance remains outstanding: installation,
standalone safe areas, keyboards, back gestures, deep links, OAuth returns,
interrupted connections and updates with unsaved work. The v0.1.3 checks did not
repeat the full historical browser, recovery, live-provider, Docker storage-backend
or capacity matrix; existing evidence retains its recorded limits.

No additional product features are required for the first-release scope.
Collection discussions, correction UI, broader provenance/refresh work,
account suspensions/appeals, richer statistics, automatic upgrades and
user-facing upgrade notices remain deferred. First-use/onboarding work was
declined. Local cache-budget automation and scratch lifecycle enforcement remain
proposals, not installed automation.
