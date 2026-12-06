# Hosted read-only demo

## Direction

Updated 2026-12-06 at the user's request: the hosted demo shows only the seeded
fictional dataset. Visitors do not sign in, register, receive temporary identities
or change data. Temporary sessions, per-visitor overlays, expiry/revocation,
visitor cleanup and quotas are no longer part of this demo. Keep the existing
additive migrations intact; unused visitor metadata does not require a migration.

The purpose is to let people browse RateFreak before choosing to self-host it.
Keep normal installations unchanged. Work on `demo/hosted-demo`; do not deploy,
provision hosting, change DNS or seed/reset existing application databases.
Leave the existing app stopped. Verification uses disposable test databases.

## Behavior

- Show an accessible, persistent notice above the shared header:
  “This read-only demo shows sample content and a selection of RateFreak’s
  features. To explore the full app, host your own instance.” Link the final
  phrase to the repository's self-hosting guide.
- Browse the seeded catalog, search/filter/pagination, title details, aggregate
  ratings, public reviews/discussions, fictional profiles and public collections.
  Every projection/count must exclude unclassified data, including records
  accidentally added by an operator or retained from earlier work.
- Reject all API mutations, local and external authentication, OAuth callbacks,
  registration/recovery/account management, uploads, imports, administration,
  moderation and setup writes. Unknown future API routes stay closed by default.
- Treat every demo request as anonymous, regardless of supplied authentication
  cookies. Never create a visitor account or renew/issue an authentication cookie.
- Hide account entry links, personal actions, provider discovery/import and other
  unsupported controls. Direct visits to account/private/editor routes explain
  the read-only demo and offer catalog browsing/self-hosting; do not mount forms.
- Keep normal request limits, trusted ingress checks, HTTPS/Secure cookie settings
  and normal-mode authentication unchanged. No frontend flag grants API access.
- Use only the six bundled original SVG sample assets. External providers remain
  disabled, including background calls. Feed/follow/notification features may
  remain unavailable; do not imply every feature is demonstrated.

## Data and operations

Reuse the explicit dedicated-instance marker and guarded operator commands in
[hosted-demo-operations.md](../hosted-demo-operations.md). Startup requires a
matching marked, seeded database and current schema. Seeding is transactional,
versioned and repeatable, never a startup side effect. There is no HTTP reset/seed
endpoint. Fixture content is immutable and fixture accounts cannot sign in.

Version 1 contains 30 original fictional titles (five each movie, TV show, album,
song, video game, book), seven fictional profiles, ratings/reviews/comments and
six collections. Text and code-authored geometric SVGs are MIT-licensed with this
repository; no real user data or provider metadata/artwork is included.

Public HTTP reads must apply fixture membership before pagination, aggregates or
resource lookup. Curated account membership controls profiles and authored content;
curated media membership controls catalog/dependent content. Seeded categories only.
No generic multi-tenancy or temporary-account system is needed.

## Implementation and proof

- [x] Server-controlled demo mode (off by default), capabilities, route inventory,
  provider-startup denial and normal-mode regression tests.
- [x] Dedicated database marker, additive metadata migrations, guarded initialize /
  seed commands, immutable versioned fixtures and bundled artwork.
- [x] Open explicit fixture-only read APIs and reject authentication/mutations.
- [x] Add header notice, read-only navigation/direct-route handling and local art.
- [x] Verify real PostgreSQL HTTP reads/counts with unclassified contamination,
  direct forbidden requests/cookies, normal-mode behavior and frontend flows.
- [ ] With separate hosting authorization, prepare HTTPS production deployment and
  verify ingress, manifest/worker, installation and physical mobile devices.

Prior commits: `787bd5d` added capability restrictions; `1abac64` added metadata,
operator tooling and fixtures. The latter passed the solution build and all 866
backend tests (62 unit, 235 provider-contract, 569 integration), model consistency
and six SVG checks. Existing databases were untouched and no app was started.
The abandoned temporary-session work consisted only of uncommitted tests/a plan;
it was removed when the user changed direction, before implementation.

HTTPS/PWA hosting still needs a dedicated origin/database/keys/secrets, production
build, TLS/ingress/cookie validation and physical iPhone/iPad/Android testing.
Preserve the pending acceptance items in [pwa-foundation.md](pwa-foundation.md).
The demo deliberately does not verify OAuth or authenticated product workflows.

## Read-only implementation verification (2026-12-06)

The revised read-only browser is implemented. The temporary-session plan/test
stubs were removed, and no session provisioning code was added. All unclassified
records remain concealed even when a caller supplies a protected Identity ticket.
Fixture-only EF reads use a separate cached model; ordinary and maintenance SQL
retain their previous behavior, including downgrade/reapply tests.

- `dotnet build RateFreak.sln --no-restore`: zero warnings/errors.
- `dotnet test RateFreak.sln --no-build --no-restore`: 867 passed (62 unit,
  235 provider-contract, 570 integration), including 38 focused demo cases.
- `dotnet ef migrations has-pending-model-changes` with nonconnecting synthetic
  configuration: no model changes; existing migrations were not rewritten.
- `pnpm --dir web exec vitest run`: 1,250 passed across 138 files. The unrestricted
  run is authoritative: secure artwork-file checks fail under the sandbox.
- `pnpm --dir web lint`, `pnpm --dir web exec tsc --noEmit` and
  `pnpm --dir web exec next build`: passed. The standard `pnpm build` prebuild
  wrapper still rejects the pre-existing prepared build identity/VERSION mismatch;
  no identity artifact was modified to work around it.
- A temporary production frontend and cached Chromium test container passed 16
  presentation checks across light/dark, 320px/1440px and home/catalog/login/register.
  Notice ordering, no account links/forms, visible bundled artwork and no horizontal
  overflow were checked. API responses were simulated for this browser pass; the
  separate PostgreSQL HTTP tests establish server behavior. Browser artifacts are
  temporary, not release/device acceptance evidence.
- Separate spec and standards reviews found no blocking issues. The mobile bar
  now distributes four demo controls evenly; exact artwork paths use a literal
  allowlist. The design detector reported no findings.

All verification servers/containers were stopped. Existing application databases
were not migrated, seeded or reset. No hosting or deployment was performed.
