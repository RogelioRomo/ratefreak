# Live OAuth authorization preflight — 2026-12-15

**Owner-observed live acceptance passed for Google and GitHub: both linked to
one account, then each signed back into that account after logout.**

The owner corrected both registered callback URLs. Google additionally required
[the v3 profile parser fix](../2026-12-15-google-userinfo-fix/README.md), applied
only as a rebuilt API assembly overlay in the disposable fixture. Successful
linking and both repeat sign-ins were confirmed by the owner in conversation;
no browser recording, profile, authorization code or token was retained. The
sections below preserve the earlier preflight and its original coverage limits.
The completed fixture was explicitly removed after acceptance.

A separate synthetic 0.1.6 installation was prepared at `https://localhost:5081`,
matching the existing local OAuth origin. Both providers were enabled only in
that fixture. The repository `.env`, normal development services and homelab were
unchanged. The exact candidate image IDs are in [the receipt](evidence.json).

## Results

- Both real local start routes passed with the selected configured client IDs,
  exact frontend callback URIs, state and S256 PKCE. Client secrets were absent
  from authorization URLs. This does not validate the secrets with the providers.
- Google initially reached `/signin/oauth/error` on `accounts.google.com`, with
  an explicit **Error 400: redirect_uri_mismatch** heading, independently
  confirmed. After the owner added the exact callback URI, the recheck reached
  `/v3/signin/identifier` with HTTP 200, a sign-in prompt and no recognized error.
  [The original result](preflight-before-callback-fix.json) preserves the resolved
  configuration blocker; [the current result](preflight.json) supersedes it.
- GitHub's anonymous authorization request reached a sign-in prompt on
  `github.com`, with no recognized registration error. Callback acceptance,
  client-secret validity and successful sign-in/linking remain unverified.
- The restricted egress proxy established verified TLS to the four OAuth API
  hosts. HEAD requests returned 404 from the two Google paths and 200 from the
  GitHub paths; these are transport checks, not OAuth authentication results.
  An unapproved CONNECT hostname was rejected before DNS/external contact.

Sanitized [preflight results](preflight.json) and [egress results](egress-check.json)
retain only booleans, fixed callback URLs, HTTP status and error classifications.
No full authorization URL, OAuth state, client credential, token or profile is
included. The initial login-prompt text heuristic is not an acceptance signal;
Google's explicit error heading and final error path establish its disposition.

## Callback correction completed; interactive acceptance pending

In [Google Auth Platform → Clients](https://console.cloud.google.com/auth/clients),
the owner selected the project and web client matching the local Google Client
ID and added this exact **Authorized redirect URI**:

```text
https://localhost:5081/api/v1/auth/external/google/callback
```

The subsequent anonymous preflight passed. No new client secret was needed.
Next use disposable provider accounts
to complete Google/GitHub sign-in, onboarding, logout/repeat sign-in and linking
through the real browser/HTTPS origin. Do not share callback URLs containing
`code`/`state` or provider/session cookies.

## Fixture boundaries and lifetime

The API receives only selected OAuth settings in a mode-0600, API-owned file on
fixture tmpfs; the full `.env` is never mounted. Shared data, artwork, keys,
independent policies and PostgreSQL are synthetic and isolated. Application
containers use a Docker internal network. Only a trusted loopback byte relay
exposes HTTPS to the owner's browser; the restricted CONNECT proxy supplies the
provider backchannel. The proxy does not terminate or log provider TLS payloads.
No existing browser profile or provider login session was used in the preflight.

The stack uses read-only roots, dropped capabilities, no-new-privileges,
resource-bounded tmpfs and CPU/memory/process/file limits inherited from the
qualified fixture harness. PostgreSQL/bootstrap require their recorded narrow
initialization capabilities. The trusted host loopback relay has bounded memory,
CPU, descriptors, connections and transfer size. Startup needed that relay
because Docker suppressed port publishing on the internal network; failed
startup attempts were removed before retrying.

The fixture uses its own Caddy CA. Public CA material is available privately
under ignored `.local/security-oauth-live-20261215/fixture-ca.crt`; the CA private
key remains only in fixture tmpfs. It is not an existing deployment certificate.
Interactive browser trust must be established explicitly before browser acceptance.
An independent watchdog removes this fixture after 30 minutes; its host relay
also stops after 30 minutes. A future session must check status/recreate it rather
than assume this dated URL is still running. This preflight does not qualify
Caddy's unresolved direct-TLS release advisory or the public installation.
