# Current project status

Updated: 2026-12-02. See the [documentation index](README.md) for current guides.

The first-release product scope and online-only release implementation are
integrated into `main`. Implementation and qualification of the
[online-only release plan](superpowers/plans/2026-12-02-online-only-release.md)
are complete.

## Current release: 0.1.2

[v0.1.2](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.2) is currently
public and marked latest on GitHub. Installation supports single-host Linux
amd64 and requires online acquisition of five images by immutable GHCR digest.
The installer is **3,821,120 bytes**; runtime images are additional downloads.
Dependency sources are separate release assets.

The application tag, revision, migration, five image digests and seven
source packs are unchanged by the packaging work. The exact installer passed
hosted image acquisition and fresh startup/HTTPS checks. All 18 current release
contract assets passed anonymous public download and hash verification.
See the [publication record](release-evidence/2026-12-02-online-only-publication/README.md)
and [packaging qualification](release-evidence/2026-12-02-online-only-packaging/README.md).

The five v0.1.0 runtime image archives and the v0.1.1 combined offline installer
were removed from GitHub Releases. Historical sources, notices, public
qualification records, tags and GHCR images remain available. The original
v0.1.1 notices and manifest are now standalone assets. Historical manifests and
checksums still describe withdrawn runtime files; use v0.1.2 for installation.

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
- API/web/tools/PostgreSQL/Caddy deployment, HTTPS ingress, explicit migrations,
  recovery tools, credits and source/notice delivery.

Provider adapters are optional and default off. Enabled installations must meet
provider eligibility, registration/contact, pacing, attribution, removal and
rights requirements. See [provider agreement evidence](provider-agreement-evidence.md)
and the [architecture decisions](adr/).

## Remaining work and coverage limits

A genuine online-to-online upgrade still needs qualification using two real
released versions. The new packaging checks did not repeat the full historical
browser, recovery, live-provider, Docker storage-backend or capacity matrix;
existing evidence retains its recorded limits. See the
[release checklist](self-hosted-release-plan.md#current-online-only-v012-packaging).

No additional product features are required for the first-release scope.
Collection discussions, correction UI, broader provenance/refresh work,
account suspensions/appeals, richer statistics, automatic upgrades and
user-facing upgrade notices remain deferred. First-use/onboarding work was
declined. Local cache-budget automation and scratch lifecycle enforcement remain
proposals, not installed automation.
