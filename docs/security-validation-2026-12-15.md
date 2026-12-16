# Security validation report — 2026-12-15

**Status: local 0.1.6-rc.2 qualification passed; security closure, official release
qualification and deployment acceptance remain open.**

This revision reconciles the retained December 15 evidence at repository commit
`45c430d`. It reviews existing qualification receipts and the subsequent
[authorized read-only homelab inspection](security-homelab-exposure-2026-12-15.md).
The subsequent [authentication checks](release-evidence/2026-12-15-authentication-validation/README.md)
add focused local validation. This is not a full application audit, new scanner
run or upstream-release check. The qualified runtime source
is `33a1bf6b60384497b5ecc43415b35695382168c7`; later documentation and acceptance-harness
commits do not change that frozen image identity.

## Latest candidate qualification

The [0.1.6-rc.2 rebuild](security-candidate-0.1.6-rc.2-2026-12-15.md) at
`eed836936adadff146862f4fac3de884bd482bea` includes the Google fix and passed
standard builds/checks, 538 integration tests, exact-image fresh/0.1.5 upgrade,
real CLI/browser recovery qualification and full reconstruction of 12 updated
source packs. No new component-advisory pairs were found; Caddy remains open.
This supersedes the local rebuild requirement below. Physical mobile acceptance,
infrastructure evidence and official final release/publication gates remain.

## Current evidence and disposition

| Area | Current result | Evidence / remaining limit |
| --- | --- | --- |
| Runtime and application checks | Passed locally | Official Node 24.24.0 inputs; API, frontend and real EF bundle checks in the [candidate report](security-candidate-0.1.6-2026-12-15.md). |
| Exact-image install and upgrade | Passed locally | Fresh HTTPS and published 0.1.5-to-local-0.1.6 upgrade; original rows across 36 tables, artwork and keys preserved. |
| Browser and recovery drill | Passed in synthetic fixture | Chromium, HTTPS headers, private artwork, PWA fallback, real CLI backup/restore, blocked startup and erasure replay. [Local recovery/session-expiry and stubbed OAuth checks](release-evidence/2026-12-15-authentication-validation/README.md) also passed (99 backend / 174 frontend); live-provider and physical mobile acceptance remain incomplete. |
| Native advisory review | One open record | 1,348 repeated scanner matches / 227 component-advisory pairs: 222 accepted low practical risks, three affected components absent, one compiled branch excluded, one unresolved Caddy path. See the [exact candidate inventory](release-evidence/2026-12-15-security-candidate-0.1.6/native-inventory.json). Accepted does not mean patched. |
| Source/license delivery | Reconstructed and verified locally | 12 source packs, 892 indexed materials; [validation receipt](release-evidence/2026-12-15-security-candidate-0.1.6/source-pack-validation.json). Public availability and final tagged-artifact binding remain pending. |
| Actual homelab and hosted controls | Read-only route review completed; infrastructure gaps remain | [Current inspection](security-homelab-exposure-2026-12-15.md) found an HTTP tunnel origin, HTTP-only Caddy and loopback publishing. Router/privileged firewall and hosted controls remain unverified; deployed 0.1.5 predates local header hardening. |

The open record is **GO-2026-7051 in Caddy's bundled x/net 0.60.0**.
Verified source and a bounded local TLS sample establish a reachable pre-HTTP
SNI/IDNA conversion path with increasing rejection cost. They do not establish
a production outage or shared-service denial of service, so no confirmed
availability severity is assigned here. HTTP host/header rules run too late to
exclude this path. See the [individual native review](security-native-triage-2026-12-15.md).

## Google callback follow-up

Live sign-in exposed a [Google v3 user-info parser mismatch](release-evidence/2026-12-15-google-userinfo-fix/README.md)
after the registered callback was corrected. The parser and synthetic profile
now use `sub` and `email_verified`; 100 focused integration checks passed after
an observed failing regression. That initial check updated only the disposable fixture API. The subsequent
[0.1.6-rc.2 qualification](security-candidate-0.1.6-rc.2-2026-12-15.md) rebuilt
and qualified the correction in the complete local candidate. The owner subsequently confirmed Google registration/sign-in, both provider
links to one account, and successful Google and GitHub sign-in after logout.
These are owner-observed browser results; tokens/profile data were not retained.

## What to do next, in priority order

1. **Complete the infrastructure evidence for Caddy exposure.** The
   [authorized homelab inspection](security-homelab-exposure-2026-12-15.md)
   establishes HTTP-only Caddy for the observed Cloudflare and Tailscale routes;
   this excludes the TLS SNI path for those routes. Router/privileged firewall
   rules and the current Cloudflare dashboard still need owner-observed evidence.
   For the reference release, record whether the intended deployment
   exposes bundled Caddy TLS directly or terminates TLS upstream with an HTTP
   origin, including any alternate reachable TLS listener. Assess supported
   configuration mitigations against the pre-HTTP path. Keep the record open
   where evidence is missing; the older homelab topology is insufficient to close
   the reference direct-TLS finding. Use owner-observed configuration evidence,
   not availability probes against a live service.
2. **Track and qualify the official Caddy fix.** The retained advisory review
   identifies x/net >=0.64.0 and patched Go (then listed as 1.27.5) as update
   requirements. Verify current upstream advisories and the actual vendor binary
   before selecting it. Follow the [owner policy](security-risk-policy.md): no
   custom Caddy build or dependency override. Waiting alone is neither acceptance
   nor release approval. For an adopted update, rescan all changed images,
   reassess dispositions, rerun bounded TLS/HTTPS acceptance and regenerate
   image-bound source/notices.
3. **Finish live-provider and physical mobile acceptance while waiting.**
   [Focused local authentication checks](release-evidence/2026-12-15-authentication-validation/README.md)
   passed: 99 backend tests and 174 frontend tests, including two new deterministic
   expiry/renewal cases. Next verify real Google/GitHub consent and registered
   callbacks on the intended HTTPS origin. The [live authorization preflight](release-evidence/2026-12-15-live-oauth-preflight/README.md)
   initially found Google `redirect_uri_mismatch`. The owner added the recorded
   localhost callback and the recheck passed. Both providers now reach sign-in;
   the owner subsequently confirmed both linked to one account and both
   signed back in after logout. Live acceptance passed on the patched fixture;
   final artifact qualification remains required. Then verify physical iOS/Android installation,
   OAuth return and update behavior. Provider configuration and live infrastructure
   remain separate from the offline synthetic fixture.
   Development certificate renewal during uninterrupted operation also remains
   an operational task; startup renewal is already tested.
4. **Qualify the final release identity after the security decision.** Review and
   integrate through `develop` and `main`, freeze/tag the intended revision, run
   official staging and source/registry/online-installer preparation, and verify
   final installer acquisition, fresh startup and predecessor upgrade against
   those exact artifacts. Bind source delivery and security receipts to the final
   image digests. Local candidate success cannot qualify changed final images.
5. **Complete deployment acceptance after release qualification.** Plan the
   controlled homelab upgrade with backup/recovery readiness, then verify effective
   HTTPS headers, proxy trust, key/storage permissions, firewall and hosted
   controls. Decide whether the older demo stack is still needed and remove the
   review SSH key when access is no longer required. Publication, deployment and
   access changes are separate actions; this report does not perform them.

## Historical validation record

The sections below preserve the earlier sequence of checks and inspection.
Their missing-tooling and pending-check statements describe that earlier point
in time. The current table above and the [later candidate report](security-candidate-0.1.6-2026-12-15.md)
supersede them for local browser, scans, packaged restore and candidate/source
qualification. Historical homelab observations remain deployment-specific.

## Latest WSL follow-up

The later [disposable WSL fixture](security-wsl-fixture-2026-12-15.md) completed actual HTTPS/browser and packaged backup/restore maintenance checks, and scanned all five temporary images. Its dated results supersede the missing-local-tooling blockers below. Runtime advisory triage and exact release/migration-bundle qualification remain open. Historical homelab observations are separate; the WSL fixture did not access that server.

## Completed

- Normal Next.js Turbopack production build, without reduced worker settings:
  compilation, TypeScript and all 43 static pages passed.
- Standalone output started from its own server entrypoint with copied public and
  static assets. Six loopback HTTP routes delivered CSP, framing, nosniff and
  referrer headers: homepage, login, manifest, service worker, missing page (404),
  and current-account API (503 with the backend deliberately absent). This is
  startup/header evidence, not authenticated acceptance or full image qualification.
- Eight native Zstandard policy tests passed, including rejection after fetch
  initialization and continued gzip/deflate/Brotli decoding. The default Turbopack
  build did not emit the earlier webpack `createRequire` warning. Webpack warning
  compatibility remains distinct from default-build success.
- 83 operator safeguard tests passed. They do not replace the packaged restore drill.
- Five new development-certificate tests passed: reuse and IP change, expiring
  leaf, missing CA key, expiring CA, and mismatched leaf/key repair. Startup renewal
  preserves the existing CA; see `deploy/development/README.md`.
- Root `.env` permissions narrowed to 0600. Local certificate private keys are 0600.
- Public OSV batch lookup at 2026-12-15T17:04:31Z returned zero matches for
  543 npm and 35 NuGet package/version entries. Lookup sent only package identifiers
  and versions. This does not scan native/OS contents or guarantee absence of flaws.

## Execution boundaries

Builds and tests ran with Bubblewrap external networking disabled and namespace-local
loopback only; target code saw no personal database, host Docker socket, credentials,
or ambient home directory. Environment was cleared and explicitly allowlisted.
Source, cached dependencies and toolchain mounts were read-only. Dependencies were
copied into disposable scratch to preserve ordinary standalone tracing and module
resolution. Writable scratch was a 4 GiB tmpfs. Limits: two-core affinity,
360 CPU seconds per process, 480 seconds wall time, 16 GiB address space per process,
1 GiB Node heap, 512 processes, 256 MiB per file, 1,024 file descriptors. Target outputs
were discarded when the namespace exited. No dependencies were installed for checks.

## Requirements at the earlier validation stage (superseded where noted above)

1. **Browser/HTTPS and authenticated acceptance:** cached Chromium could not start
   because libnspr4, libnss3, libnssutil3, libsmime3 and libgbm were unavailable.
   No browser rendering passed. Caddy/release images are also absent locally.
   Verify real HTTPS headers, HSTS, redirects, cookie/session behavior, dummy-account
   isolation, uploads/previews/exports, OAuth and PWA/offline in a disposable matching
   release installation with a functioning browser.
2. **Exact release-image/native scans:** no Trivy/Grype executable or RateFreak
   API/web/tools/Caddy release images were available. Local image inventory contained
   only PostgreSQL and Ryuk. Obtain exact intended release digests and current scanner
   data; assess image/native matches before closure.
3. **Homelab controls:** owner reports a homelab deployment at
   `https://ratefreaks.win`. Owner identifies Docker Compose (tentative) and Caddy. Under explicit owner
   authorization, read-only access was attempted: Windows SSH alias `homelab`
   resolved but noninteractive authentication was rejected. Homepage GET requests
   over HTTPS and HTTP both returned Cloudflare 403; these edge responses do not
   establish Caddy/application header delivery. Image versions, firewall, storage/key
   permissions and effective GitHub rules remain unverified. No account data was
   accessed or changed, and no hosted control plane was queried.
4. **Packaged backup/restore drill:** exact matching release images are missing.
   Rehearse with synthetic database/uploads/keys plus independently preserved erasure
   journal and provider policies, including blocked-startup and replay checks. Do not
   use the homelab database or real backup as a disposable test fixture.
5. **Long-running development renewal:** renewal is checked at launcher startup;
   uninterrupted services still need a scheduled check plus web-server restart.
   CA replacement remains a separate phone-trust operation before CA expiry.

## Owner-observed homelab evidence

Run these read-only commands on the homelab host if it uses Docker. They do not
print container environment variables or application secrets:

```sh
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}'
docker image ls --digests --format 'table {{.Repository}}\t{{.Tag}}\t{{.Digest}}\t{{.ID}}'
```

From a client, inspect selected response headers without sharing cookies:

```sh
curl --silent --show-error --dump-header - --output /dev/null \
  https://ratefreaks.win/ |
  awk 'tolower($0) ~ /^http\/|^strict-transport-security:|^content-security-policy:|^x-frame-options:|^x-content-type-options:|^referrer-policy:|^permissions-policy:/ { print }'
```

Record the HTTPS proxy/tunnel, router forwarding and firewall rules, API/database
port publishing, secret/key directory permissions and installed release version.
Do not share `.env`, full `docker inspect`, private keys, cookies or credentials.
GitHub branch/ruleset and release permissions need owner review separately.

## Authorized homelab inspection after SSH setup

SSH key authentication now works using the dedicated review key; no deployment
configuration or service was changed. Read-only inspection found:

- Personal API/web/Caddy/PostgreSQL images all declare version **0.1.5**, revision
  **ef2dc2b32aa8532786dc9c069a003f6829f3c0c2** (2026-12-10). That source ref predates
  security-hardening commit `992fa21`; it lacks `web/server/security/headers.ts`.
  The inspected image labels identify the deployed revision; an image rebuild and
  controlled upgrade are needed before attributing local fixes to this deployment.
- Personal image digests:
  - API: `sha256:79a251ccc0fc5917bdf9429f920886da8a251b71c7ed3ee0df5a63e015b87551`
  - web: `sha256:bd7f8f5670e250d58e2c824166b745865bbf52d088d8ca9453dd677377a936ad`
  - Caddy: `sha256:a9ae56fca114e5710972c6f7f7034842ce20cd9dee4f41e801dc0f9c5528cab1`
  - PostgreSQL: `sha256:7241d8896dfc3f9eba038e62352bacdd2eeac7cae6b64469339c51da619c9116`
- Personal Caddy is published only at `127.0.0.1:19080`; API/web/database have no
  host-published ports. Cloudflared runs with host networking and a read-only token
  file. Router/firewall exposure is not established by Docker port metadata alone.
- API/web/Caddy run as UID/GID 10001, with read-only roots, all capabilities dropped,
  no-new-privileges, and without privileged mode. Database container metadata does
  not specify those same restrictions; its effective postgres process UID was not
  inspected, so no root-process claim is made.
- Production/public-origin/trusted-proxy settings match `https://ratefreaks.win`.
  Mounted custom Caddy configuration disables its admin API, guards host/client
  headers, blocks provider source paths and reverse-proxies to web. It contains no
  HSTS or CSP directive. CSP may be delivered by an updated web image and HSTS by
  Cloudflare, but neither effective path has been validated on this deployment.
- Four anonymous loopback requests (home, login, missing route, current account)
  returned Caddy 403 because they lack its expected client header. No client-header
  guard was bypassed and no authenticated flow or personal data was accessed.
- Personal instance and secrets directories are 0700; all six readable secret files
  and the Cloudflare token are 0600. Root-owned runtime/storage parent directories
  and the independent-state directory are 0700; the SSH user cannot traverse them.
  `sudo -n` requires a password, so deeper key/runtime metadata and firewall policy
  still need owner-observed privileged checks. Secret values were never printed.
- A separate older 0.1.2 demo stack remains running with a loopback-only edge at
  port 18080. Its routing/public exposure and continued need remain owner decisions;
  it was not stopped or modified.
- No Trivy, Grype, Syft, Bubblewrap or Chromium executable was found on the homelab
  PATH. Remote target-code execution/fixture tests and image scans were not run.

The read-only key is a regular account key restricted against SSH forwarding and
PTY allocation; it does not itself enforce read-only shell commands. Review activity
has been limited to metadata/configuration reads and anonymous HTTP GET requests.
Remove its `ratefreak-security-review` authorized_keys entry when access is no longer
needed. Do not deploy or run restore drills against the personal database as a test.

## Physical iPhone follow-up

The owner reported successful local HTTPS browser use and installed-PWA checks
on the iPhone. [The dated record](release-evidence/2026-12-15-iphone-acceptance/README.md)
marks those development-server smoke checks passed. Android, detailed mobile
edge cases, phone-origin OAuth and final packaged-device acceptance remain open.
