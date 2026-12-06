# Hosted demo boundaries

Updated 2026-12-06. [Current spec](hosted-demo.md). The demo is now read-only;
temporary visitor accounts and authenticated interactions were removed from scope.

## HTTP policy

`Demo:Enabled` defaults to false. In demo mode the early guard runs after trusted
browser-proxy validation, before installation queries or authentication handlers.
It allows only explicitly enumerated GET endpoint templates:

- Capabilities, CSRF and installation status; health remains outside `/api`.
- Catalog list/detail and seeded categories.
- Title rating aggregates, public review lists/details, review comment lists/details.
- Public fixture profiles by ID or handle.
- Public fixture collection lists/details and item lists/details.

`GET /api/v1/users/me` returns 401 without account lookup. Every mutation, normal
or external account action, OAuth middleware callback, private API, feed, follow,
notification, provider and administrative route is denied with 403 ProblemDetails,
`code=demo_unavailable` and `Cache-Control: no-store`. Unknown future routes are
closed. Case variants and trailing slashes cannot bypass the guard. There is no
HTTP seed/reset or operator bypass. A routing-table test enumerates closed methods,
including mutations sharing readable GET paths.

All demo requests are anonymous. Cookie validation rejects supplied Identity tickets
before security-stamp lookup/renewal; the guard denies OAuth callbacks before their
handlers. Cookies cannot grant ownership, change public query scope or enable writes.
Normal mode retains eight-hour cookie behavior, CSRF and existing authorization.

Capabilities report `demoMode=true`, `temporarySessions=false`,
`applicationAccess=true`, and `accountManagement/uploads/externalProviders=false`.
Application access means the limited public surfaces above, not every feature.
Normal mode reports the existing mode permissions and no temporary sessions.
The same-origin browser proxy explicitly permits the capabilities GET.

## Fixture audience

The guard selects a fixture-filtered EF model for the request's scoped DbContext
before any query/model access. A model-cache key separates this model from normal
and maintenance contexts. Normal SQL has no demo-table predicates, including when
schema-downgrade tests query ordinary data before those tables exist.

Filters apply membership before resource lookup, pagination, counts and aggregates:

| Records | Required membership |
| --- | --- |
| Media | `demo_fixture_media` |
| Profiles | `demo_accounts.is_fixture` |
| Ratings/reviews | Fixture author and fixture media |
| Collections | Fixture owner |
| Collection items | Accessible fixture collection and fixture media |
| Comments | Fixture author and accessible fixture review |
| Categories | Seeded category |
| External identities/category aliases | Empty: version 1 seeds neither |

The permitted services use EF queries/projections and respect these filters. Raw-SQL
feeds and all unreviewed routes stay closed. Public profile/collection projections
keep their existing email/credential concealment. Tests add unclassified catalog,
accounts, ratings, reviews, comments and collections to the dedicated test database,
then verify concealment and fixture totals through real HTTP requests, including a
protected Identity ticket. Normal-mode requests still see ordinary public data.

Fixture content is additionally immutable at the database layer. The version-1
seed marks its 30 titles/seven accounts only after content insertion in the same
transaction; triggers protect author/owner rows, catalog, credentials and categories.
Startup requires a matching marker, seed version and current schema before workers
run. Enabled providers are rejected before startup, preventing background traffic.

## Browser policy

The browser fetches uncached server capabilities before mounting application routes.
Mode state has an independent query client so normal identity transitions cannot
clear it and unmount themselves. In demo mode session discovery returns anonymous
without querying the account API. The shared shell displays the read-only notice
above its header. Navigation, home/catalog actions, personal activity controls,
report/follow prompts and comment entry reflect the read-only restriction.

A page allowlist mounts only home, credits, catalog/details, sample collections/items,
public profiles and review discussions. Direct account/private/editor routes display
an explanation and catalog/self-hosting links without mounting forms. Search/page
filters and theme/install controls remain available. Artwork accepts exactly the
six bundled SVG paths; arbitrary local paths/queries are rejected.

## Schema and operations

See [operator tooling](../hosted-demo-operations.md). Keep the existing additive
metadata migrations; unused visitor/session columns need no schema rewrite.
Maintenance contexts inspect the entire database, preserving initialization refusal
and repeat-seed verification. No temporary accounts, cleanup scheduler or erasure
bypass is introduced. Production account-erasure journals and retention remain
unchanged. Marked demo databases still refuse downgrade that would strip fixture
classification. Existing application databases remain untouched.

Deployment, host selection, DNS and physical-device PWA acceptance remain pending
and require separate authorization. Browser tests with simulated API responses prove
presentation only; PostgreSQL/API tests prove the server fixture audience.
