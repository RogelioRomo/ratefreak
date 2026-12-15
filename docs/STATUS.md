# Current project status

Updated: 2026-12-15. See the [documentation index](README.md) for current guides.

The first-release product scope and online-only release implementation are
integrated into `main`. Implementation and qualification of the
[online-only release plan](superpowers/plans/2026-12-02-online-only-release.md)
are complete.

## Current release: 0.1.5

[v0.1.5](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.5) is public and
latest. The Linux amd64 online installer is **3,865,750 bytes**. Fresh HTTPS
installation and a v0.1.3-to-v0.1.5 online upgrade passed. All **23** published assets
passed anonymous download and SHA-256 verification (20 canonical assets plus 3 retained
source-intake parts).

Includes rating/collection/mobile refinements, 12-hour sliding sessions and the ASP.NET
Core/Identity runtime security update. See the [release
evidence](release-evidence/2026-12-10-mobile-security-release/README.md).

The five v0.1.0 runtime image archives and the v0.1.1 combined offline installer
were removed from GitHub Releases. Historical sources, notices, public
qualification records, tags and GHCR images remain available. The original
v0.1.1 notices and manifest are now standalone assets. Historical manifests and
checksums still describe withdrawn runtime files; use v0.1.5 for installation.

## Current instructions

The [0.1.6 security candidate](security-candidate-0.1.6-2026-12-15.md) has passed
local normal-pipeline builds, exact-image fresh/0.1.5-upgrade acceptance and the
confined browser/backup/restore drill. It is not published or deployed. Promotion
to `main`, the official tagged build and final online-installer qualification
remain pending. Caddy TLS/IDNA GO-2026-7051 remains open pending an official update;
local qualification does not approve release with that finding.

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
interrupted connections and updates with unsaved work. The v0.1.5 checks did not
repeat the full historical browser, recovery, live-provider, Docker storage-backend
or capacity matrix; existing evidence retains its recorded limits.

No additional product features are required for the first-release scope.
Collection discussions, correction UI, broader provenance/refresh work,
account suspensions/appeals, richer statistics, automatic upgrades and
user-facing upgrade notices remain deferred. First-use/onboarding work was
declined. Local cache-budget automation and scratch lifecycle enforcement remain
proposals, not installed automation.
