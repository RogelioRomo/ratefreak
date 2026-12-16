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

The [0.1.6-rc.2 candidate](security-candidate-0.1.6-rc.2-2026-12-15.md) includes
the Google v3 profile correction and passed the standard build pipeline,
67 unit/235 provider-contract/538 integration tests, exact-image fresh/0.1.5
upgrade acceptance, confined browser/backup/restore drill and complete source-pack
reconstruction. It is local only. The owner subsequently passed iPhone browser/PWA smoke checks; remaining mobile coverage is recorded below. Caddy
TLS/IDNA GO-2026-7051, infrastructure evidence, final promotion and official
installer/publication gates remain open. See the [security report](security-validation-2026-12-15.md).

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

## Subsequent live OAuth acceptance

The owner confirmed Google and GitHub linked to the same disposable account and
each signed back in after logout. See [the acceptance record](release-evidence/2026-12-15-live-oauth-preflight/README.md).
Google required a [v3 profile parser correction](release-evidence/2026-12-15-google-userinfo-fix/README.md),
verified by 100 focused integration checks and a local API overlay. The subsequent [0.1.6-rc.2 rebuild](security-candidate-0.1.6-rc.2-2026-12-15.md)
includes that correction and passed local qualification.
Physical mobile acceptance, infrastructure evidence and the official Caddy
update remain outstanding. The disposable OAuth fixture was removed.

## Physical iPhone follow-up

The owner confirmed the local iPhone HTTPS browser and installed PWA look good.
See [the observation record](release-evidence/2026-12-15-iphone-acceptance/README.md).
This qualifies a development-server smoke check; Android, detailed mobile edge
cases, phone-origin OAuth and final packaged-device acceptance remain open.
The local phone app was left running for further testing.
