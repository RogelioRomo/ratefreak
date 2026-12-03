# Current project status and release work

Updated: 2026-11-29. See the [documentation index](README.md) for current guides.

The first-release product scope is implemented and integrated into `main`.
The exact five-image 0.1.0 release completed local source, security and
operational qualification and was published with owner authorization on
2026-11-28: [RateFreak 0.1.0](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.0).

## Implemented scope

- Local accounts, first-run Admin setup, saved-code recovery, optional linked
  Google/GitHub sign-in, account export/deletion and durable erasure replay.
- TMDB movies/TV, IGDB games, MusicBrainz albums/songs and Open Library books;
  custom catalog items, protected artwork and ordered collections.
- Private libraries/history, ratings/reviews/comments, profiles/avatars, follows,
  Following/Community feeds, private recent ratings and notifications.
- Reporting/moderation and staff management with last-Admin protection.
- Self-hosted API/web/tools/PostgreSQL/Caddy packaging, HTTPS ingress, migration
  and recovery commands, credits, source/notice delivery and version awareness.

Accepted policy is in the [architecture decisions](adr/). Detailed contracts and
feature proofs are linked from the [project README](../README.md) and
[documentation index](README.md). Provider adapters remain optional and default
off; enabled installations retain their own eligibility, registration/contact,
pacing, attribution, lifecycle/removal and rights responsibilities. See
[provider agreement evidence](provider-agreement-evidence.md).

TMDB and IGDB refresh from five UTC calendar months and expire at six, preserving
independent user content. Current removal/termination policies protect restores.
Open Library and MusicBrainz/CAA covers use direct browser delivery. The chosen
IGDB interval is RateFreak policy, not a provider-approved deadline. Existing
cover-processing/Archive interpretation and provenance limits remain explicit.

## Published release: 0.1.1

[RateFreak 0.1.1](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.1)
is the latest stable single-host Linux amd64 release, frozen at
`bc9f28398d6314320a8fcfe2bfa59c26e57996f9`. Its 902.55 MiB main download is
77.51% smaller than the complete indexed 0.1.0 payload. Dependency sources are
separate: seven source packs, 12 total public assets, all below the cap.

All 15 exact-tag verifier checks, image-bound source/security review, offline
imports, downloaded-tooling fresh install, five-image 0.1.0 upgrade and recovery/
current erasure/provider-policy replay passed. The owner authorized publication;
all uploaded server hashes/sizes and subsequent full anonymous download hashes
matched. Source/configuration/security limits remain explicit. See
[qualification](release-evidence/2026-11-29-smaller-downloads-qualification/README.md)
and [publication](release-evidence/2026-11-29-smaller-downloads-publication/README.md).
Existing 0.1.0 tags/assets remain unchanged. There was no rebuild, persistent
instance modification or additional Docker build cache during publication.

## Previous release: 0.1.0

Frozen source: `9eea2c76550fe03920dd999f1677565e4f43d12b`, version `0.1.0`, Linux
amd64. The implementation branch has a separately frozen published `0.1.1` identity;
maintenance edits do not change or requalify published 0.1.0 artifacts.

The recorded qualification passed 15 checks and 2,128 tests: 821 backend with
zero skips, 1,103 frontend and 204 tooling. The final verified bundle contains
21 indexed artifacts totaling 4,207,841,566 bytes, including all five exact image
archives, matching sources/notices and fresh-install/upgrade acceptance receipts.
Independent review checked artifact bytes, 404 source members and 880 component
entries. See [qualification](stable-candidate-qualification-2026-11-27.md) and
[final package review](release-evidence/2026-11-27-successor-freeze/final-bundle-review.md).

The [security ledger](release-evidence/2026-11-27-successor-security/README.md)
has zero unaccepted blockers. Compatible OS fixes are applied. Two accepted
glibc risks and supported-caller/configuration exclusions remain visible; static
vendor Go/module findings are not claimed patched. The public inherited
PostgreSQL snakeoil key is unused with `ssl=off`; enabling database TLS requires
operator replacement and reassessment. Caddy uses the qualified Debian runtime;
the historical Alpine trial is excluded from delivery.

[Operational acceptance](release-evidence/2026-11-27-successor-acceptance/README.md)
includes trusted HTTPS/browser journeys, recovery/session controls, restart
persistence, a nonempty 36-table restore/replay and 720-operation capacity proof.
These results apply to the exact supported candidate/configuration, not arbitrary
installations. Older evidence retains its original revision and scope.

## Publication and follow-up

Maintainer notification delivery is verified: on 2026-11-28 the owner confirmed
email receipt of the labeled private test report. See the sanitized
[receipt](release-evidence/2026-11-28-maintainer-notification/receipt.json).
Exact submission/receipt times and closure of the private test were not confirmed.

GitHub SSH authentication as `RogelioRomo` and live repository read access were
verified on 2026-11-28. Remote `main` matches local `HEAD` at `77cadb8`;
uncommitted documentation maintenance remains local. See the
[access receipt](release-evidence/2026-11-28-github-access/receipt.json).
The owner subsequently authorized publication, and GitHub API authentication and
repository publishing permission were verified. The exact `v0.1.0` tag and stable
release are public and marked latest stable. All 26 uploaded asset hashes/sizes
matched before publication and again through full anonymous downloads afterward.
The oversized dependency-source archive is delivered as two parts; reassembly
reproduces the original qualified bytes. Follow the attached download instructions
before bundle verification/loading. See the
[publication record](release-evidence/2026-11-28-publication/README.md).

No first-release publication gates remain. Release subscriber notification delivery
has not been independently observed. Documentation maintenance and next-release
planning are tracked separately from the unchanged frozen release source/artifacts.

## Smaller-download successor

0.1.1 tooling separates installation downloads from matching dependency sources:
one runtime download, a small hash-bound source index and separately downloadable
source archives. Current measured non-source payload is 941,045,107 bytes versus
3,266,796,459 bytes of dependency sources; future rebuilt sizes must be measured.
Full source-delivery verification remains a publication gate. See the
[design](specs/2026-11-28-smaller-release-downloads-design.md) and
[implementation plan](superpowers/plans/2026-11-28-smaller-release-downloads.md).
Implementation is owner-requested on 2026-11-29: format-2 offline installation,
independent source verification/packaging, complete publication checks and explicit
five-image baseline transitions are implemented with synthetic fixture coverage.
See [ADR 0024](adr/0024-separate-installation-and-dependency-sources.md) and
[development verification](release-evidence/2026-11-29-smaller-downloads-implementation/README.md).
The exact local `v0.1.1` candidate at `bc9f28398d6314320a8fcfe2bfa59c26e57996f9`
completed source/security review, all 15 verifier checks, downloaded-tooling fresh
installation, five-image published-0.1.0 upgrade, recovery/current policy replay
and offline verification/imports. The main tar is 946,391,040 bytes (902.55 MiB),
77.51% below the complete indexed 0.1.0 payload. Seven source packs are separate;
all 12 upload assets fit the cap, and the runtime contains zero source-pack bytes.
See [exact qualification and limits](release-evidence/2026-11-29-smaller-downloads-qualification/README.md).
Independent artifact review and owner-authorized publication are complete. All
12 public assets passed server and full anonymous download verification. The
implementation branch and exact tag are public; `main` was not merged or rewritten.
Public 0.1.0 remains unchanged.

## Current maintenance and local state

The owner-authorized image cleanup removed 53 historical images; 43 remained,
with all protected images, containers and volumes preserved. The authorized
filesystem cleanup removed 777 duplicate files, 50 historical build-output
directories and 27 standalone test database dumps. Readable `.local` allocation
fell from 95.6 to 69.3 GiB; service-owned permission errors limit the measurement.
The owner regards the local database as testing data and does not require its
dump backups to be retained. Production operator backup duties are unchanged.

[Storage records](local-storage-review-2026-11-28.md) and the
[resumption handoff](release-handoff-2026-11-27.md) record preservation checks and
follow-up proposals. Baseline reuse, scratch lifecycle enforcement and an
isolated project cache budget remain proposed work, not installed automation.
No new tests/builds were run for that earlier storage/documentation maintenance.
The subsequent 0.1.1 qualification used a disposable uncached builder, pruned only
its own cache after each image and removed the builder/bootstrap/scanner cache.
Build cache stayed at 82 records / 8.688 GB; existing containers/volumes returned
to baseline. Five qualified release images/artifacts are retained. This was a
scoped qualification procedure, not installed persistent cache-budget automation.

## Deferred scope and operator duties

No additional product features are required for the first release. Collection
discussions, correction UI, broader provenance/refresh work, account suspensions/
appeals, richer statistics, automatic upgrades and user-facing upgrade notices
remain deferred. First-use/onboarding work was declined.

Every real installation must independently verify HTTPS/proxy trust, OAuth,
secure sessions, durable storage/keys, backup expiration, current erasure/provider
policy replay, staff attribution, monitoring, abuse budgets and provider terms.
Use [self-hosting](self-hosting.md), [account operations](account-data-operations.md)
and [staff operations](staff-access-operations.md).

## Online-only packaging update, 2026-12-02

Current work supersedes the historical offline/combined delivery requirements
above. The isolated `online-only-release` branch removes the operator archive
loader, offline finalization and combined publication, and separates complete
source processing from routine small-installer publication. Native tooling and
metadata checks preserve frozen runtime mounts, original producer/backup IDs,
five public image digests and all seven dependency-source pack identities.

The existing v0.1.2 release remains draft. Real source verification/uploads,
metadata-only publication, anonymous exact-CLI five-image acquisition, fresh
startup/HTTPS and authenticated draft source downloads have passed hosted gates.
The qualified 3,821,120-byte installer, checksums and static/hosted receipts are
uploaded; all 21 draft assets are inventoried, including three preserved
historical source-input parts. Final small-asset downloads match their qualified
hashes and closure. See [the final evidence](release-evidence/2026-12-02-online-only-packaging/README.md).

Public release publication remains unauthorized. Anonymous source verification
follows separately authorized publication; owner authentication is sufficient
for this draft phase. No app images were rebuilt and no local application
containers or broad app CI were run for this change. Prior app evidence retains
its original scope and remaining store/provider/upgrade coverage limits.
See [the current checklist](self-hosted-release-plan.md#current-online-only-v012-packaging)
and [release procedure](releasing.md).
