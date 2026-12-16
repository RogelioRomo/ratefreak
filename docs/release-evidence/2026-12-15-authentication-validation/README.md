# Recovery, session and OAuth validation — 2026-12-15

**99 backend integration checks and 174 frontend checks passed; no checks were
skipped in the backend selection. Live Google/GitHub and physical mobile
acceptance remain pending.**

This is focused local validation of source at
`45c430d4ce4da00747efa4e0011c3b344e13d7f5`, plus the two new
[session-expiry tests](../../../tests/RateFreak.IntegrationTests/SessionExpiryTests.cs).
Runtime source under `src/` is unchanged from frozen candidate
`33a1bf6b60384497b5ecc43415b35695382168c7`. No production implementation changed.
The runs completed December 16 UTC / December 15 Pacific.

## Coverage

| Area | Passed local checks |
| --- | --- |
| Saved-code recovery | Code issuance without sign-in; no plaintext verifier/profile disclosure; password reset; consumed/replaced/invalid code rejection; concurrent reuse has exactly one success; old passwords and all earlier sessions rejected; CSRF, attempt budgets, enrollment and rollback safeguards. |
| Sessions | Secure cookie attributes, logout and cookie-replay rejection; keys across API restart; new deterministic tests prove the 12-hour ticket lifetime, expired-cookie rejection on protected reads/writes, activity renewal and eventual expiry of both original and renewed cookies. |
| Google/GitHub OAuth | Both framework handlers with synthetic backchannels; PKCE and fixed callback origin; onboarding and repeat sign-in; verified-email requirements; state/correlation/callback replay rejection; upstream errors and malformed profiles; expired/tampered external tickets; account-linking isolation, revocation, lockout and lifecycle confirmation. |
| Frontend | Recovery-code saving and secret-cache handling; session expiry/account replacement clears private state and drafts; protected-screen login guidance; OAuth proxy redirect/cookie/query allowlists; safe internal return paths and hostile redirect rejection. |

The backend command selects `AccountRecoveryTests`, `AccountTests`,
`ExternalAccountTests` (including its partial-class files), and `SessionExpiryTests`.
The frontend selects all `features/auth` tests, `server/api/oauth-proxy.test.ts`
and the collection-session tests: **15 files / 174 cases**.

The new expiry tests advance a test-only clock used by cookie authentication and
the security-stamp validator. They replay original cookie bytes explicitly so
rejection is enforced by the server rather than by a browser cookie jar. An
active session is renewed at seven hours; at thirteen hours the original cookie
is denied while the renewed one works; without retaining further renewal, the
renewed cookie is denied after its own twelve-hour lifetime. Runtime timeout
and sliding-expiration settings are not overridden.

## Fixture and evidence

Backend tests used SDK **10.0.405** and the exact local PostgreSQL image
`sha256:2c9dc1b8761f104699cb6b0dadc4d49de425503235dc17fde4bbf07f9ca2a418`.
The fixture database server and tests ran inside one `--network none` container,
with no published ports, host services, Docker socket or personal credentials.
A [fixture-only replacement](database-fixture.cs) creates a unique database per
test-class fixture on isolated loopback instead of asking Testcontainers to
launch host containers. It applies the real EF migrations and installation-state
initialization. Repository `AccountDatabase.cs` is unchanged.

Inputs/toolchain were read-only; source and cached dependencies were copied into
bounded scratch before building. The container ran as UID/GID 999, with all
capabilities dropped, no-new-privileges and a cleared, explicitly allowlisted
environment. Limits: two CPUs, 5 GiB memory/no extra swap, 256 processes, 480 CPU
seconds per process, 600 seconds wall time, 256 MiB per file, 1,024 descriptors,
4 GiB scratch, 64 MiB temporary IPC scratch and 16 MiB shared memory. The optional
image data directory was overmounted read-only; database/key state lived only in
scratch. Only already-cached packages/local feed were used, with no dependency
network access.

Frontend tests ran separately in Bubblewrap with external networking disabled,
read-only source/dependencies/toolchain, a cleared allowlisted environment and
bounded scratch/resources. React rendering uses jsdom and mocked API responses;
it is not real-browser or provider-consent acceptance. Exact limits and safe
configuration are in [the evidence receipt](evidence.json).

The backend's first attempts exposed fixture issues: .NET restore needed writable
temporary IPC scratch, and xUnit's built test executable required an executable
scratch mount. After correcting those controls, `dotnet test` passed **99/99**
with exit code zero. The final optional in-container Python TRX exporter then
failed because the PostgreSQL image has no `python3` (wrapper exit **127**).
That postprocessing failure occurred after the successful test command under
`set -e`; it is not an application/test failure. Trusted parent-side code derived
the retained counts from captured console output. Raw TRX bytes were discarded
with scratch, so per-case TRX records are not claimed as retained evidence.

[Console summaries](console-summary.txt), [execution metadata](execution.json),
[backend source hashes](source-hashes.json), [frontend source hashes](frontend-source-hashes.json)
and the exact [backend](backend.sh)/[frontend](frontend.sh) test scripts preserve
the scope and reproduction inputs. The backend script includes the optional
exporter that was unavailable; omit its final Python invocation when reproducing
only the successful tests, or supply Python in a separately qualified fixture.
No application containers, synthetic databases, accounts or keys remain running.
No homelab command, external OAuth request or deployment was performed in this
follow-up.

## Still required

1. Real Google/GitHub consent and registered callback acceptance on the intended
   HTTPS origin, using disposable provider accounts and separately supplied
   protected app credentials. Confirm sign-in/linking, cancellation and return
   navigation through the actual edge/browser. The offline stubs cannot establish
   current provider registration, consent policy or actual provider responses.
2. Physical iOS/Android browser and installed-PWA acceptance, including OAuth
   return, session expiry/reauthentication, interrupted connections and updates.
3. Final tagged-artifact acceptance and the separately recorded infrastructure
   and official Caddy/direct-TLS release gates.

These results close the corresponding local source-test gaps. They do not
qualify changed final images or remove the live/provider/mobile coverage limits.
