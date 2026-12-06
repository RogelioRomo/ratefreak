# Hosted demo implementation boundaries

Date: 2026-12-06. Spec: [hosted-demo.md](hosted-demo.md).

## First implementation slice

`Demo:Enabled` (environment variable `Demo__Enabled`) is server-controlled and
defaults to false. This is a development foundation, not a deployable demo yet.
When enabled, all `/api` requests are denied with HTTP 403, problem code
`demo_unavailable` and `Cache-Control: no-store`, except GET requests for:

- `/api/v1/demo/capabilities`
- `/api/v1/auth/csrf`
- `/api/v1/setup/status`

Health endpoints retain their existing behavior. Capabilities are available before
installation completion in normal mode. The handler does not query a database or
create accounts or cookies; anonymous requests make no per-request database query.
The demo host itself now requires a marked, seeded database at startup. Existing
cookie-authentication validation still applies when a caller supplies a cookie.
The guard runs after trusted browser-proxy validation, before installation queries,
external-auth origin checks and authentication handlers. It therefore also covers
OAuth callbacks, which are handled outside the mapped endpoint collection.
Case-insensitive paths and trailing slashes cannot bypass the restriction.

The capability response contains `demoMode`, `temporarySessions`,
`applicationAccess`, `accountManagement`, `uploads` and `externalProviders`.
`temporarySessions` is currently false in both modes. The remaining permission
flags are false in demo mode and true in normal mode. These are mode permissions,
not a replacement for user authorization, installation status or configured
provider availability. The existing provider-capability APIs remain authoritative
in normal mode. The response is always uncached.

Demo startup rejects any enabled metadata provider (`Providers:*:Enabled=true`)
before hosted services start. HTTP denial alone cannot stop background TMDB/IGDB
refresh workers. Disable all provider adapters explicitly when preparing demo
configuration; no credentials or external provider calls are needed.

Decision: temporarily close business reads as well as writes until fixture
classification and audience filtering exist. Public catalog records, reviews,
profiles and collections currently have ordinary community visibility, which does
not implement the demo audience rule. Opening them now would advertise unsafe
isolation. The cost is that this intermediate branch cannot yet be explored as a
demo. Future routes are closed by default; open each surface only alongside its
audience tests. Existing normal-mode endpoint security remains in place.

## HTTP route inventory

Every endpoint module under `src/RateFreak.Api/Endpoints` was inspected. The
following groups cover reads and writes, including dynamically mapped operations.
All groups below are closed in demo mode in this slice, except the exceptions
listed above. There is no operator bypass via HTTP.

| Endpoint module | Route families and boundary to establish before opening |
| --- | --- |
| AccountEndpoints | `auth/csrf`, `auth/register`, `auth/login`, `auth/logout`, `users/me`; registration/login stay closed; logout/me need persisted demo-session validation. |
| AccountRecoveryEndpoints | `auth/recovery-status`, `auth/recovery-code`, `auth/reset-password`; recovery stays unavailable. |
| ExternalAccountEndpoints | `auth/providers`, `auth/external/*`, `users/me/logins*`, `users/me/data/external/*`; starts, pending registration, completion and linking stay unavailable. |
| AccountDataEndpoints | `users/me/data`, confirmation, export and delete; grants and account erasure stay unavailable to visitors. |
| InstallationEndpoints | `setup/status`, `setup`; public status remains available, setup writes are closed. Dedicated demo provisioning must be an operator command. |
| CatalogEndpoints | `media`, `media/{id}`; fixture-only catalog, search, counts and pagination; inspect nested artwork references. |
| CustomItemEndpoints | `media`, `media/{id}`, manage and publish/unpublish/archive/restore actions; shared catalog mutation stays closed. |
| CategoryEndpoints | `categories*`, `moderation/categories*`; shared category mutations stay closed; reads must use fixtures. |
| MediaProviderEndpoints | `media/providers`, `media/external/*`, `media/import`; no external requests or imports. |
| ArtworkEndpoints | `media/{id}/artwork*`, moderation artwork; uploads/removals stay closed; only bundled sample assets may open. |
| AvatarEndpoints | `users/{id}/avatar/*`, `users/me/avatar*`, moderation avatars; uploads/removals stay closed; fixture-only public assets. |
| PersonalMediaEndpoints | `users/me/library*`, history, recent ratings, `media/{id}/rating*`, reviews and `reviews/{id}`; owner writes plus fixture/current-visitor read and aggregate filtering. |
| UserProfileEndpoints | `users/{id}`, `users/by-handle/{handle}`, `users/me`; fixture/current-visitor reads, owner writes, conceal other visitors. |
| CollectionEndpoints | `collections*`, collection items and unavailable-item removal; fixture/current-owner audience applies before counting, pagination or item projection. |
| FollowEndpoints | `users/{id}/follow`, followers/following; target validation, audience-filtered lists/counts; disable if isolation cannot be established. |
| FeedEndpoints | `feed`; fixture/current-visitor opinions only, including raw SQL, cursors and following-state counts. |
| NotificationEndpoints | `notifications*`; recipient ownership alone does not filter other visitors' actor/target projections. |
| ReviewCommentEndpoints | `reviews/{id}/comments`, `comments/{id}`; parent and author audience checks for lists/counts/direct lookup and writes. |
| ModerationEndpoints | resource reports, `moderation/*`, `admin/accounts`, administrator revocation and moderator grants/revocations; all stay unavailable. |
| UpdateEndpoints | `admin/updates`, update checks; stays unavailable, including external release checks. |
| HealthEndpoints | `/health/live`, `/health/ready`; unchanged operational checks, outside `/api`. |

`DemoCapabilityTests` enumerates the real routing table and requests every mapped
API method with concrete IDs, without request bodies. Each closed operation must
return the demo denial before binding or invoking a service. Separate cases cover
OAuth middleware callbacks, unknown routes and case/trailing-slash variants. This
proves the initial gate, not two-visitor data isolation.

## Query and lifecycle inventory

| Implementation | Existing behavior requiring demo-specific filtering |
| --- | --- |
| Catalog/CatalogQueries, CatalogAccess, CategoryService | Public-or-owner predicates, aliases, search/count projections; ordinary visibility does not classify demo fixtures. |
| PersonalMedia/ReviewService | Direct/list/own review projections and authors; currently any visible review on readable media can appear. |
| PersonalMedia/RatingService | Aggregate averages include every rating on readable media; recent/own ratings are owner-scoped but join media/artwork. |
| PersonalMedia/LibraryService, LibraryHistoryService | Owner-scoped entries/history; media joins and references must remain within fixture catalog. |
| Authentication/UserProfileService | Public ID/handle lookups currently expose any account, without a viewer parameter. |
| Collections/CollectionQueries, commands and item commands | Public-or-owner collections; entries/counts require parent audience and catalog constraints; owner checks alone do not protect fixture writes by a misclassified identity. |
| Social/FeedService | Raw SQL opinion joins bypass a LINQ-only filter; apply author audience before pagination and cursor construction. |
| Social/FollowService | Follow targets, public lists/counts and followee existence require audience checks. |
| Social/ReviewCommentService | Parent review access, author snapshots, counts and direct comment lookup require the same audience. |
| Social/NotificationService | Recipient ownership plus actor/comment/review eligibility; actor and target information must obey demo audience. |
| Artwork/AvatarService, ArtworkService | Direct public/private and moderation asset routes need fixture/current-visitor constraints; no user uploads or arbitrary remote sample references. |
| Providers/Tmdb/TmdbLifecycleWorker, Providers/Igdb/IgdbLifecycleWorker | Refresh adapters immediately and periodically outside HTTP middleware. Startup validation rejects enabled providers in demo mode; local reconciliation/expiry sweeps retain their existing behavior. |

Production `AccountDataService.DeleteAsync` locks the account, validates a security
stamp, exact handle and single-use grant, protects the last administrator, and
records a durable erasure-journal intent before committing. Erasure pseudonymizes
moderation references, preserves/deattributes public catalog contributions, removes
private catalog dependencies and deletes the user. User foreign keys cascade
library entries, ratings, reviews, comments, collections and follows; notification
and moderation references need explicit inspection in cleanup tests. Artwork
cleanup is separate and retryable. `AccountDataMaintenance` replays the journal and
performs bounded production retention (90-day recovery and 365-day resolved
moderation retention).

No deletion path or retention guarantee changes in this slice. Do not call the
production deletion API with synthetic acknowledgments for demo cleanup. Before
cleanup implementation, document the synthetic-data lifecycle, fixture exclusions,
dependent-row behavior and whether any journal obligation applies. Keep demo
classification and the dedicated database marker persistent, rather than trusting
a claim or a database-name convention.

## Remaining sequence

The two-hour absolute session lifetime and cleanup within 15 minutes remain proposed
defaults. Host-dependent capacity values remain undecided. Dedicated database
metadata, fixture/session schema and guarded seed tooling are implemented as
described below. Next: real-cookie sessions, audience filtering, UI, cleanup and
quotas. Only disposable test databases were migrated and seeded during this work.
Hosting, DNS, provider credentials and public deployment remain outside current
authorization.

## Metadata and seed slice

`Demo:InstanceId` is a non-secret UUID binding operator configuration to a
persisted singleton `demo_instances` marker. Explicit initialization requires the
exact database name, demo mode and disposable-database acknowledgment, and refuses
ordinary or previously completed installations. No migration creates this marker.
The matching version-1 seed is transactional and repeatable; it never resets active
visitors or automatically repairs fixture data. See the
[operator guide](../hosted-demo-operations.md) for exact commands and refusal rules.

`demo_accounts` classifies fixture accounts and visitor identities. Fixture rows
have no session metadata; visitors require unique session IDs, finite creation and
absolute expiry, and valid revocation times. Original visitor identity/lifetime
cannot change, and revocation cannot be reversed. `demo_fixture_media` classifies
the immutable catalog. Database triggers protect fixture content, identity and
classification while allowing visitor-owned writes and visitor-user cascades.

The fixture set includes 30 fictional titles across the six actual supported media
types, seven permanently locked, credential-free fictional profiles, tracking,
ratings, reviews/comments and six collections. IDs and activity dates are stable.
All text and six bundled SVG artworks are original MIT-licensed sample content.
The renderer's exact local-artwork allowlist remains part of the UI slice.

An `IHostedLifecycleService.StartingAsync` guard checks the matching marker, seed
version and current schema before any hosted worker starts. Real database startup
tests exercise this guard. Database-free HTTP-policy tests explicitly substitute
only the database prerequisite, like their existing installation/readiness stubs;
they are not evidence of schema correctness, cookies or visitor isolation.

Both migrations preserve ordinary data. An unmarked database can downgrade and
reapply them; a marked demo refuses downgrade to prevent removal of classification
and fixture protections. Production erasure/journal/retention behavior is unchanged.
