# Hosted demo with temporary visitor sessions

Status: capabilities, dedicated-instance metadata and guarded sample seed tooling implemented; visitor sessions and hosting pending.
Date: 2026-12-06.
Working branch: `demo/hosted-demo`, created from `main` at `e8bd039`.

## Purpose and agreed direction

Give prospective users a populated, realistic RateFreak instance they can explore
before installing the product. Visitors can browse without signing in, then choose
**Try as demo user** to receive a temporary identity without registration, an email
address or a shared password. Different visitors must not overwrite each other's
activity. Host the current application over HTTPS so the same instance can support
real-device PWA acceptance testing.

The user chose temporary visitor sessions over a shared account and requested a
separate branch and a written plan for implementation in a later session. Keep
`main` unchanged. A Git branch shares the current checkout; it is not a separate
runtime or database. Use a worktree later if both versions need to run side by side.

The detailed defaults below are implementation proposals, not additional user
requirements. Review them at the start of implementation and record any changes.
No publishing, DNS changes, cloud spending or account provisioning is authorized
by this document alone.

## Visitor experience

1. Open the demo and see a populated catalog and clearly fictional community
   activity. A persistent, compact notice identifies the demo and explains that
   visitor changes are temporary. It must remain visible in mobile/installed mode,
   independently of the footer, which is hidden on phones.
2. Choose **Try as demo user**. Provision an ordinary temporary visitor account and
   a small starter library, ratings and collections. Sign in through the existing
   cookie/session flow and return to a validated local destination.
3. Explore tracking, half-star ratings, review editing/recovery, collections,
   history and sample community activity. The interface uses real API behavior.
4. Save changes in this visitor's sandbox. Other visitors cannot read, change or
   remove them. Sample community content remains protected.
5. Log out, choose a deliberate **Start fresh** action, or reach session expiry.
   Explain that the temporary identity cannot be recovered; offer a new session.
   Never automatically provision accounts on page loads or silently replay writes.

Registration pages and normal sign-in prompts become demo entry explanations.
Direct registration requests must also be rejected by the API. Feature restrictions
must explain that the action is unavailable in the demo rather than looking broken.
Installation is still available in More on mobile and in the desktop footer.

## Approach and alternatives

- **Shared account:** simple, but simultaneous visitors overwrite each other's
  reviews/ratings and inherit prior visitors' state. Rejected by the chosen direction.
- **Temporary identity using existing authentication:** chosen direction. Reuses
  authorization, the session provider and real write APIs; requires explicit expiry,
  cleanup and protection against cross-visitor exposure through public features.
- **Entire cloned deployment/database per visitor:** stronger infrastructure
  isolation but excessive cost and orchestration for the first demo. Out of scope.

Use one dedicated demo deployment and database, with shared immutable fixture
content and visitor-owned overlays. This is a demo-specific audience policy, not a
promise that existing owner-only write checks already isolate all public reads.

## Session lifecycle

Proposed default: a two-hour absolute lifetime with no sliding renewal. Keep the
lifetime configurable and show its temporary nature without a countdown on every
screen. A cleanup job should remove expired visitor data within 15 minutes of
expiry during healthy operation. These are proposed operational defaults.

- Add persistent demo-session metadata linking an account to creation/expiry and
  revocation state. Use server-generated IDs and synthetic internal identities;
  never ask for a real email or send mail. Fixture users cannot sign in.
- Create sessions through an explicit CSRF-protected POST, provision starter data
  transactionally, and issue the existing secure authentication cookie. Do not
  expose a password, recovery code or bearer credential in JSON or localStorage.
- Reuse the existing verified temporary session on repeated entry requests without
  extending its original expiry. Prevent concurrent entry requests from creating
  orphan identities; roll back incomplete provisioning.
- Validate demo expiry/revocation on every authenticated request, including ordinary
  read/write endpoints. Cookie expiry alone and a background cleanup job are
  insufficient. Do not change the normal application's eight-hour cookie lifetime
  globally merely to implement the demo lifetime.
- Logout revokes the temporary session immediately. Start fresh also revokes the
  old identity before creating a new one. All tabs sharing that browser cookie
  share the same visitor identity and existing session-sync behavior.
- Reuse the current identity transition pipeline so private query caches, CSRF
  state and account-scoped review drafts are cleared on confirmed transitions.
  Expired/anonymous sessions must not recover another visitor's draft.
- Cleanup must be bounded, retryable and idempotent, delete only demo-owned rows,
  handle dependent records, and leave fixtures and active sessions intact. Revoked
  or expired sessions remain unusable even when cleanup is delayed or fails.
- Inspect existing account erasure/journal obligations before choosing deletion
  mechanics. Do not bypass production retention/erasure protections by calling
  an account-deletion path with fabricated acknowledgments. Document which
  guarantees apply to disposable synthetic demo data and why.

## Isolation and protected content

The audience rule for demo reads is: curated fixtures plus the current visitor's
own permitted data. Anonymous visitors see curated fixtures only. Another visitor's
UUID or public-looking URL must not bypass that rule.

Enforce this consistently for title reviews/aggregates, comments/discussions,
profiles, collections/entries, feeds, follows, notifications, search, pagination,
counts, recent ratings and history. Do not publish visitor-entered text into a
shared public feed. Reuse existing authorization and concealment conventions;
inaccessible resources must not disclose their existence through counts or errors.
Write permission always comes from the authenticated account, never a submitted
account ID alone. Protect fixture accounts and sample content from edits/deletion.

Inventory every relevant read/write path before implementing the audience policy.
Centralize the demo audience rules where practical; do not rely on hiding buttons
or adding a claim without checking persisted session state. Avoid a generic
multi-tenant rewrite. If a feature cannot be isolated within the intended first
slice, explicitly disable that feature in demo mode at both API and UI, record the
limitation, and do not claim it is available.

## Demo capability boundary

Demo mode must be explicit, server-controlled and off by default. Normal instances
must preserve their current behavior. Expose a small public capability response so
the UI can present entry actions and restrictions; the API independently enforces
those restrictions. A mismatched frontend flag must never enable a forbidden API.

Allow browsing curated content, entering/leaving a temporary session, and the
visitor-owned product interactions listed above once isolated.

In demo mode reject normal local registration/login, external registration/login
and callback completion, account linking/unlinking, password reset/recovery-code
operations, account deletion/export grants, privilege changes, moderation/admin
writes, instance setup mutations after provisioning, and global catalog/category
or provider import/refresh writes from visitors. Inventory actual routes rather
than treating this list as exhaustive. Keep public account management UI read-only
or replace it with a clear demo explanation and Start fresh.

Disable user uploads and external metadata provider calls in the first version.
Use bundled sample assets, not arbitrary remote URLs. This keeps the public demo
predictable without production provider credentials, storage abuse or surprise
third-party traffic. Existing features that depend on providers should explain
that limitation. Provider-enabled demonstrations can be considered separately.

Keep CSRF, rate limits, trusted ingress checks, secure cookie behavior and existing
access controls intact. Apply explicit provisioning limits, maximum active sessions,
per-visitor data quotas and request/body limits before public exposure. Set concrete
capacity values after the host is chosen and test both rejection and retry UX.
Never make a public reset/seed endpoint or leave bootstrap credentials in the UI.

## Sample dataset and reset strategy

Proposed initial fixture target: 25–40 titles across the six supported media types,
6–8 fictional community profiles, varied ratings/reviews and 4–6 populated sample
collections. Include enough library dates/statuses and review lengths/spoiler states
to exercise history, filters, pagination and mobile layouts.

Use original fictional titles, bios, reviews and generated/code-authored sample
artwork with documented redistribution rights. Do not copy real users, private
instance data or provider artwork/metadata without separately resolving its terms.
Give the demo an explicit sample-content attribution where appropriate.

Create a versioned, deterministic, repeatable seed command. It must require demo
mode and a dedicated demo-database marker; refuse ordinary databases. Seeding is
an explicit operator action, not a normal application-startup side effect. Seed
IDs remain stable, no duplicate rows appear on repeat execution, and fixture
accounts never receive public reusable credentials.

Provision a small starter activity set for each visitor through the application's
validated domain paths. Avoid cloning the entire catalog per session. Fixture
refreshes and expired-visitor cleanup are separate operations: do not periodically
wipe the whole database while active visitors are using it. A complete reset is
an operator-only maintenance action, guarded against the wrong database and
coordinated with session revocation.

## HTTPS deployment and PWA acceptance

Use a dedicated demo hostname, PostgreSQL database, storage volumes, Data Protection
keys and ingress/proxy secrets. Build the demo branch itself, not an older released
image that lacks these changes. Keep deployment inputs/credentials outside Git.
Confirm host/resource costs, hostname and deployment target before provisioning.

Reuse `deploy/self-host/Caddyfile` and the reference self-host topology where
supported. Set the real public root HTTPS origin; point DNS at the selected host,
make ports 80/443 reachable and persist Caddy certificate state. Keep API/database
ports private. Production needs the configured ingress trust chain; the local
`.env.local` development loopback proxy configuration is not a production setup.
Use a production frontend build: the service worker intentionally registers only
in production. Keep normal production Secure cookie and TLS checks enabled.

Verify HTTP→HTTPS behavior, certificate trust/renewal configuration, authenticated
cookie behavior, forged ingress-header rejection, public API restrictions,
manifest/icon/worker delivery and origin/scope consistency. Exercise cross-tab
expiry, failed requests and cleanup under the public entry path.

On physical iPhone/iPad and Android test installation/standalone launch, safe
areas/keyboards, back gestures/deep links, slow/offline recovery, deliberate updates
with unsaved reviews, touch ratings and screen readers. Preserve the remaining
acceptance checklist in `docs/specs/pwa-foundation.md`; emulation is not physical
acceptance. Real OAuth returns remain unverified by this demo because OAuth is
intentionally disabled here; verify those later in a separate suitable environment.

## Repository starting points

Paths below were inspected at the base commit; confirm them before editing.

- `src/RateFreak.Api/Program.cs`: endpoint/security registration and explicit
  maintenance-command dispatch.
- `src/RateFreak.Api/Endpoints/AccountEndpoints.cs`, `AccountRecoveryEndpoints.cs`,
  `ExternalAccountEndpoints.cs`, `AccountDataEndpoints.cs`, `InstallationEndpoints.cs`:
  entry points that demo capabilities must constrain.
- `src/RateFreak.Api/Security/ApiSecurity.cs`: cookie, CSRF and security-stamp behavior.
- `src/RateFreak.Infrastructure/Authentication/AccountUser.cs`, `AccountService.cs`,
  `AccountErasure.cs`, `AccountDataMaintenance.cs`: identity/lifecycle integration.
- `src/RateFreak.Infrastructure/Persistence/RateFreakDbContext.cs`: schema/migrations.
- `src/RateFreak.Infrastructure/PersonalMedia/`, `Social/`, and collection/profile
  services: ownership, demo audience filtering and seeded activity.
- `web/features/auth/`, especially `components/auth-navigation.tsx`, entry screens,
  `components/session-provider.tsx` and `session/transition.ts`: demo entry and transitions.
- `web/components/layout/`, `web/features/pwa/`, `web/shared/storage/review-drafts.ts`:
  notice placement, install help and account-scoped draft cleanup.
- `tests/RateFreak.IntegrationTests/AccountTests.cs`, `AccountRecoveryTests.cs`,
  `ExternalPolicyTests.cs`, `DeletedAccountWriteTests.cs`, and existing personal/social
  API tests: behavioral test patterns. Do not reuse ordinary fixture auth helpers
  as evidence that production demo cookies or expiry work.
- `deploy/self-host/`, `docs/self-hosting.md`: hosted HTTPS/ingress setup.

## Implementation sequence and proof

Work in the dedicated branch. Use failing behavioral tests before changing security
or lifecycle behavior. Keep each slice reviewable; do not deploy before the isolation
and cleanup tests pass.

- [x] 1. Inventory all affected routes/queries and existing erasure constraints.
  Define demo options/capabilities, dedicated-instance guards, response contracts,
  expiry metadata and schema. Test demo-off behavior and direct API denial of
  restricted routes, including external-auth completion and setup/admin mutations.
- [x] 2. Add guarded, versioned seed tooling and immutable fixtures. Test repeat
  seeding, ordinary-database refusal, fixture protection and transaction rollback.
- [ ] 3. Add temporary-session provisioning via explicit CSRF-protected entry,
  starter activity and normal cookies. Test concurrent/repeated entry, forgery,
  expiry independent of cleanup, logout/revocation and provisioning failures.
- [ ] 4. Enforce the audience policy and visitor ownership across all exposed
  product surfaces. Two real authenticated visitor cookie jars must fail cross-read
  and cross-write attempts, including guessed IDs, aggregate/count leakage, feeds,
  profiles, comments, collections and notifications. Verify fixtures are unaffected.
- [ ] 5. Add demo UI capabilities, notice, entry/expiry/Start fresh flows and account
  restrictions. Test direct routes, anonymous browse, mobile More/installation,
  inaccessible actions, cross-tab session changes, query/draft cleanup and safe
  return URLs. Buttons must not conceal missing server enforcement.
- [ ] 6. Add operator cleanup/reset commands and scheduling. Test expired-only
  cleanup, retained active sessions/fixtures, dependent records, retry/failure,
  bounded batches and wrong-environment refusal. Exercise quotas and rate limits.
- [ ] 7. Run focused API/frontend tests, relevant full suites, lint, typecheck and
  production build. Run end-to-end tests with real API/database and independent
  visitors; mocks alone do not prove isolation. Review configuration defaults and
  restricted endpoints before any public deployment.
- [ ] 8. After the operator supplies hosting/domain choices, prepare a reviewable
  deployment configuration and runbook. Deploy with authorization, verify HTTPS and
  production security/PWA behavior, then record physical-device acceptance results.

## Implementation progress

2026-12-06: started the first slice on `demo/hosted-demo`. Added server-controlled,
off-by-default demo options, public uncached capabilities and an early API guard
that blocks restricted operations including OAuth callbacks before authentication.
Business APIs remain closed in demo mode until sessions and audience filtering
exist; capabilities explicitly report that temporary sessions and application
access are unavailable. Normal mode retains existing behavior.

Startup validation also rejects enabled metadata providers before hosted services
start, covering background refresh traffic outside HTTP middleware. Separate spec
and standards reviews identified this requirement and a test-factory cleanup issue;
both were corrected. Four provider-startup cases and ten HTTP capability/denial
cases pass after observed failing tests. The solution builds without warnings.

Verification: `dotnet build RateFreak.sln --no-restore` passed with zero warnings
and errors. After restoring missing pinned NuGet packages,
`dotnet test RateFreak.sln --no-build --no-restore` passed all 843 tests: 62 unit,
235 provider-contract and 546 integration tests using disposable PostgreSQL
containers. No frontend files changed; frontend/PWA acceptance remains pending.

The [boundary inventory](hosted-demo-boundaries.md) records endpoint/query groups,
the capability contract, intermediate denial policy and production erasure
constraints. The following metadata/seed slice completes the remaining dedicated
instance and schema work; visitor issuance and request-time expiry remain step 3.

The metadata/seed slice adds the explicit database marker, fixture/visitor account and
absolute-lifetime metadata, guarded `--demo-initialize` and `--demo-seed` commands,
and version-1 original sample content. Seed IDs/activity dates are stable; repeat
and concurrent commands preserve visitor data. Fixture accounts are credential-free
and permanently locked out, and database triggers protect fixture content and
original visitor lifetimes/revocation. A lifecycle startup hook validates the
matching marked/seeded instance before hosted workers run. See
[operator tooling](../hosted-demo-operations.md) for commands and downgrade limits.

Implementation decision: include all six actual named media types, including songs;
the earlier five-type wording was outdated. The fixture set has 30 titles, seven
profiles and six collections, with original MIT-licensed text and bundled SVGs.
Only disposable test databases were migrated/seeded. Existing application databases
remain untouched, and no listener, hosting or deployment was started.

Metadata/seed verification: 37 focused demo tests passed, including real executable
dispatch in Production and Development, startup-before-worker guards, ordinary
database refusal, repeat/concurrent seeding, rollback/retry, fixture write/login
protection and session-metadata constraints. `dotnet build RateFreak.sln --no-restore`
passed with zero warnings/errors; `dotnet test RateFreak.sln --no-build --no-restore`
passed all 866 tests (62 unit, 235 provider-contract, 569 integration).
`dotnet ef migrations has-pending-model-changes --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api`
reported no changes, using nonconnecting design-time configuration. All six SVGs
passed XML/self-contained-asset validation. Separate standards/spec reviews found
no blocking issues. Frontend behavior and physical-device acceptance remain pending.

## Handoff to the next session

Suggested opening instruction:

> Implement the hosted demo described in docs/specs/hosted-demo.md on
> demo/hosted-demo. Capability restrictions, metadata and guarded seeding are in
> place. Continue with temporary-session issuance, expiry and revocation through
> the existing cookie flow; keep unisolated business routes closed. Keep normal
> installations unchanged. Do not deploy or seed any
> existing local/production database. Ask only for decisions that block the next
> implementation slice, and record verified progress in this document.

The app was stopped before this planning session; leave it stopped. The existing
local development database is not a demo database and must not be reset/reseeded.
Application implementation has started as recorded above; keep incomplete demo
surfaces closed and continue on the dedicated branch.

Suggested skills: brainstorming for unresolved design choices; writing-plans for
the first concrete slice; test-driven-development for session/access behavior;
verification-before-completion before claiming success. Read applicable AGENTS.md
and bundled Next.js docs before frontend edits.

Known local tooling issue: standard pnpm lifecycle hooks previously failed because
an ignored build-identity artifact differed from VERSION. Direct `pnpm exec vitest
run`, `pnpm exec tsc --noEmit`, and `pnpm exec next build` worked. Recheck the current
state rather than rewriting identity artifacts or security settings as a workaround.
