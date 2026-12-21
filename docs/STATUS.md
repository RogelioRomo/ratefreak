# Current project status

Updated: 2026-12-21. See the [documentation index](README.md) for current guides.

The first-release product scope and online-only release implementation are
integrated into `main`. Implementation and qualification of the
[online-only release plan](superpowers/plans/2026-12-02-online-only-release.md)
are complete.

## Next release: 0.1.7 (in preparation)

Root `VERSION` and the web package now identify 0.1.7. See the
[draft release notes](releases/0.1.7.md). Qualification and publication are pending;
0.1.6 remains the published installation baseline.

The [corrected candidate review](release-evidence/2026-12-21-official-0.1.7/README.md)
records 15 passing release checks, 861 backend tests, complete local source
coverage and current dependency/native assessments. The owner accepted the
documented open Caddy risk specifically for 0.1.7 publication on 2026-12-21.
Hosted source delivery and exact-installer acceptance remain pending.

## Current release: 0.1.6

[v0.1.6](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.6) is public and
latest. The Linux amd64 online installer is **3,869,498 bytes**. Fresh HTTPS
installation and a **0.1.5 → 0.1.6** online upgrade passed. All **27** published
assets passed anonymous download and SHA-256 verification (23 canonical assets
plus four retained source-intake parts).

Includes Node runtime and dependency security updates, Google OAuth v3 profile
parsing/session validation, mobile layouts and shared-control fixes. See the [release
evidence](release-evidence/2026-12-16-release-0.1.6/README.md).

The five v0.1.0 runtime image archives and the v0.1.1 combined offline installer
were removed from GitHub Releases. Historical sources, notices, public
qualification records, tags and GHCR images remain available. The original
v0.1.1 notices and manifest are now standalone assets. Historical manifests and
checksums still describe withdrawn runtime files; use v0.1.6 for installation.

## Current instructions

The official 0.1.6 candidate, complete source delivery, anonymous image acquisition,
exact online-installer fresh/0.1.5 upgrade acceptance and public asset verification
passed. Caddy TLS/IDNA GO-2026-7051 remains open with the owner's explicit risk
acceptance for 0.1.6 publication. Infrastructure and broader physical mobile
coverage retain their recorded limits. See the [release evidence](release-evidence/2026-12-16-release-0.1.6/README.md)
and [security report](security-validation-2026-12-15.md).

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
Broader physical mobile acceptance, infrastructure evidence and the official Caddy
update retain their recorded outstanding scope; the owner accepted the Caddy risk
for 0.1.6 publication. The disposable OAuth fixture was removed.

## Physical iPhone follow-up

The owner confirmed the local iPhone HTTPS browser and installed PWA look good.
See [the observation record](release-evidence/2026-12-15-iphone-acceptance/README.md).
This qualifies a development-server smoke check; Android, detailed mobile edge
cases, phone-origin OAuth and final packaged-device acceptance remain open.
The local phone app was left running for further testing.
