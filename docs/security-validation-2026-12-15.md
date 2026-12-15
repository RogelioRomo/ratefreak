# Security validation follow-up — 2026-12-15

> Later runtime/operator qualification: see [the December 15 runtime update](runtime-security-update-2026-12-15.md). Node 24.24.0, the real EF migration bundle, and the real operator CLI backup/restore/replay drill supersede the corresponding pending items below. Native advisories and immutable release-candidate publication gates remain open.

Status: partial; deployment acceptance remains open. Work is on
`security/remaining-validation`, based on `0cf67bb`.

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

## Still required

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
