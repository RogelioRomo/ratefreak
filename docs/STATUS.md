# Current project status

Updated: 2026-12-31. See the [documentation index](README.md) for current guides.

The first-release product scope and online-only release implementation are
integrated into `main`. Implementation and qualification of the
[online-only release plan](superpowers/plans/2026-12-02-online-only-release.md)
are complete.

## Current release: 0.1.7

[v0.1.7](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.7) is public and
latest. The Linux amd64 online installer is **3,870,513 bytes**. Fresh HTTPS
installation and a **0.1.6 → 0.1.7** online upgrade passed. All **27** published
assets passed anonymous download and SHA-256 verification (23 canonical assets
plus four retained source-intake parts).

Includes MusicBrainz search/contention fixes, ratings and collection improvements,
mobile navigation and unread notifications, and official semver security updates.
See the [release notes](releases/0.1.7.md) and
[release evidence](release-evidence/2026-12-22-release-0.1.7/README.md).

The five v0.1.0 runtime image archives and the v0.1.1 combined offline installer
were removed from GitHub Releases. Historical sources, notices, public
qualification records, tags and GHCR images remain available. The original
v0.1.1 notices and manifest are now standalone assets. Historical manifests and
checksums still describe withdrawn runtime files; use v0.1.7 for installation.

## Next release: 0.1.8

Preparation and promotion are merged; frozen tag `v0.1.8` passed official staging
with all 15 checks and 924 backend tests. Local five-image source validation also
passed. See the [candidate review](release-evidence/2026-12-31-official-0.1.8/README.md).

The owner declined the large source upload and adopted the
[release artifact policy](release-artifact-policy.md): new releases contain only
the small online installer, checksums and essential metadata. No source archives
were uploaded, and the 0.1.8 draft has no assets. Current publication tooling still
requires release-hosted source packs; a reviewed alternative and tooling changes
are needed before installer qualification/publication can resume. The Caddy
finding remains open without 0.1.8 publication acceptance. Published 0.1.7 remains
stable; no server was deployed.

## Current instructions

The official 0.1.7 candidate, complete source delivery, anonymous image acquisition,
exact online-installer fresh/0.1.6 upgrade acceptance and public asset verification
passed. Caddy TLS/IDNA GO-2026-7051 remains open with the owner's explicit risk
acceptance for 0.1.7 publication. Infrastructure and broader physical mobile
coverage retain their recorded limits. See the [release evidence](release-evidence/2026-12-22-release-0.1.7/README.md)
and [security report](security-validation-2026-12-15.md).

- Follow the [online installation and upgrade guide](self-hosting.md#online-release-downloads).
  Verify the installer and acquire the complete digest-pinned image set before
  explicitly preparing, migrating and starting the instance. Upgrades are manual.
- Follow the [release procedure](releasing.md) for future packaging work.
  Apply the [current artifact policy](release-artifact-policy.md) to new releases;
  do not run the existing source-upload operation until its behavior is updated.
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
