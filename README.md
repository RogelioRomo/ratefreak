# RateFreak

RateFreak combines a .NET 10 modular monolith API, PostgreSQL and a Next.js web
app. It supports provider discovery/import, user-created catalog items and categories,
private libraries, ratings, reviews/comments, profiles/follows, list collections,
account recovery, Google/GitHub sign-in and staff moderation.

RateFreak is intended for open-source, self-hosted distribution. A single-host Docker reference installation is available in
[the self-hosting guide](docs/self-hosting.md); the existing `deploy/compose.yaml`
continues to start the development database only. See the
[self-hosted release plan](docs/self-hosted-release-plan.md).

RateFreak is licensed under the [MIT License](LICENSE). Third-party dependencies,
provider metadata and artwork remain subject to their own licenses and terms.

See [CONTRIBUTING.md](CONTRIBUTING.md) for development setup, verification and
pull requests. Use [SECURITY.md](SECURITY.md) for private vulnerability reporting
and the current reporting-channel setup status.

Start with [current status and remaining work](docs/STATUS.md). Use the
[documentation index](docs/README.md) to find current guides. The core application
is implemented, and [0.1.0 is published](https://github.com/RogelioRomo/ratefreak/releases/tag/v0.1.0)
for the qualified self-hosted reference configuration. The Next.js app is a thin browser-facing proxy; .NET owns authentication,
authorization and business rules. See [web setup](web/README.md),
[release evidence and launch gates](docs/frontend-release-verification.md), and
[operations](docs/custom-catalog-operations.md).

Latest recorded checks, 2026-11-10: **603 backend tests and 719 frontend tests
passed**, plus frontend lint and TypeScript. Earlier production-build/browser
results are dated evidence, not verification of every later change. Local
Google/GitHub acceptance is recorded; deployed provider acceptance remains open.
The API does not automatically load `.env`; runtime provider enablement uses normal
API configuration. Keep credentials out of source control.

## Repository and web app

The backend remains in `src/` and `tests/`. The independently built Next.js app
lives in [`web/`](web/README.md), with its own pnpm lockfile. Deployment assets
live in `deploy/` and shared documentation in `docs/`. Both apps can be changed
in one pull request and deployed independently; no monorepo build tool is required.

For the frontend, install Node.js 24 LTS, pnpm 10 and Python 3 (for dependency
notice collection), then run from the repo root:

```bash
pnpm --dir web install --frozen-lockfile
pnpm --dir web dev
```

Open http://localhost:3000. The installation boundary requires a reachable,
migrated API/database before showing normal application pages.
Run `pnpm --dir web lint`, `pnpm --dir web typecheck`, `pnpm --dir web test`, and
`pnpm --dir web build` to verify frontend changes. The backend setup follows.

## 1. Prerequisites

- A current .NET 10 SDK (`global.json` accepts 10.0 feature bands).
- Docker Engine/Desktop with Compose and permission to use its daemon.
- NuGet connectivity for package and local tool restore.

From the repository root:

```bash
dotnet --info
docker info
docker compose version
dotnet restore RateFreak.sln
dotnet tool restore
dotnet build RateFreak.sln
```

Package versions are pinned in project files. EF Core/ASP.NET packages use 10.0.2
and Npgsql EF uses 10.0.0, a compatible set available in the implementation
environment. Explicit references raise the transitive Microsoft.OpenApi dependency
to 2.7.5 and the integration tests' SSH.NET dependency to 2026.0.0 to address
GHSA-v5pm-xwqc-g5wc, GHSA-mggc-4xg6-vcxf and GHSA-q939-rpr3-3284.
These are not claimed to be the latest security patches. Before
production, update compatible stable 10.x packages and the EF tool together, run
`dotnet list RateFreak.sln package --vulnerable --include-transitive`, and rerun
the complete verification below. Do not disable vulnerability auditing in CI.

## 2. Start local PostgreSQL

```bash
cp .env.example .env
```

Edit `.env` and replace `POSTGRES_PASSWORD` with a long random local password
(for example, generate one with `openssl rand -hex 32`). Keep `.env` untracked.
Then:

```bash
docker compose --env-file .env -f deploy/compose.yaml up -d --wait
docker compose --env-file .env -f deploy/compose.yaml ps
```

PostgreSQL 17 binds only to `127.0.0.1:55432`, with a persistent named volume.
The existing host PostgreSQL listener uses 5432; RateFreak uses 55432 on the host
and 5432 inside its container. Change `POSTGRES_PORT` if 55432 is occupied. Changing the password in `.env` does
not change the password of an already initialized database. The Compose account
is for local development; production requires separate least-privilege runtime
and migration credentials, backups and a tested restore procedure.

## 3. Configure the API

.NET does **not** read `.env` automatically. Compose uses it for PostgreSQL only.
Set the connection string with the same password and port you configured above:

```bash
dotnet user-secrets set 'ConnectionStrings:Default' 'Host=localhost;Port=55432;Database=ratefreak;Username=ratefreak;Password=YOUR_LOCAL_PASSWORD' --project src/RateFreak.Api
export ASPNETCORE_ENVIRONMENT=Development
```

User secrets are a development convenience, not encrypted production storage.
In deployment, inject `ConnectionStrings__Default` from your secret manager.
Do not commit connection strings or place credentials in issue reports/logs.
Missing or malformed configuration fails startup with a sanitized validation message.
A valid but unreachable database permits startup: readiness reports the failure.

Configuration:

| Key | Required | Purpose |
| --- | --- | --- |
| `ConnectionStrings__Default` | Yes | PostgreSQL connection string; Development can use user secrets instead |
| `ASPNETCORE_ENVIRONMENT` | No | Defaults to Production; Development exposes OpenAPI/Swagger UI and loads user secrets |
| `ASPNETCORE_URLS` | No | Listener binding; launch profile uses `http://localhost:5080` |
| `AllowedHosts` | In deployment | Defaults to `localhost;127.0.0.1`; set your API hostname in production |
| `Authentication__DataProtectionKeysPath` | Outside Development | Absolute durable directory for cookie/CSRF encryption keys; Development defaults to ignored `src/RateFreak.Api/.local/keys` |
| `POSTGRES_DB/USER/PASSWORD/PORT` | Development Compose only | Local database settings from `.env` |
| `BrowserProxy__AllowPrivateHttp` / `BrowserProxy__PublicOrigin` | Reference private HTTP hop | Explicitly bridge only service-authenticated requests to a fixed HTTPS browser origin; ordinary forwarding headers do not establish trust |

## 4. Apply the first migration explicitly

```bash
dotnet ef database update --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api
```

`InitialFoundation` is the intentionally empty original baseline. The generated
`AddIdentityAccounts` migration adds Identity's users/roles/claims/login/token
relationships, UUID IDs, UTC timestamps, and unique normalized email/handle indexes.
Both migrations apply to an empty database, or the second extends an existing
foundation database. They are tested against real PostgreSQL. Application startup
never calls `Migrate` or `EnsureCreated`.

For future entity changes, generate and inspect a migration, then apply it:

```bash
dotnet ef migrations add DescriptiveName --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api --output-dir Persistence/Migrations
dotnet ef migrations has-pending-model-changes --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api
dotnet ef migrations script --idempotent --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api --output migration.sql
```

Review SQL before production application. Never remove a deployed migration or
run destructive rollback commands against production without a recovery plan.

## 5. Run and inspect

```bash
dotnet run --project src/RateFreak.Api --launch-profile http
```

In another terminal:

```bash
curl -i http://localhost:5080/health/live
curl -i http://localhost:5080/health/ready
curl -i http://localhost:5080/openapi/v1.json
curl -i http://localhost:5080/api/v1/does-not-exist
```

- `/health/live`: 200 while the process can serve requests; no database access.
- `/health/ready`: 200 only when PostgreSQL is reachable and migrations are applied;
  otherwise 503. Health bodies expose no connection details.
- `/openapi/v1.json`: Development only; documents account routes as JSON.
- `/swagger`: Development-only interactive Swagger UI, using that same document.
  The page and its bundled assets return 404 outside Development. `/` still has no homepage.

Open http://localhost:5080/swagger and expand an operation, then choose **Try it out**.
Register with a valid email, password, handle and display name; log in through
`POST /api/v1/auth/login`, then call `GET /api/v1/users/me` from the same browser.
Swagger UI uses browser session cookies and automatically obtains a fresh CSRF
request token before each same-origin API mutation, including register/login/logout.
No manual token copying or bearer authorization is needed. Normal rate limits still
apply, and these requests modify your local database. External requests receive no
CSRF token from this interceptor. Only the UI package is added; built-in .NET OpenAPI
remains the document generator.
- Missing routes return 404 Problem Details; unexpected exceptions return sanitized
  500 Problem Details. Both include a server-generated `traceId` correlated with
  JSON log scopes. Exception details belong in protected server logs only.

Local HTTP is for development. Production requires HTTPS at a trusted ingress,
explicit proxy/forwarded-header settings, host configuration and private health
monitoring. No trust-all proxy headers or permissive CORS policy is installed.
Outside Development, startup requires an absolute
`Authentication__DataProtectionKeysPath`. Mount it durably with access restricted
to the API user. Configure key encryption at rest or suitably protected storage
before production. Development persists keys in the ignored `.local/keys` directory;
losing keys invalidates sessions. Environment-specific application names keep
Development and Production key purposes separate. The proxy boundary requirements
are below; HTTPS and production ingress/proxy configuration remain deployment work.

## 6. Run tests

```bash
dotnet test tests/RateFreak.UnitTests
dotnet test tests/RateFreak.IntegrationTests --filter 'Category!=Database'
dotnet test RateFreak.sln
```

Unit tests cover configuration validation without exposing supplied credentials.
API tests cover health, OpenAPI exposure, 404/500 responses and key configuration.
Real PostgreSQL integration tests cover migration history/idempotency, normalized
uniqueness including concurrent registration and direct database writes, the account
flow, secure cookies, session persistence across server restart, CSRF, logout replay,
validation, lockout, and separate rate-limit budgets. Docker is required for the
full suite; no provider credentials are needed. Database tests fail rather than
silently skip if Docker is unavailable.

## Follows: Phase 6b

| Method | Route | Contract |
| --- | --- | --- |
| PUT | `/api/v1/users/{userId}/follow` | Session + CSRF; follow target, 204 including repeats |
| DELETE | `/api/v1/users/{userId}/follow` | Session + CSRF; unfollow target, 204 including repeats |
| GET | `/api/v1/users/{userId}/followers` | Public paginated followers |
| GET | `/api/v1/users/{userId}/following` | Public paginated followed users |

Self-follow/unfollow returns 400. Unknown users return 404, including on DELETE.
Lists accept `page` (1..10000, default 1) and `pageSize` (1..100, default 20),
returning `{ items, totalCount, page, pageSize }`. Items expose only `id`, `handle`,
`displayName`, `followedAt`, ordered oldest first with user UUID breaking ties.
An existing user with no relationships returns an empty 200 page.

Relationships are directed and public; following grants no access to private
collections or libraries. All follows responses use `Cache-Control: no-store`.
Separate limits allow 60 reads/IP/minute and 30 writes/account/minute. Rejections
return 429 with `Retry-After`. Repeat/concurrent PUTs preserve the original follow
time. Database constraints prohibit self/duplicate/orphan relationships; deleting
an account cascades its incoming and outgoing follows. Apply `AddUserFollows`
explicitly using the EF update command above. Its rollback removes follows data;
EF commits each migration downgrade separately, so a later refusal does not undo
already-completed downgrades. Back up before any intentional rollback.

Review comments, IGDB, staff moderation and public profiles are implemented.
Feeds and collection discussions remain optional future work; see [current status](docs/STATUS.md).

## Accounts: Phase 2 first slice

| Method | Route | Contract |
| --- | --- | --- |
| GET | `/api/v1/auth/csrf` | Returns `{ requestToken }`, sets antiforgery cookie |
| POST | `/api/v1/auth/register` | `{ email, password, handle, displayName }` -> 201 account profile |
| POST | `/api/v1/auth/login` | `{ email, password }` -> 200 profile + session cookie |
| POST | `/api/v1/auth/logout` | Requires session + CSRF; 204, revokes **all** account sessions |
| GET | `/api/v1/users/me` | Requires session; returns private profile including email |

Registration does not log in automatically. Fetch `/auth/csrf` first, retain the
cookie, and send the returned token as `X-CSRF-TOKEN` on register/login/logout.
Fetch a fresh token after login/logout because it is bound to the current identity.
All examples are relative to `/api/v1`; the exact table routes are authoritative.

Handles use 3–30 ASCII letters/digits/underscores, unique case-insensitively.
Display names use 1–80 trimmed characters without control characters. Emails are
trimmed and validated, with both original and normalized forms bounded to 254
characters, and unique after normalization.
Passwords use 12–128 characters, uppercase/lowercase/digit and at least four unique
characters. Passwords are hashed by Identity and never returned. Login accepts email,
not handle. Unknown accounts, wrong passwords and lockout return the same generic
401. Five failed attempts lock the account for 15 minutes.

Sessions are non-persistent browser cookies with an eight-hour non-sliding ticket.
They are HttpOnly, host-only, SameSite=Lax and Secure outside Development. Production
uses `__Host-ratefreak.session`; local Development HTTP uses `ratefreak.session`.
Logout changes the account security stamp; validation on every authenticated request
rejects previously copied cookies and logs out other devices. This costs a database
lookup per authenticated request. A missing session returns 401 rather than an HTML
redirect. Auth and `/users/me` responses use `Cache-Control: no-store`.

Abuse limits: registration 5/IP/hour, login 10/IP/minute, CSRF issuance 30/IP/minute;
429 Problem Details includes `Retry-After`. Invalid requests consume the budget.
Limits are in-memory per API instance. Optional authenticated browser-proxy
attribution preserves client IP budgets across Next.js; configure both server
secrets and a verified hosting mode as described in `web/README.md` before use.
Shared budgets across multiple API instances remain deployment work.
Kestrel request bodies are limited to 64 KiB. Passwords are bounded before hashing.

The Next.js account proxy forwards session **and** antiforgery cookies, relays
separate `Set-Cookie` updates/deletions and `X-CSRF-TOKEN`, rejects foreign/missing
browser mutation Origin, bounds JSON bodies to 64 KiB, and never caches responses.
It uses a fixed upstream and an explicit local-account allowlist. Service-authenticated
client-address headers affect rate limits only; .NET authenticates/authorizes the
actual user cookie. No permissive CORS policy is needed. OAuth/provider/catalog
proxy routes are not enabled by this slice.

Local password accounts intentionally have unverified emails and use saved-code
password recovery without email delivery; see [ADR 0014](docs/adr/0014-account-recovery.md).
External sign-in below provides provider-managed authentication/recovery. Before
public launch, finish HTTPS/ingress and key-storage hardening, verify recovery on
the deployed release, and review abuse controls/account retention. Profile editing,
public profiles, moderation endpoints, IGDB and MusicBrainz are implemented. TMDB activation is
verified locally; IGDB and MusicBrainz live search/preview are also verified using
the supplied credentials/contact. Normal runtime enablement remains a configuration
step; authenticated live imports were not part of those read-only checks.
See `docs/adr/0004-local-accounts.md` for the recorded implementation defaults.

### Optional GitHub and Google sign-in

Both are additional sign-in options; password registration/login remain available.
No email delivery service is used. New provider accounts have no local password;
recovery depends on the provider or another identity explicitly linked beforehand.
A matching email **never** merges accounts or recovers an existing password account.
If the email already belongs to an account, sign in to that account first and link.

| Method | Route | Behavior |
|---|---|---|
| GET | `/api/v1/auth/providers` | Names and enabled flags only |
| POST | `/api/v1/auth/external/{provider}/start` | CSRF; redirects to Google/GitHub; already signed in -> 409 |
| GET | `/api/v1/auth/external/{provider}/callback` | OAuth middleware callback; validates state/correlation/PKCE |
| GET | `/api/v1/auth/external/complete` | Fixed callback destination; linked identity -> profile/session, new identity -> `{ requiresRegistration: true, provider }` |
| GET | `/api/v1/auth/external/pending` | Short-lived onboarding status; no normal session required |
| POST | `/api/v1/auth/external/register` | CSRF, `{ handle, displayName }`; 201 profile/session |
| GET | `/api/v1/users/me/logins` | Session; `{ hasPassword, providers }`, no provider IDs/tokens |
| POST | `/api/v1/users/me/logins/{provider}/start` | Session + fresh CSRF; redirects to explicitly link provider |

Provider names are exactly `google` and `github`. Starts return 404 for unknown
providers, 503 when disabled, 400 for an origin mismatch. Callback failures return
sanitized 400; missing/expired/consumed tickets return 401. Email or handle/login
collisions return generic 409. Choose another handle and retry onboarding within
its five-minute lifetime. New identities require a valid provider-verified email:
Google's verified email or GitHub's verified primary email, including private email.
An existing provider mapping continues working without a current email. Linking
preserves the account's email and verification state and requires the original
session/security stamp to remain valid; it cannot move a login between accounts.
Only one identity per provider per account is allowed. No unlink/password-setting
endpoint is included.

The client initiates starts with a CSRF-protected POST and follows the OAuth
redirect as a browser navigation. A fetch client must handle navigation deliberately;
ordinary cross-origin fetch redirects are not a frontend login implementation.
Direct API clients receive fixed completion JSON. The Next browser adapter now
turns validated start redirects into navigation URLs, handles the provider callback
and fixed completion hop, and sends the browser to clean frontend pages. No
arbitrary return URL is accepted.
Fetch a fresh CSRF token after authentication changes. All these responses, including
errors and redirects, use no-store. Callback endpoints belong to middleware rather
than the generated OpenAPI operation list.

Temporary external cookies are HttpOnly, host-only, SameSite=Lax, Secure outside
Development, and expire in five minutes without sliding renewal. They grant no
normal account access. PostgreSQL stores one-time challenge IDs/expiry only; successful
completion consumes the ID atomically, preventing copied completion-cookie replay.
Expired rows are cleaned during subsequent starts. Onboarding creation and login
mapping are transactional. Access/refresh tokens are never persisted or returned.
Outbound requests use fixed HTTPS endpoints, no redirects, 10-second per-request
timeouts and 64-KiB buffered response caps. OAuth handler diagnostic logging is
disabled because framework errors/trace messages can contain provider error values
and full authorization URLs. Keep ingress/access logs from recording auth queries,
cookie headers or response bodies as part of deployment configuration.

Budgets per API instance: starts 10/IP/minute, completion/pending/discovery share
60/IP/minute, onboarding 5/IP/hour, login-list/link starts 10/account/minute.
Callbacks have a separate 30/IP/minute budget before authentication middleware.
429 responses include Retry-After. Deployment-wide limits require ingress/shared
coordination.

Register a Google **Web application** OAuth client and a GitHub **OAuth App** using
their official setup guides:
[Google](https://learn.microsoft.com/en-us/aspnet/core/security/authentication/social/google-logins?view=aspnetcore-10.0),
[GitHub](https://docs.github.com/en/apps/oauth-apps/building-oauth-apps/authorizing-oauth-apps).
Keep separate development/production credentials. Configure exact callbacks using
the frontend's canonical browser origin when using Next, for example:

```text
http://localhost:3000/api/v1/auth/external/google/callback
http://localhost:3000/api/v1/auth/external/github/callback
```

Use the actual running port/scheme. Production requires HTTPS. The enabled-provider
configuration requires `Authentication:External:PublicOrigin` (origin only, no path,
query, fragment or credentials), and each provider's `Enabled`, `ClientId`,
`ClientSecret` under `Authentication:External:Google` / `GitHub`. Environment names
use double underscores, as shown in `.env.example`; .NET does not automatically
load that file. Put secrets in API user-secrets or deployment secret storage and
enable only after credentials/callbacks are configured. No real credentials are
included or activated. Google consent/audience restrictions still apply to live users.

Before deployment, configure AllowedHosts and durable Data Protection keys. With
Next, set `Authentication:External:PublicOrigin` to the exact `RATEFREAK_WEB_ORIGIN`
(origin only, without a trailing slash). The existing shared proxy secret
authenticates a narrowly scoped `X-RateFreak-Browser-Origin` bridge; only OAuth
routes use the API-configured public scheme/host. Arbitrary forwarding headers
never establish this trust. Keep the API private/restricted at ingress as designed.
Direct API-only clients still use the actual canonical API origin and JSON flow.
No provider credentials or public deployment are provisioned here.

The additive `AddExternalSignIn` migration creates replay-state storage and replaces
the nonunique login user index with unique `(user_id, login_provider)`. Existing
duplicate pairs cause migration failure, without deleting mappings. Downgrade
removes transient challenges and restores the old index, preserving users, hashes
and login mappings; in-flight sign-ins must restart. Old application versions do
not understand these flows. See ADR 0010 and the approved external-sign-in design.

## Account export and deletion

Account settings include **Data and privacy**. Exports and permanent deletion
require fresh confirmation using the current local password or an already-linked
Google/GitHub identity. A final deletion dialog explains retention, offers Cancel
and requires the exact current handle; provider callbacks never delete automatically.

| Method | Route | Behavior |
| --- | --- | --- |
| GET | `/api/v1/users/me/data` | Account confirmation options and retention policy; no-store |
| POST | `/api/v1/users/me/data/confirm` | `{ operation: "export" or "delete", password }`; issues a five-minute, single-use HttpOnly operation grant |
| POST | `/api/v1/users/me/data/external/{provider}/start` | `{ operation }`; confirms an already-linked provider identity on the same account |
| POST | `/api/v1/users/me/data/export` | `{}` and export grant; private ZIP attachment, maximum 256 MiB |
| POST | `/api/v1/users/me/data/delete` | `{ handle }` and deletion grant; removes the account and revokes sessions |

All routes require authentication; POSTs require antiforgery protection. The
grant is account/security-stamp/operation bound and cannot be replayed after
logout, recovery or use. No credentials, recovery codes, provider subjects,
private storage paths or staff-only notes belong in the export.

Deletion removes live account/personal data and private contributions. Public
custom items and categories retain their IDs, metadata, artwork and moderation
state without account attribution so other people's references keep working.
Private-item erasure also removes dependent references/discussions; reviews take
their comments with them. The last administrator must appoint another first.

Recovery events expire after 90 days while active and immediately on deletion.
Pseudonymized resolved moderation records expire 365 days after resolution; open
reports remain until resolved. Public catalog contributions remain. Backup copies
must expire within **30 days**, enforced by the deployment operator, with an
independent erasure journal replayed before any restored database serves traffic.
Do not promise that all retained records disappear on a single date.

Configure `AccountData__ErasureJournalPath` to an absolute, preprovisioned durable
file outside normal database/artwork backups before enabling deletion. Unconfigured/unavailable
journaling prevents deletion; export is independent. See [ADR 0017](docs/adr/0017-account-data-lifecycle.md)
and the [account operations runbook](docs/account-data-operations.md) for backup
expiration, restore replay, cleanup and migration acceptance. Production acceptance
requires evidence from the actual backup store and an isolated restore drill.

## Structure and project references

```text
RateFreak.sln
web/                         Next.js App Router / TypeScript / pnpm
src/RateFreak.Api             -> Application, Infrastructure (composition)
src/RateFreak.Application     -> Domain
src/RateFreak.Domain          -> no framework/package dependencies
src/RateFreak.Infrastructure  -> Application, Domain; EF Core/Npgsql
tests/RateFreak.UnitTests
tests/RateFreak.IntegrationTests
deploy/compose.yaml
```

Application contains plain account contracts, input rules and an account-service
interface. Infrastructure implements that interface with ASP.NET Identity; Identity
entities and EF mappings stay there. Domain contains the canonical catalog models and remains free of framework dependencies. No generic repository
or CQRS framework is introduced. Provider contract tests exercise the TMDB adapter
without live credentials.

The solution was created with `dotnet new sln --name RateFreak --format sln` and
`dotnet sln RateFreak.sln add` for the six projects. References are explicit in
`.csproj` files, so normal restore/build reproduces the dependency graph.

## Stop the local database

```bash
docker compose --env-file .env -f deploy/compose.yaml down
```

This preserves data. Adding `--volumes` deletes the local database volume.

See `docs/adr/` for decisions and `docs/STATUS.md` for current
verification results and remaining work.


## Canonical catalog (Phase 2)

Public reads are available in Development Swagger at http://localhost:5080/swagger:

- `GET /api/v1/media?q=planet&type=movie&page=1&pageSize=20`
- `GET /api/v1/media/{id}`

Supported types are `movie`, `tv_show`, `album`, `video_game`, `book` and `custom`; TV seasons/episodes and album
editions/tracks are deferred. Search
matches literal, case-insensitive title substrings. Search text is trimmed and limited
to 200 characters; null characters are rejected. Page defaults to 1 (maximum 10000),
page size to 20 (maximum 100). Results contain `items`, `page`, `pageSize`, and
`totalCount`, ordered by title then UUID. Count and page are separate queries, so
concurrent future imports can change the count between requests. Lists omit metadata
and descriptions; details include both and the external identity mappings. Invalid
queries return 400 Problem Details, missing/malformed IDs 404. Catalog reads share
an independent 60/IP/minute budget with 429 and Retry-After on exhaustion.

`AddCanonicalCatalog` adds `media_items` and `media_external_ids`; apply it using the
existing explicit migration procedure. PostgreSQL enforces media types, nonblank
titles, JSON-object metadata, foreign keys and unique provider/namespace/external-ID
triples. Namespaces distinguish, for example, TMDB movie 42 from TV 42. A canonical
record can have several provider mappings. Titles are never used as unique identity.
Deletion is restricted while external mappings exist.

The catalog starts empty and contains no bundled demo records. Provider imports
use the authenticated flows below; custom items use the dedicated creation and
management endpoints. The original catalog-read slice fetches no external metadata
or images. Search uses bounded offset pagination and substring scans; consider
indexes or another pagination strategy when measured volume requires them.
Saved-code recovery is implemented; email verification/delivery is intentionally
excluded. See [current status](docs/STATUS.md) for launch work.


## TMDB integration (Phase 3)

TMDB's developer API is free for **non-commercial** use with attribution. Commercial
projects must arrange a license with TMDB; do not assume a monetized RateFreak is
covered. Source: [TMDB FAQ](https://developer.themoviedb.org/docs/faq), checked
2026-10-29. Review the full terms accepted in your TMDB account before deployment;
the terms page could not be retrieved by the documentation crawler. Long-term
metadata/image usage and commercial rights require that review. Search caching,
artwork copying/proxying and automatic metadata refresh are not implemented.

Attribution: **This product uses the TMDB API but is not endorsed or certified by
TMDB.** Source: [The Movie Database](https://www.themoviedb.org). The provider UI
displays the attribution notice and source link. Required
[approved TMDB logo](https://www.themoviedb.org/about/logos-attribution) placement
and complete deployed attribution/rights acceptance remain release work; keep
RateFreak branding more prominent. The capability notice alone does not establish
compliance with every provider requirement.

Create a TMDB account and request developer API access in
[account API settings](https://www.themoviedb.org/settings/api). Use the **API Read
Access Token**, not a user session token or browser-side key. Store it only in
.NET user-secrets during development or the production secret store. Do not paste
it into chat, source, `.env.example`, Swagger requests, or a shell argument saved
in history. Configure these .NET keys:

| Key | Default / requirement |
| --- | --- |
| `Providers:Tmdb:Enabled` | `false`; enable only once the token is configured |
| `Providers:Tmdb:AccessToken` | Required when enabled; secret |
| `Providers:Tmdb:Language` | `en-US`; two lowercase language letters, hyphen, two uppercase region letters |
| `Providers:Tmdb:TimeoutMilliseconds` | `4000`; allowed 500–15000 |
| `Providers:Tmdb:PolicyPath` | Absolute path to the current private TMDB policy, required for lifecycle reconciliation even with upstream access disabled |

For agent-assisted local activation without shell commands, save only your token
in the ignored `.local/tmdb-token.txt` file (prepared with owner-only permissions)
and tell the agent it is ready. This file is an input handoff, not application
configuration: the agent will move the value into .NET user-secrets, enable TMDB,
remove the handoff file, restart and verify live access without printing the token.

Environment variables use `__` instead of `:`. .NET does not automatically load
`.env`. Invalid enabled-provider configuration fails startup with a sanitized
message. The adapter's API origin is fixed HTTPS and redirects are disabled. No
client-supplied URL is fetched and the token appears only in a redacted bearer
header. Upstream availability does not affect catalog readiness while local expiry
reconciliation is healthy and the current protected policy is valid. Missing or
changed/unreconciled policy withholds dependent catalog traffic until cleanup succeeds.

For a Linux local development checkout, explicitly provision disposable provider
storage before starting the API/web. This creates no provider credentials and
never replaces an existing policy:

```bash
python3 - <<'PYCODE'
from pathlib import Path
import os, sys
sys.path.insert(0, 'deploy/self-host')
from entrypoint import prepare_tmdb_storage, prepare_igdb_storage
root = Path('.local/provider-runtime').resolve()
for name in ('runtime', 'storage', 'independent'):
    (root / name).mkdir(mode=0o700, parents=True, exist_ok=True)
prepare_tmdb_storage(root, os.getuid(), os.getgid())
prepare_igdb_storage(root, os.getuid(), os.getgid())
PYCODE
export Providers__Tmdb__PolicyPath="$PWD/.local/provider-runtime/independent/tmdb/tmdb-policy.json"
export RATEFREAK_TMDB_POLICY_PATH="$Providers__Tmdb__PolicyPath"
export RATEFREAK_TMDB_CACHE_PATH="$PWD/.local/provider-runtime/storage/tmdb-posters"
export Providers__Igdb__PolicyPath="$PWD/.local/provider-runtime/independent/igdb/igdb-policy.json"
export RATEFREAK_IGDB_POLICY_PATH="$Providers__Igdb__PolicyPath"
export RATEFREAK_IGDB_CACHE_PATH="$PWD/.local/provider-runtime/storage/igdb-covers"
```

Keep that policy current and private; do not clear it to recover from an error.
The Compose reference package provisions and mounts these paths through `prepare`.
The managed TMDB poster route and policy enforcement target the supported Linux
runtime. No persistent project instance is upgraded by these documentation steps.

In [Development Swagger](http://localhost:5080/swagger):

1. `GET /api/v1/media/providers` lists capabilities and enabled configuration state
   (not a live TMDB health check; never returns the token).
2. `GET /api/v1/media/external/search?q=Alien&type=movie&page=1` searches TMDB.
   Type is `movie` or `tv_show`, page 1–500, trimmed search 1–200 characters without
   controls. Results contain at most 20 normalized items, excluding adult records.
3. `GET /api/v1/media/external/tmdb/movie/11` previews normalized details.
4. Register/login, then `POST /api/v1/media/import` with
   `{ "provider": "tmdb", "externalId": "11", "mediaType": "movie" }`.
   Swagger supplies fresh CSRF automatically. Extra JSON properties are rejected.

Imports re-fetch details from TMDB rather than trusting preview/client fields.
New imports return 201 and a canonical detail Location; repeats return 200 and the
same `mediaId` without re-fetching. Scheduled TMDB synchronization now replaces
provider-owned fields from five months, and expires them at six months, while
preserving independent user content and moderation flags. Creating the
item and provider mapping is transactional, including concurrent imports. Movie
and TV IDs use separate namespaces. No title-based merging or personal-library
write occurs. The additive `20261124233146_AddTmdbContentLifecycle` migration
adds lifecycle scheduling and imported-poster history; other installations require
their own reviewed upgrade. See the [TMDB lifecycle runbook](docs/self-hosting.md#tmdb-refresh-expiry-and-removal).

Missing provider details return 404. Disabled/busy/unavailable providers return 503,
upstream rate limits return 503 plus Retry-After, malformed upstream data returns
502, and upstream timeouts return 504. These are sanitized Problem Details, never
silent empty results or raw upstream errors. Public external search/preview share
20/IP/minute; imports allow 10/account/minute. Limits are per API instance.
Outbound work is capped at four concurrent operations without a queue, one retry
for transient failures, 1 MiB responses and the configured overall timeout. 429
retries wait for Retry-After only when it permits a wait of at most one second;
longer waits are passed back. No quota or SLA is assumed from TMDB.

Automated contract tests use representative fake HTTP responses; integration tests
run imports against real PostgreSQL including concurrent duplicate requests. No
real credentials or live TMDB calls are needed for normal test runs. **Local live TMDB
verification passed on 2026-10-29** (search, preview, protected import and repeat identity).
Saved-code recovery is implemented; local email verification/delivery is intentionally
excluded by [ADR 0014](docs/adr/0014-account-recovery.md). Production acceptance and
operational/policy gates remain open.


## Personal library, ratings and reviews (Phase 4)

All mutations use the existing session cookie and `X-CSRF-TOKEN` flow. Swagger
supplies fresh tokens automatically. Authenticated operations derive ownership
from the session; request bodies cannot specify a user ID and reject extra fields.

| Method | Route | Behavior |
| --- | --- | --- |
| GET | `/api/v1/users/me/library` | Your private paginated library; optional `status`, `type`, `q` and `sort` |
| GET | `/api/v1/users/me/library/{mediaId}` | Your own tracking entry;404 when absent |
| PUT | `/api/v1/users/me/library/{mediaId}` | Replace tracking status and optional dates |
| PATCH | `/api/v1/users/me/library/{mediaId}/status` | Change status only; expected account/status required, dates preserved |
| DELETE | `/api/v1/users/me/library/{mediaId}` | Remove your entry; 204 even if absent |
| GET | `/api/v1/media/{mediaId}/review` | Your own visible review;404 when absent/hidden |
| GET | `/api/v1/media/{mediaId}/rating` | Your rating; 404 when unrated |
| PUT | `/api/v1/media/{mediaId}/rating` | Set/update your rating |
| DELETE | `/api/v1/media/{mediaId}/rating` | Remove your rating; 204 even if absent |
| GET | `/api/v1/media/{mediaId}/ratings` | Public local community count and average |
| GET | `/api/v1/media/{mediaId}/reviews` | Public reviews, newest first |
| POST | `/api/v1/media/{mediaId}/reviews` | Create your review; 201 or 409 if already reviewed |
| GET | `/api/v1/reviews/{id}` | Public review details |
| PATCH | `/api/v1/reviews/{id}` | Replace your review body and spoiler flag |
| DELETE | `/api/v1/reviews/{id}` | Delete your review |

Library search `q` matches a case-insensitive literal title substring within your
readable library. Outer whitespace is trimmed; blank means no search. Input is
limited to 200 UTF-16 units and must not contain NUL. `%`, `_` and backslashes are
literal characters. Unknown/duplicate library query parameters are rejected.
`sort` accepts `recently_added` (default), `recently_completed`, `title`,
`highest_rated` and `lowest_rated`. Completion sorting uses the optional completion
date, with undated entries last; rating sorts put unrated entries last in either
direction. Title sorting is case-insensitive using database conventions. Equal
values use creation time descending then media UUID. Filtering and sorting happen
before pagination. Each library entry includes nullable `ownRating`; zero is a
valid rating. This value belongs only to the authenticated account.

Status-only PATCH accepts `{ "status": "completed", "expectedStatus": "planned" }`
and one `X-RateFreak-Account-Id` UUID header matching the signed-in account. It
requires CSRF, never recreates a missing entry, and changes only status/update time.
Stored start/completion dates survive concurrent date edits. A changed status or
account mismatch returns 409; missing/unreadable entries return 404. Refresh the
session and entry before retrying a conflict. Full tracking PUT retains its
replacement semantics below.

Library PUT example:

```json
{ "status": "completed", "startedAt": "2026-10-01", "completedAt": "2026-10-02" }
```

Statuses are `planned`, `in_progress`, `completed`, `paused`, `dropped`, for movies
TV, albums and games alike. Dates are optional date-only values; completion cannot precede start.
PUT replaces all fields, so omitted dates become null. Dates do not automatically
change status and status changes do not infer dates. No episode/progress counters.

Completion history: `GET /api/v1/users/me/library/history` accepts optional `year`
(1–9999), `month` (1–12, requires an explicit year), `page` and `pageSize` with the
same API paging limits. Unknown/duplicate/non-numeric parameters are rejected.
Only your currently readable Completed entries with a completion date count;
custom items use the same visibility policy. The default year is your latest
eligible completion year, falling back to the current UTC year for empty history.

The response supplies `year`, nullable `month`, `availableYears`, twelve `months`
(`month`/`count` pairs including zeros), `annualTotal`, selected-period `totalCount`,
account-wide `missingDateCount`, paginated `items`, `page` and `pageSize`. Month
filtering affects the list/count while the twelve month totals still describe the
whole selected year. Entries use the existing library shape with current own
rating. Date-only ordering is completion date descending, then media UUID; one
repeatable-read snapshot covers eligibility, aggregates and rows. Counts reflect
subsequent tracking/date/status edits and removals. This is a private recap of
current records, not a permanent diary or repeated-completion log. No new schema
or lifecycle/export format is introduced. See [verification](docs/library-history-verification.md).

Rating PUT: `{ "score": 4.5 }`. Scores run **0–5 inclusive, in 0.5 steps**.
Omitted/null scores are invalid; zero is a real rating. One current rating per
user/media. Public aggregate: `{ "count": 2, "average": 4.25 }`; averages need not
be half steps. Empty aggregates have `count: 0`, `average: null`. Provider scores
are never included. Setting a rating does not require a completed library status.

Review POST/PATCH: `{ "body": "My review", "isSpoiler": false }`. One public,
editable review per user/media; body required for both POST and PATCH. Trimmed
body length 1–10000 UTF-16 code units. Tab/newline allowed, other controls and
malformed Unicode rejected. Omitted `isSpoiler` defaults to false, including edits.
Text is stored literally: clients must render it as text, never insert raw HTML.
Spoiler content is returned with its flag; clients decide when to reveal it.
Public authors expose ID, handle and display name, without email. Editing/deleting
another user's review returns 404, as does an unknown review.

Libraries, ratings and reviews have independent lifecycles. Removing a library
entry does not remove the rating or review; rating/review creation does not add
a library entry. Concurrent library/rating PUTs upsert one record; duplicate review
creation yields 201/409. Account deletion cascades these records at the database
level; no account-deletion endpoint is introduced here. Catalog deletion is restricted.

Both lists use `page` 1–10000, `pageSize` 1–100 (default 1/20). Reviews retain creation-time ordering; library ordering is described above. Total count and page use one consistent DB snapshot.
Private reads send no-store and allow 60/account/minute; writes share 30/account/minute.
Public reviews/aggregates share the existing 60/IP/minute catalog budget. A 429
includes Retry-After. Limits remain per instance. Authenticated mutations require CSRF.

Apply `AddPersonalMedia` with the EF database update command above. The additive
migration creates `user_media`, `ratings`, `reviews`, constraints and indexes only.
The original backend Phase4 added no frontend; the web app now exposes library,
ratings and public reviews, including two authenticated own-record reads with no
schema change. Private reviews are not supported; public review/comment moderation
and list collections are implemented separately. Saved-code recovery is implemented,
while deployed acceptance and production policy/operational gates remain open.


## Custom catalog items, categories and lists

Catalog items now include user-created subjects alongside the four provider-backed
media types. Existing UUIDs, provider mappings, ratings and reviews are preserved.
Provider import still accepts only its supported media types; dynamic categories
are separate UUIDs, not provider namespaces or new media-type constants.

Create/reuse an accessible category with `GET /api/v1/categories?q=Flowers` and
`POST /api/v1/categories` with `{ "name": "Flowers", "scope": "public" }`.
Omitted scope defaults private. Names normalize Unicode, case and whitespace;
public normalized names are unique, private names are unique per owner. Public
categories are immediately shared. Searching a merged public name returns its active
target; old category UUID filters resolve through the retained alias.

Create an item with `POST /api/v1/media`:

```json
{
  "title": "Blue hydrangea",
  "description": "A flower in my garden.",
  "categoryId": "CATEGORY_UUID",
  "visibility": "private"
}
```

Visibility defaults private. Custom items use type `custom`, one optional image,
existing 0–5 half-point personal ratings, reviews and review comments. No custom
field schemas, separate ratings, mandatory release dates or arbitrary image URLs.
The title limit is 300 characters; description limit is 20,000. All mutation DTOs
reject unknown/duplicate members and derive ownership from the authenticated session.

Creator operations use the current `expectedRevision`:

| Method | Route | Behavior |
| --- | --- | --- |
| PATCH | `/api/v1/media/{id}` | Replace title, description and category |
| GET | `/api/v1/media?ownOnly=true` | Own management list, including archived items |
| GET | `/api/v1/media/{id}/manage` | Creator-only management detail |
| POST | `/api/v1/media/{id}/publish` | Explicit publication with active public category |
| POST | `/api/v1/media/{id}/unpublish` | Preserve contributions/memberships; restrict access |
| POST | `/api/v1/media/{id}/archive` | Reversible removal from ordinary surfaces |
| POST | `/api/v1/media/{id}/restore` | Restore to private status |
| PUT | `/api/v1/media/{id}/artwork` | Multipart file + expectedRevision |
| DELETE | `/api/v1/media/{id}/artwork` | JSON expectedRevision; remove current image |

A private item may use its creator's private category or a public category. A public
item must use an active public category. To publish from a private category, explicitly
select/reuse/create a public category; other private items are never published implicitly.
Unpublishing keeps other people's ratings/reviews/comments and list memberships in
storage. They become inaccessible to other ordinary users, including their authors;
the item creator retains access to previously public contributions. Republishing
restores eligible contributions without clearing moderation holds. Archive never
cascades shared data. Account deletion separately removes private content and
detaches ownership of public contributions; see [account data controls](#account-export-and-deletion).

The common access policy covers catalog search/detail, ratings/aggregates, reviews,
comments, reports, library and collection reads/writes. Authorization precedes paging
and counts. Inaccessible direct IDs return 404, including personal-row deletes;
absent personal rows on an accessible item still delete idempotently with 204.
Ordinary admin browsing has no private-item bypass. The existing transaction-scoped
moderation advisory lock now also serializes visibility-sensitive item/list writes.

Existing public lists remain editable when a member becomes unavailable. Owners can
explicitly confirm `DELETE /api/v1/collections/{id}/unavailable-items?expectedRevision=N`
to remove unavailable references without exposing hidden IDs/counts. This operation
never deletes catalog items or contributions and is never automatic.

### Uploaded artwork

Enable uploads with `Artwork__Enabled=true` and an absolute `Artwork__RootPath`,
for example `/var/lib/ratefreak/uploads`. The service account must own a persistent
read/write directory outside `wwwroot`; container deployments must mount it durably.
The database stores only asset UUID, file key and metadata, never image bytes.

Accept one static JPEG/PNG/WebP input up to 5 MiB and 20 megapixels (at most 8192 pixels
per axis). SkiaSharp 4.155.0 re-encodes WebP at up to 2048 pixels on the longest edge,
strips metadata and applies orientation. Invalid/animated images and SVG are rejected.
Ordinary request limits stay 64 KiB; only multipart artwork PUT allows 5 MiB plus 64 KiB
framing. Uploads share the existing authenticated write budget.

Images are served through `/api/v1/media/{id}/artwork/{assetId}` with a fresh access
check, `Cache-Control: no-store` and `X-Content-Type-Options: nosniff`. Do not expose
uploads as static files or send private images through the Next image optimizer.
Replacement uses a new file/UUID, then switches its database reference transactionally;
old URLs stop resolving. Filesystem and database commits are not one transaction:
failed promotions/references preserve the old asset, and bounded hourly cleanup
removes unreferenced files older than 24 hours while protecting active staging leases.
Back up and restore database metadata and uploaded files together. See the
[operations runbook](docs/custom-catalog-operations.md).

### Category and item moderation

Signed-in users report public custom items/categories through `/media/{id}/reports`
and `/categories/{id}/reports`, using the existing reporting budget and CSRF rules.
Moderators/Admins can inspect/hold public custom items; Admin alone manages public
categories. Public category rename/merge/hide/restore endpoints are under
`/api/v1/moderation/categories/{id}/{action}`; requests require current revision(s)
and a reason. Admin category listing includes hidden categories but never other
people's private categories. Seeded categories cannot be merged or hidden.

Existing role rechecks, self-moderation prohibition, audit metadata and moderation
holds remain. A retained report permits staff to inspect its formerly-public target
and current artwork through report-specific staff routes, without granting general
private-item browsing. Direct staff artwork inspection is limited to public items.
Reports show current content, not an immutable historical image/content snapshot.

### List-only collections

Collections retain name, description, owner, visibility, timestamps and revision.
Creation accepts `{ name, description, visibility }`; adding an entry accepts
`{ expectedRevision, mediaItemId, position }`; updating an entry accepts only
`{ expectedRevision, position }`. All existing `/collections` and `/items` URLs remain.
Reads project membership metadata and a live `media` summary. Removing a membership
never deletes the item or its ratings/reviews. Each item occurs once per list.

Private items may be added only to their creator's private lists. Publishing a list
with private/archived/held members is rejected. A member that later becomes private
stays stored, but inaccessible members disappear from visitor results and totals.
The owner may see their own private item in an already-public list; visitors cannot.

`/fields` and deletion-impact routes, custom entry titles/data and schemaVersion
are retired. Legacy payloads are rejected. Existing-collection writes keep expected
revision checks, parent locking and `X-Collection-Revision`; stale writes return409.

**Upgrade gate:** `ConvertCollectionsToLists` refuses to remove schema while any old
memberships or fields remain. It never deletes them automatically. The separately
invoked offline test reset tool defaults to counts-only and requires an exact database
name plus `--confirm-test-data-loss` to clear only test entries/fields and advance
collection revisions. No live reset has been performed by this implementation.
Stop old writers, confirm external consumers and follow the operations runbook before
an actual cutover. Deleted test field values cannot be recovered by schema rollback.

## MusicBrainz albums and songs (Phase 6a, extended 2026-11-27)

MusicBrainz adds `album` media with search, preview and protected import through the
existing provider routes. A canonical album represents a MusicBrainz release group,
so editions/remasters share a single rating/review identity. Only primary type Album
is accepted; live albums, compilations and soundtracks can qualify. EPs, singles,
explicitly non-musical audiobook/audio-drama/spokenword/interview album groups
are excluded. Songs use MusicBrainz recording identities rather than edition-specific tracks. No MusicBrainz write-back or user account is involved.

The adapter is **disabled by default**, including the current local configuration.
Automated tests use simulated responses; no real MusicBrainz calls are required.
Live search and preview succeeded on 2026-10-30 for Random Access Memories using
the supplied maintainer contact and a temporary process with the provider enabled.
The process was stopped and saved settings were unchanged. No live import was made.
To enable actual search/import, choose a maintainer contact email or HTTPS project/
contact URL that you consent to send to MusicBrainz in the outbound User-Agent.
Do not use the example below as an actual contact or infer one from Git settings.

| Configuration | Default / requirement |
| --- | --- |
| `Providers:MusicBrainz:Enabled` | false |
| `Providers:MusicBrainz:Contact` | Chosen email or HTTPS contact URL required when enabled; max 256 ASCII characters, no header controls |
| `Providers:MusicBrainz:TimeoutMilliseconds` | 6000; allowed 1500–15000, includes pacing/retry/body time |

Store chosen Development settings with .NET user-secrets; production configuration
uses `Providers__MusicBrainz__...`. No API key is currently required for read-only
MusicBrainz access. This identification enables local requests, not public deployment.
See [MusicBrainz API](https://musicbrainz.org/doc/MusicBrainz_API) and
[identification/rate limits](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting),
checked 2026-10-30.

Routes:

- `GET /api/v1/media/providers` lists configured metadata adapters, supported types,
  attribution and enabled states, without contact/tokens.
- `GET /api/v1/media/external/search?provider=musicbrainz&type=album&q=Year%20Zero&page=1`
  searches album title or artist with an escaped literal phrase. Pages 1–500,
  20 upstream results/page; filtering may produce shorter pages. No raw Lucene input.
- `GET /api/v1/media/external/musicbrainz/album/{releaseGroupUuid}` previews an album.
- `POST /api/v1/media/import` with
  `{ "provider": "musicbrainz", "externalId": "RELEASE-GROUP-UUID", "mediaType": "album" }`
  imports authoritative server-fetched details. Use a real nonempty dashed UUID;
  uppercase UUIDs normalize to lowercase. Requires the existing session and CSRF flow.

Omitting provider on search still selects TMDB. TMDB retains movie/tv_show support
and integer identity rules. Unknown search/import providers and invalid type/ID
pairs return 400; unknown preview provider returns 404. Valid non-album/missing
MusicBrainz details return 404. Existing imports return 200 with the same canonical
ID even when the provider is later disabled; first imports return 201. Concurrent
imports create one item/mapping, never title-merge or overwrite curated records.

Album title remains separate from artist credits. Metadata includes `artistCredit`,
ordered `artists` (id/name/joinPhrase), `primaryType`, `secondaryTypes` and optional
`firstReleaseDate`. A valid year/year-month is preserved without inventing a day;
`releaseDate` is non-null only for a complete valid date. Description remains null.
Album image references use `https://coverartarchive.org/release-group/{uuid}/front-500`.
Covers load directly in the browser without the public optimizer or a local image
cache; missing/failed covers retain the standard fallback. Existing albums with a
null image reference resolve a cover from their MusicBrainz release-group mapping
at read time, without updating stored metadata or replacing existing artwork.
Artwork is separate from MusicBrainz's CC0 metadata and remains subject to its
owners' rights; see [Cover Art Archive](https://musicbrainz.org/doc/Cover_Art_Archive)
and its [API](https://musicbrainz.org/doc/Cover_Art_Archive/API).
No annotation, tags, genres or provider ratings are imported.
Albums work with existing library statuses, ratings, reviews, catalog/library type
filters and collections; imports do not automatically create personal records.

Songs use the same endpoints with `type=song` / `mediaType: "song"`:
`GET /api/v1/media/external/search?provider=musicbrainz&type=song&q=Survivalism&page=1`
and `GET /api/v1/media/external/musicbrainz/song/{recordingUuid}`. Recording IDs
use the `recording` namespace, distinct from album release groups. Artist credits,
optional `lengthMilliseconds`, `disambiguation` and partial `firstReleaseDate` are
preserved. Distinct recordings (studio, live, remixes) remain distinct items;
recording previews and search show artist/version details. Songs support ratings,
reviews, lists and library tracking. Song artwork is selected from releases attached to that exact recording,
with official albums preferred over singles, compilations and bootlegs. Search
uses embedded release data without extra per-result requests; details include
releases and release groups in the existing metadata request. The selected
release title and validated MusicBrainz source link appear with the song. Covers
use the related release group, or the exact release when no group is available
or MusicBrainz explicitly reports a front cover there. Missing associations and
unavailable images retain the fallback. New imports store the cover and release
context without automatically importing the album. Previously imported songs
retain their stored data; no background metadata refresh is introduced.

MusicBrainz album and song discovery defaults to **Only show results with artwork**.
The browser checks actual image loads (up to four at a time, with an eight-second
limit per cover); a URL alone does not qualify. Results appear as covers load.
Uncheck the option and submit Search providers to include missing/failed covers,
or use Show all results on a fully filtered page. The opt-out is preserved as
`artwork=all` in discovery URLs and is never sent to the metadata API. Pagination
continues to follow upstream pages, so a page with no loaded covers can still
have a Next page. Other providers and direct preview/import access are unchanged. The `AddSongs` migration seeds Songs and widens the type constraint;
upgrade refuses conflicting seed/category names, and rollback refuses dependent
songs/category usage or modifications. Apply through the normal migration process;
never delete user content just to downgrade.

Authenticated home shows up to 12 **Recently rated** items before the existing
Following/Community feed tabs. `GET /api/v1/users/me/ratings/recent` returns an
`items` envelope with `media`, `score` and `updatedAt`, ordered by rating update
time descending and media ID ascending for ties. It includes the owner's private
ratings without requiring library entries and filters inaccessible/archived items.
It requires authentication, accepts no query parameters, uses personal read rate
limits and `no-store`, and never accepts another account ID. Rating edits move an
item forward; removing a rating removes it from the section. Signed-out home is
unchanged. Loading/retry/empty states are independent from feed state.

Outbound transport uses a fixed HTTPS origin with redirects disabled. One shared
process-wide gate allows one MusicBrainz operation, with no waiting operation queue;
every outbound start, including retry, is at least one second apart. At most one
retry is allowed; 429/503 Retry-After establishes cooldown across requests/clients.
Long cooldowns reject new work rather than sleeping past the operation deadline.
The complete upstream duration is retained internally; only the exposed Retry-After
header is capped at 86400 seconds.
Responses are bounded to 1 MiB, depth 32 and unique JSON properties. Strict string,
UUID, date, artist-credit and metadata bounds reject invalid upstream data with 502.
Busy/disabled/limited/unavailable is 503 (Retry-After when applicable), timeout 504.
Caller cancellation propagates. TMDB uses its own client settings and existing gate.

Public external operations share the existing 20/IP/minute budget, imports share
10/account/minute and provider capabilities share catalog limits. In-process pacing
cannot coordinate multiple instances or other clients sharing the same egress IP;
coordinate aggregate access before such deployment. MusicBrainz documents roughly
one request/second/IP and requires a meaningful maintainer User-Agent.

Apply `20261030164447_AddAlbums` using the normal explicit EF update command.
The migration widens only the media type CHECK constraint. Downgrade refuses when
albums exist, preserving records/history; handle album data explicitly before a
rollback. Without albums, downgrade/reapply preserves existing movies/TV.

[MusicBrainz licensing](https://musicbrainz.org/doc/About/Data_License) distinguishes
core CC0 data from supplementary data; its API documentation distinguishes free
non-commercial service from commercial plans. Review applicable terms before
public/commercial launch. Album covers now use the separate Cover Art Archive service
and rights described above; metadata licensing does not grant artwork rights.
Comments, moderation and Open Library books are implemented. Self-hosted release
readiness remains open; use [current status](docs/STATUS.md), rather than the
original Phase 6 backlog, for remaining work.


## IGDB video games (Phase 6c)

IGDB adds `video_game` through the existing search, preview and authenticated import
routes. Main games, remakes and remasters are separate canonical items, one per
IGDB games ID; platform variants are not separate entities. DLC, expansions,
bundles, ports, mods and editions are excluded in this slice. Existing TMDB/movie/TV
and MusicBrainz/album behavior is preserved; default search remains TMDB.

The adapter is **disabled by default**. No real credentials or live IGDB calls are
needed by the tests. Configure server-side Twitch app credentials through user-secrets
or deployment secret storage when you choose to activate it; do not put real
credentials in tracked files or command history. No Twitch user login is added.
Live search and preview succeeded on 2026-10-30 for The Witcher 3: Wild Hunt (ID 1942)
using supplied credentials in a temporary enabled process. Saved flags remain false;
the process was stopped and no live import was made. This verifies credentials and
read requests, without enabling the provider in the normal runtime configuration.

| Configuration | Contract |
| --- | --- |
| `Providers:Igdb:Enabled` | false |
| `Providers:Igdb:PolicyPath` | Required protected current policy path even when disabled; provision with the local storage example above or reference `prepare` |
| `Providers:Igdb:ClientId` | Required when enabled; 1..256 ASCII alphanumeric characters |
| `Providers:Igdb:ClientSecret` | Required when enabled; same bounds, server secret |
| `Providers:Igdb:TimeoutMilliseconds` | 6000; allowed 500..15000, covers auth, pacing, retries and bodies |

Migration `20261127171719_AddIgdbContentLifecycle` adds lifecycle/control tables.
Follow the reviewed migration process. IGDB metadata and cached covers refresh
from five UTC calendar months and expire at six while preserving user records.
This interval is RateFreak policy. Confirmed game removal and operator termination
use a separately protected policy that must accompany isolated restore; disabling
API access alone does not purge. See the
[IGDB lifecycle runbook](docs/self-hosting.md#igdb-refresh-expiry-and-removal).

Environment names use `Providers__Igdb__...`. Twitch client_credentials requests
send credentials in a form body to a fixed HTTPS token endpoint. The app token
stays in memory, cached for at most 55 minutes and renewed at least 60 seconds before
expiry (short tokens used only for the current request). A 401 invalidates the cache
and allows one fresh-token retry; no refresh-token/user-session flow is involved.
Credentials and token values are absent from public capability/error responses.

- `GET /api/v1/media/external/search?provider=igdb&type=video_game&q=Witcher&page=1`
- `GET /api/v1/media/external/igdb/video_game/1942`
- `POST /api/v1/media/import` with session and CSRF, body
  `{ "provider": "igdb", "externalId": "1942", "mediaType": "video_game" }`

IDs are positive Int32 decimals with leading zeros canonicalized. Namespace is
`game`. Public IGDB pages use slugs rather than API IDs; the optional `externalUrl`
is null until a separate slug-link policy is implemented. Search pages 1..500
contain at most 20 results; input is escaped inside a fixed APICalypse query.
Valid excluded/unknown games return 404 on preview/import; disabled valid requests
return 503; invalid provider/type/IDs return 400 before outbound access. Imports
return 201 once, then 200 without upstream HTTP or catalog overwrites. Existing
transactional duplicate-race handling prevents orphan entries.

Normalized data includes title, optional summary, validated fixed-CDN cover reference,
gameType, optional Unix `firstReleaseTimestamp`, and up to 20 normalized platforms
and genres (id/name). Canonical `releaseDate` stays null because the first-release
timestamp alone does not establish day precision. No upstream scores, arbitrary
URLs or raw provider fields are imported. A missing optional field is allowed;
malformed data returns sanitized 502. Token JSON is bounded 16KiB; game JSON 1MiB,
depth 32, with duplicate properties rejected.

One operation is active per process with no queue. Games sends start at least 250ms
apart, including retries; each operation allows at most two games sends. Token
failures do not retry inside the operation. 429/503 sets a shared complete cooldown;
new calls are rejected throughout it. Only exposed Retry-After seconds are capped
at 86400. Long cooldowns fail promptly; short game failures can retry inside the
same deadline. Caller cancellation propagates; deadline expiry returns 504.
Named auth/game clients disable redirects and redact credential headers. Multi-instance
or shared-credential deployments require coordinated rate limiting.

Apply `20261030212206_AddVideoGames` explicitly with the EF command above. It only
widens the media-type CHECK. Down locks the table and refuses if any games exist;
without games, downgrade/reapply preserves earlier catalog data and follows schema.
Never attempt production rollbacks without a backup and reviewed recovery plan.

Primary references: [IGDB API](https://api-docs.igdb.com/) (current game_type field,
requests, pagination, images and rate limits) and
[Twitch app-token flow](https://dev.twitch.tv/docs/authentication/getting-tokens-oauth/#client-credentials-grant-flow).
Review IGDB/Twitch terms, commercial partnership requirements, metadata/image rights
and attribution before public use. This implementation does not constitute live
activation or public-launch readiness.


## Review comments (Phase 6d)

Flat comments are available on public reviews, with reporting and staff moderation.
Collection discussions and threaded replies are not implemented. In-app notifications are documented below.

| Method | Route | Contract |
| --- | --- | --- |
| GET | `/api/v1/reviews/{reviewId}/comments` | Public paginated comments, oldest first |
| POST | `/api/v1/reviews/{reviewId}/comments` | Session + CSRF; `{ body, isSpoiler? }` -> 201 and Location |
| GET | `/api/v1/comments/{id}` | Public comment detail |
| PATCH | `/api/v1/comments/{id}` | Author + CSRF; replace body/spoiler -> 200 |
| DELETE | `/api/v1/comments/{id}` | Author + CSRF -> 204; missing/non-owned -> 404 |

Bodies are trimmed, then must contain 1–2000 UTF-16 code units of valid plain text.
Only tab, CR and LF controls are allowed; blank text, NUL and unpaired surrogates
are rejected. Text is returned literally; clients must render it as text. Spoiler
flags default to false and must be handled by the frontend. PATCH replaces the
body and flag, preserving comment ID, author, target and creation time; simultaneous
edits use last-write-wins semantics. Duplicate/unknown JSON properties return 400.
POST creates a new comment each time; it has no replay/idempotency key.

Details expose `id`, `reviewId`, `author` (id/handle/displayName), `body`, `isSpoiler`,
`createdAt` and `updatedAt`. Email and account/security fields are never included.
The parent review's author cannot edit or delete another person's comment. No
follow relationship is required. Removing a review cascades all its comments;
removing an account removes its authored comments and the comments on its reviews.

Lists return `{ items, page, pageSize, totalCount }`, with page 1..10000 (default 1)
and pageSize 1..100 (default 20). Order is creation time then UUID. A read snapshot
keeps parent existence, count and page consistent. Existing empty threads return
200; missing reviews/comments return 404. Public comment endpoints use no-store,
including validation, authentication and rate-limit responses. Reads share the
60/IP/minute social budget with follows; writes share 30/account/minute. A 429
includes Retry-After. Other catalog/personal limits remain separate.

`AddReviewComments` adds only the comments table, its body constraint, cascading
review/account foreign keys and paging/author indexes. Apply it with the explicit
EF update command above; startup never migrates the database. Down drops comments
and their data, so back up and review rollback impact first. Transactional writes
and foreign-key handling prevent parent/account deletion races from producing
orphan comments or a failed response read after a successful write.


### Reporting and moderation

Ordinary signed-in accounts may report public reviews/comments. Moderator and Admin
are explicitly assigned Identity roles; Admin can also moderate. Registration never
grants privileges. Staff permissions use current database membership; revoked access
cannot be retained through old cookie role claims. Staff cannot moderate their own
posts or resolve reports against them.

| Method | Route | Access / behavior |
| --- | --- | --- |
| POST | `/api/v1/reviews/{id}/reports` | Signed-in + CSRF; report public review |
| POST | `/api/v1/comments/{id}/reports` | Signed-in + CSRF; report public comment |
| POST | `/api/v1/users/{id}/reports` | Signed-in + CSRF; report another account's visible profile text |
| GET | `/api/v1/moderation/reports` | Staff; `status=open` or `resolved` |
| GET | `/api/v1/moderation/reports/{id}` | Staff; private report and current target |
| POST | `/api/v1/moderation/reports/{id}/resolve` | Staff + CSRF; dismiss or hide |
| GET | `/api/v1/moderation/reviews/{id}` | Staff; inspect even hidden content/version |
| GET | `/api/v1/moderation/comments/{id}` | Staff; inspect even under hidden parent |
| GET | `/api/v1/moderation/profiles/{id}` | Staff; inspect current name/bio and profile version, including hidden text |
| POST | `/api/v1/moderation/reviews/{id}/visibility` | Staff + CSRF; hide/restore |
| POST | `/api/v1/moderation/comments/{id}/visibility` | Staff + CSRF; hide/restore |
| POST | `/api/v1/moderation/profiles/{id}/visibility` | Staff + CSRF; hide/restore profile text |
| GET | `/api/v1/moderation/audit` | Staff; optional `targetType`, `targetId` filters |
| GET | `/api/v1/admin/accounts` | Admin; public account identity and current staff roles |
| PUT | `/api/v1/admin/moderators/{userId}` | Admin + CSRF; grant Moderator |
| DELETE | `/api/v1/admin/moderators/{userId}` | Admin + CSRF; revoke Moderator |
| DELETE | `/api/v1/admin/administrators/{userId}` | Admin + CSRF; revoke Admin, 409 if last Admin |

Reports accept `{reason, details?}`. Reasons: `spam`, `harassment`, `hate`,
`sexual_content`, `violence`, `spoiler`, `other`. Details are trimmed plain text up
to1000 UTF-16 units, required for other; valid Unicode, only tab/CR/LF controls.
First report201, lifetime duplicate from same reporter/target409, self-report400,
missing/hidden target404. Acknowledgements contain only id/status/createdAt. No
public report counts, reporter listings or automatic hiding from report volume.

Resolutions accept `{decision: "dismiss"|"hide", reason, expectedTargetUpdatedAt}`.
Visibility accepts `{hidden: true|false, reason, expectedTargetUpdatedAt}`. Inspect
current target first; stale timestamps or already resolved reports return409.
Deleted targets can only be dismissed with null expectedTargetUpdatedAt. Required
reasons are trimmed1..1000 plain-text UTF-16 units. Successful commands204. Same-state
visibility and role requests are idempotent and produce no extra audit event.
Role requests, including DELETE, carry a JSON `{reason}` body. Unknown/duplicate
JSON properties return400. No HTTP endpoint grants Admin.

The moderation navigation includes **Staff management** at `/moderation/staff`.
Administrators can search by handle/display name, switch between staff-only
(default) and all accounts, and grant/revoke Moderator with confirmation and a
required audit reason. Admin rows offer **Revoke Admin**, with a separate reason
and confirmation; granting Admin remains operator-managed. Each account links to its audit
history. An administrator-access denial on this page does not remove a moderator's
access to reports. Failed or uncertain role changes require reloading current roles.
Admin removal preserves any Moderator membership and registered-user access. The
last Admin cannot be removed; a 409 explains that another Admin must remain.
Self-removal immediately conceals admin-only content. No operation removes baseline
registered-user access or grants Admin over HTTP.

The account-directory API accepts `q` (maximum 100 characters; case-insensitive
literal substring), `staffOnly=true|false` (default true), and the paging options
below. It sorts by handle then account UUID, exposes only `id`, `handle`,
`displayName`, `isAdmin`, and `isModerator`, and rejects unknown/duplicate filters.
The browser uses a fixed page size of 20. Directory reads use the moderation-read
budget and all directory responses are no-store.

Lists use page1..10000/pageSize1..100 (defaults1/20). Reports sort oldest first,
audit newest first, with UUID tie order. Responses/errors use no-store; anonymous401,
nonstaff403. Staff details expose public identity fields only, never email/security
data. Limits per API instance: reporting5/account/hour; moderation reads60/account/min,
writes30/account/min; role changes10/admin/min, no queue,429 Retry-After. These are
separate from existing social budgets; deployment-wide enforcement is separate work.

Hiding a review makes its public detail and entire comment thread404 and removes
it from public lists/counts. Direct comment reads also enforce parent visibility.
Restoring the review leaves individually hidden comments hidden. Authors can edit
or delete their hidden content, but editing never republishes it. Their successful
mutation response may contain their own hidden text; public GET stays404. Hidden
reviews still occupy the author/media uniqueness slot. Ratings remain independent.

Appoint the first Admin explicitly by **existing account UUID** in an operator
shell with normal API database configuration. For example, from the repository:

```bash
dotnet run --project src/RateFreak.Api --no-launch-profile -- --appoint-admin <account-uuid> --reason "Initial administrator appointment"
```

Remove an existing administrator with the supported offline command:

```bash
dotnet run --project src/RateFreak.Api --no-launch-profile -- --revoke-admin <account-uuid> --reason "Administrator access no longer needed"
```

Revocation is serialized with other role changes and account erasure. It refuses
to remove the last Admin, records a real removal as `revoke_admin` attributed to
the operator, and is idempotent on an existing non-Admin account. It preserves
Moderator membership, account data and security stamps; current-role authorization
rejects subsequent Admin requests from existing sessions. Exit 2 also covers
last-administrator refusal. The UI uses the same protections and records the
authenticated account as actor. Ordinary Moderator removal continues through the
existing UI/API.

The command exits without starting HTTP or applying migrations, records an operator
audit event, and is idempotent. Exit0 success,2 invalid/missing account,1 operational
failure. No account is created; credentials/emails never establish privilege. Keep
secrets in normal environment/user-secrets storage; `.env` is not loaded automatically.
Use the same environment/content-root configuration as your normal runtime. Admin
appointments remain operator-managed; Admin removal is also available to current
Admins in Staff management. Automated tests
appoint staff only in disposable databases; local operator appointments are separate.

Reports and audit metadata survive account/content deletion via nullable live
references and pseudonymized UUIDs under [ADR 0017](docs/adr/0017-account-data-lifecycle.md).
No profile/post-body snapshots, emails or handles are copied into these records.
Resolved reports and related events expire after 365 days; standalone events after
365 days. Open reports remain until resolved. Account erasure removes the deleted
reporter's supplied details; retained staff notes may still contain identifiers.
Before public launch, verify operational retention/restore setup and the
[staff-access policy](docs/adr/0019-staff-access-and-operator-attribution.md).
History records app decisions but is not tamper-proof against database
administrators. Operator events identify an offline action; protected named
host/deployment records must identify the person responsible. See the
[staff operations runbook](docs/staff-access-operations.md) for correlation fields,
365-day external-record retention and deployed acceptance. Offline appointment and
revocation commands are locally tested; removal/recovery and their named-operator
records still require verification in the actual deployment before launch.

`AddModeration` is additive and defaults existing content to visible. Its downgrade
locks the affected tables and refuses if hidden content, reports or audit history
exist, preventing accidental republication/history loss. Restoration leaves audit
history, so it does not make rollback eligible. Prefer forward migration fixes and
backups; do not delete history merely to bypass the guard. Coarse database transaction
locking serializes moderation/reporting and review/comment writes; assess throughput
before large deployment. Staff moderation has a frontend; account suspensions,
appeals remain deferred. In-app notifications are documented below.

### Public profiles and editing

| Method | Route | Access / behavior |
| --- | --- | --- |
| GET | `/api/v1/users/{userId}` | Public profile by UUID |
| GET | `/api/v1/users/by-handle/{handle}` | Public profile by case-insensitive handle |
| PATCH | `/api/v1/users/me` | Signed-in owner + CSRF; partial display name/bio edit |

Public profiles contain **only** `id`, `handle`, `displayName`, `bio`, `createdAt`,
and `profileTextHidden`. Hidden text returns the handle as `displayName` and null
`bio`, including when the owner views their public profile. Review/comment authors,
follow lists, collection owners and staff identity summaries use the same fallback.
Email, security fields, roles, private library data, unshared ratings and provider mappings remain
private. Missing users404; malformed handles400. Handles remain fixed and retain
their registered casing. No public all-user directory or private-profile switch. Existing
follower/following routes remain separate. Public author-post lists are not added.

PATCH accepts only `{displayName?, bio?}`. Omitted fields are preserved; supply at
least one. Explicit `bio:null` or trimmed blank bio clears it. Display name must be
nonnull, trimmed1..80 UTF-16 units, valid Unicode without controls. Bio accepts at
most500 trimmed UTF-16 units, valid Unicode, only tab/CR/LF controls. Return literal
text and escape it in the UI. Unknown/duplicate properties, wrong types and invalid
values400. Handles, email, passwords and roles cannot be changed here. Successful
PATCH200 returns the private owner `AccountProfile`, including email and bio.
Registration, local/external login/onboarding and existing GET `/users/me` consistently
include `bio` (null until edited) and `profileTextHidden` (false until moderated),
preserving existing owner fields and the owner's current hidden text.

All profile responses/errors are no-store, including matched case/trailing-slash
variants. Public reads share profile-read60/IP/min; edits10/account/min. Budgets are
independent of social/catalog limits;429 Retry-After, no queue, per API instance.
Unauthenticated edits401; invalid/missing CSRF400. Caller identity comes from the
session, never the request body. There is no edit-by-target-ID operation.

Actual text changes update supplied fields, UpdatedAt and a dedicated profile
version under a user-row lock; no-op edits do not advance the profile version.
Disjoint concurrent edits
preserve both; same-field edits are last-write-wins. Profile edits leave credentials,
Identity stamps, role/login mappings and sessions unchanged. Existing authentication
middleware can independently renew session cookies. EF concurrency checks prevent
stale Identity full-row writes from reverting profile edits; logout locks/reloads
current account state before revocation. Review/comment/follow author DTOs reflect
updated display names through their existing joins.

`AddUserBios` adds one nullable bounded users.bio column and a CHECK. Downgrade locks
the table and refuses while any bio exists, preventing silent text loss. Prefer
forward fixes; review backup/data policy before intentional rollback. No avatar
uploads, handle/email changes or public-library view is added.

Profile pages offer reporting for another account's visible profile text. Reports
use the existing queue, reasons, reporting budget and lifetime reporter/target
duplicate rule. Moderators/Admins can inspect current name/bio, hide/restore both
fields with a reason, or hide and resolve/dismiss reports. Staff cannot decide
their own profile. Hidden text cannot be reported again while hidden. The profile
and account remain usable; this does not suspend the account or change its handle.
Owners can edit hidden text, but only staff restoration publishes it. Visibility
and resolution requests must include the current dedicated profile timestamp;
stale decisions409, and unrelated sign-in/security updates do not change that version.

`20261110014234_AddProfileModeration` adds default-visible state, profile versions
and a nullable profile-report reference. Apply the reviewed migration before
starting this API version. Down refuses hidden profiles, profile reports or profile
audit history. Account deletion nulls live references and pseudonymizes profile
targets under the existing erasure/replay and retention workflow. No historical
profile-text snapshots or private-account inspection are added. See
[ADR 0018](docs/adr/0018-profile-text-moderation.md) and the
[account operations runbook](docs/account-data-operations.md).


## Saved-code password recovery (2026-11-06)

Local accounts intentionally do not require email verification or email delivery.
This approved policy supersedes historical verification/recovery requirements
above; see [ADR 0014](docs/adr/0014-account-recovery.md). Email is not ownership proof.

- Local registration returns the existing profile fields plus `recoveryCode`.
  Save the code before continuing to login. Registration still does not sign in.
- `GET /api/v1/auth/recovery-status` (authenticated) returns `hasPassword` and
  `hasRecoveryCode`, without any secret.
- `POST /api/v1/auth/recovery-code` (authenticated + CSRF) accepts `{password}`
  and returns `{recoveryCode}`. It creates/replaces the code after password and
  current-session confirmation. Existing users enroll here through `/account`.
- `POST /api/v1/auth/reset-password` (CSRF) accepts `{handle,recoveryCode,password}`
  and returns a replacement `{recoveryCode}` after an atomic password reset and
  all-device session revocation. The browser form is `/reset-password`.

Only the issuing response shows a code. Store it privately in a password manager
or offline. Consumed/replaced codes stop working. If a reset response is lost,
try the new password; after login, generate a new code in settings. No automatic
retry, email reset, admin override or local-password creation for external-only
accounts is provided. Lost password plus lost code requires a previously linked
provider; otherwise recovery is impossible. Google/GitHub browser sign-in and
explicit account linking are implemented; live activation still requires operator
credentials and exact frontend callback registration.

Apply the additive `AddAccountRecovery` migration using the existing reviewed
migration process; the API does not migrate at startup. It adds recovery state and
credential-free security events, leaving existing users unenrolled. Do not use
production rollback without a reviewed recovery plan. Production hardening and
retention/deletion/export policy remain release gates.


## First-run administrator setup

Apply the additive `AddInstallationSetup` migration before starting the new API,
using the existing reviewed migration process. API startup still does not migrate.
For a fresh installation, generate its deployment secret locally:

```bash
openssl rand -hex 32
```

Store that 64-character value in the API's `Installation:SetupSecret` setting
(`Installation__SetupSecret` in its deployment secret store). For local development:

```bash
dotnet user-secrets set 'Installation:SetupSecret' 'YOUR_64_HEX_SECRET' --project src/RateFreak.Api
```

Keep it private. Do not place it in `NEXT_PUBLIC_`, Next configuration, a URL, source
control or the account password field. The API does not automatically load `.env`.
The example file documents the environment-variable name; export it to the API
process or use user-secrets/your deployment secret manager.

Open the frontend. Before any account exists, the app redirects to `/setup` and
shows **Create administrator**. Enter the deployment secret and account details,
save the recovery code, then log in. This creates exactly one initial Admin.
Subsequent **Create account** registrations are ordinary users. Missing or malformed
secret configuration blocks a pending installation rather than opening registration.

`GET /api/v1/setup/status` returns `{required,configured}`. `POST /api/v1/setup`
accepts `{setupSecret,email,password,handle,displayName}` with CSRF (and proxy
Origin protection), returning the local-registration profile plus recoveryCode.
Before completion, only these setup routes, CSRF and health checks are available;
other API calls return 503. After completion, setup submissions return 409 and
`/setup` redirects home. Completion persists across restarts, replica changes,
secret removal and first-admin deletion/demotion. Remove the deployment secret from
runtime configuration after setup if desired; this cannot reopen setup.

Existing-account databases migrate to initialized state without promoting or
changing any user. An existing installation with no Admin uses the offline
`--appoint-admin <existing-account-uuid> --reason ...` command documented above.
Never clear the installation marker to add an admin. Missing marker/table or
unreachable database fails closed and needs operator repair, not a setup reset.
If setup succeeded but its response was lost, log in using the submitted account
details and generate a recovery code in account settings. There are no reset emails
or admin password overrides. See [ADR 0015](docs/adr/0015-installation-setup.md).

## Open Library books and shared provider caching

Open Library adds `book` through the existing search, preview and authenticated,
CSRF-protected import routes:

- `GET /api/v1/media/external/search?provider=openlibrary&type=book&q=Fantastic%20Mr%20Fox&page=1`
- `GET /api/v1/media/external/openlibrary/book/OL45804W`
- `POST /api/v1/media/import` with `{ "provider": "openlibrary", "externalId": "OL45804W", "mediaType": "book" }`

One catalog entry represents an Open Library **work**, so editions share ratings,
reviews and list memberships. ISBNs and edition IDs are not import identities.
Imports retain the normalized title, available description/author data, optional
first publication year, positive CoverID and source identity in PostgreSQL.
Years are not fabricated into exact release dates. A work may omit a year even
when an edition/search result has one. Optional author lookup failures preserve
the work with author IDs and unavailable names. Catalog reads and repeated imports
use the instance database, including when a provider is disabled/unavailable.

| API configuration | Default / contract |
| --- | --- |
| `Providers:OpenLibrary:Enabled` | `false`; optional operator activation |
| `Providers:OpenLibrary:Contact` | Required monitored contact email when enabled; included in identifying User-Agent; maximum 256 header-safe ASCII characters |
| `Providers:OpenLibrary:TimeoutMilliseconds` | `10000`; allowed 2000–15000, including pacing/body time |

No API key is required. The adapter serializes actual metadata/author requests at
one/second per API process, requests explicit search fields and 20-result pages,
and never bulk-crawls the API. Author enrichment batches at most 20 identities;
metadata arrays and JSON responses are bounded. Shared-egress/multiple replicas
still need aggregate request coordination. Follow [application registration and
usage guidance](https://openlibrary.org/developers/api); use their downloadable
dumps for bulk ingestion. Contact information is operational configuration,
not a shared project credential.

All providers (TMDB, MusicBrainz, IGDB and Open Library) now share bounded
server-side metadata caching: successful searches for five minutes and details
for one hour, up to 16 MiB/2048 retained entries and 64 distinct in-flight
requests. Identical requests coalesce across viewers; provider/type/query/page/ID
keys stay separate. Disabled adapters and invalid inputs are checked before cache
hits. Errors and missing details are not retained. Individual caller cancellation
does not cancel other interested viewers; abandoned shared work is cancelled and
has a 20-second ceiling. The metadata cache resets with the API process; persisted
catalog items remain in PostgreSQL. React Query also keeps its existing browser
JSON cache/session isolation.

Open Library covers use direct validated `covers.openlibrary.org` image URLs;
viewing them contacts the provider from the browser, with no referrer. They bypass
the proxy and Next.js optimizer. IGDB and TMDB images use separate managed caches
with five-month refresh, six-month hard expiry and `no-store` delivery through
`/igdb-covers/<imageid>.jpg` and `/tmdb-posters/<filename>`. IGDB metadata follows
the same calendar lifecycle; this interval is our policy. See the
[IGDB removal/restore runbook](docs/self-hosting.md#igdb-refresh-expiry-and-removal). Protected uploads remain locally stored,
access-checked and `no-store`. See [cache/storage operations](docs/self-hosting.md#provider-configuration-and-image-cache),
[verification and limits](docs/books-and-provider-cache-verification.md), and
[Open Library rights guidance](docs/provider-terms-review.md#open-library-follow-up-2026-11-17).

Migration `20261118034056_AddBooks` widens the type constraint and seeds Books.
An existing public Books name or occupied seed ID refuses upgrade with an
actionable error rather than repurposing user data. Downgrade refuses while book
rows, category references/aliases or category edits exist. Review/apply explicitly
using the existing migration procedures. It was applied to the project’s local
persistent database on 2026-11-17 after explicit authorization, backup and
data-preservation checks; other installations still require their own migration.


## In-app notifications

The private `/notifications` inbox covers new followers and comments by others on
your reviews. It includes unread badges, 60-second foreground refresh, read/unread,
mark-all-read, individual deletion and confirmed clear-inbox. Clearing includes
hidden entries; later notifications remain. Source comments/follows stay intact.
Current visibility governs entries and counts; names use public profile fallbacks.

The authenticated API exposes GET `/api/v1/notifications` (page/pageSize) and
`/api/v1/notifications/unread-count`, PUT/DELETE `/notifications/{id}/read`, POST
`/notifications/read-all`, and DELETE `/notifications/{id}` or `/notifications`
(all paths use `/api/v1`). Writes require CSRF and an absent body or `{}`; other
payloads are rejected. Responses are no-store. See the complete
[contract and verification](docs/notifications-verification.md).

Apply `20261118195946_AddNotifications` explicitly using the normal backup and
migration workflow before running the matching release. Existing events are not
backfilled. Notifications have no fixed expiry, are included in exports when
currently accessible, and are removed by source/account deletion or inbox actions.
Inbox clearing does not create restore-proof erasure records; the existing backup
lifecycle applies. See [account operations](docs/account-data-operations.md).


## Home feeds and rating sharing

Signed-in Home shows **Following** (the default) and **Community** activity tabs.
Following contains current followees' public opinions; Community covers this
instance, including your own activity. Signed-out visitors keep the introduction.
Media filters cover Movies, Television, Music, Games, Books and Custom. Lists use
20-entry cursor pages with an explicit Load more control, newest first. Tab,
filter and cursor are linkable; Back or a fresh link resumes the requested slice.

GET `/api/v1/feed` requires a session. Accepted parameters are `tab` (`following`
or `community`, default `following`), optional `type` (`movie`, `tv_show`, `album`,
`video_game`, `book`, `custom`) and an opaque `cursor` from the prior response.
Unknown/repeated parameters, unsupported values and invalid/oversized/mismatched
cursors return 400. The response is `{ items, nextCursor, hasFollowees }`; each
entry contains `author`, catalog `media`, a nullable explicitly shared `score`, a
nullable `review` (`id`, `excerpt`, `isSpoiler`) and `publishedAt`. Excerpts are
bounded to 280 Unicode scalar values, and spoilers remain concealed until
revealed. Use the existing review destination for full text, reporting and comments.
The read uses the social-read rate budget (429 with Retry-After) and no-store.

**Ratings stay private unless explicitly shared.** All existing ratings migrate
to private. The item rating form's Share this rating checkbox controls individual
attribution. A public review never exposes its author's private score. Public
count/average semantics are unchanged by sharing. Own rating reads and private
account exports include `isShared` and nullable `sharedAt`.

PUT `/api/v1/media/{mediaId}/rating` accepts optional `isShared`: true opts in,
false unshares, and omission preserves an existing rating's sharing state or
creates a new private rating. Score-only clients remain compatible. The browser
sends a sharing change only after an explicit checkbox edit, so an ordinary score
save cannot overwrite a newer sharing choice in another tab. Only publicly
available items may be explicitly shared. Removing a rating clears its form's
opt-in before recreation.

One feed entry combines an author's current eligible review and shared rating
for an item. Publication uses review creation or rating-sharing time, whichever
is later; routine edits do not bump it. Unsharing/removal/moderation affects the
next read, and local mutations reset cached feeds. Private, archived or moderated
items/categories never appear, even to owners/staff. Feed responses are current
state rather than permanent activity logs. No library tracking events, feed
polling, collection discussions or new notification kinds are added.

The navigation notification link is a bell with an upper-right unread-count
badge: hidden at zero/unavailable, exact from 1–99 and `99+` above 99. Its accessible
label retains the exact count. Desktop/mobile navigation share the existing one
count poller; the inbox behavior is unchanged.

Migration `20261119013555_AddRatingSharingAndFeedIndexes` is additive and tested
on disposable databases. It was applied to the persistent local database on
2026-11-18 after explicit authorization, validated private backup/restore and an
isolated upgrade rehearsal. All original application data was preserved and
existing ratings remain private. Other installations require their own reviewed
upgrade. See [feed verification and limitations](docs/home-feeds-verification.md).

## Profile avatars

Account → Profile supports custom static JPEG/PNG/WebP images up to 5 MiB,
replacement/removal and a default person icon. The server corrects orientation,
center-crops to a square and stores a WebP no larger than 512 pixels per side.
Avatars appear with public identities and follow profile moderation. No social
links or external image-hosting service are added.

Configure the existing `Artwork__Enabled` and `Artwork__RootPath` settings. Avatar
files live in a dedicated `avatars/` subdirectory of that root, separate from
existing catalog files, with checked API access rather than static serving. Apply
`20261119165037_AddProfileAvatars` through the reviewed migration process first.
See [storage/recovery](docs/self-hosting.md#profile-avatar-storage) and
[verification](docs/profile-avatars-verification.md).

PUT `/api/v1/users/me/avatar` accepts multipart `expectedRevision` (initially 0)
and one `file`; DELETE accepts JSON `{ "expectedRevision": 0 }`. Both require
CSRF and `X-RateFreak-Account-Id` matching the signed-in account, preventing a stale
editor from writing through a different account's cookie. Responses are
`{ avatarUrl, revision }`; stale revision/account mismatches return 409. The
current account DTO also supplies `avatarUrl` and `avatarRevision`. Public identity
DTOs expose nullable `avatarUrl`, omitted in effect as null for hidden profiles.
Owner images use `/api/v1/users/me/avatar/{assetId}`; public images use
`/api/v1/users/{userId}/avatar/{assetId}`. Staff inspection uses checked profile
report or direct-hide scope. Old asset URLs stop serving after replacement/removal;
application caching is disabled, but downloaded copies cannot be revoked.
