# Disposable WSL security fixture — 2026-12-15

> Later runtime/operator qualification: see [the December 15 runtime update](runtime-security-update-2026-12-15.md). Node 24.24.0, the real EF migration bundle, and the real operator CLI backup/restore/replay drill supersede the corresponding pending items below. Native advisories and immutable release-candidate publication gates remain open.

The latest application at `0cf67bb` (including earlier HTTP/proxy/cleanup hardening)
was built and tested entirely on the WSL Docker engine. Work branch:
`security/remaining-validation`. No command in this fixture run contacted the
homelab, changed its deployment, or used the personal development database.

This is runtime evidence for temporary images, not a published-release acceptance
or a replacement for the original source-audit ledger.

## Passed checks

- Offline API Release compilation and normal production Turbopack/TypeScript build;
  43 static pages. NuGet notices covered 36 packages; frontend notices covered 63;
  neither reported missing license text.
- Real Caddy HTTPS with a disposable CA. Python clients verified the certificate;
  Chromium trusted that CA through an isolated NSS profile. HTTPS verification was
  not disabled. The CA is unrelated to the phone-development or homelab authorities.
- Setup, registration and login with synthetic Admin/owner/reader accounts; secure
  HttpOnly session cookies; rejection of missing CSRF and foreign-origin mutations;
  ingress header overwrite; stale-session rejection after logout.
- Private media/artwork and private-list reads/writes denied to another account.
  Image decode/storage and real ZIP account export passed.
- HSTS (`max-age=31536000`), CSP, framing, nosniff and referrer headers passed on
  homepage, login, manifest, service worker, a 404 and anonymous current-account 401.
  HTTP redirected to HTTPS with 308 and did not carry HSTS.
- Chromium rendered the production homepage, completed UI login, verified the
  owner session and displayed private artwork. No captured CSP violations or
  uncaught exceptions occurred. Service-worker offline navigation returned the
  offline document; no persistent response caches existed.
- The packaged maintenance helpers backed up the synthetic PostgreSQL database,
  artwork and data-protection keys, then restored into a separate empty instance.
  A source account was deleted **after** the snapshot. The independently supplied
  current journal removed that resurrected account during replay.
- Replay refused the wrong database name and succeeded twice for the intended
  database. Packaged verification confirmed account erasure/artwork/provider state.
  Independent TMDB/IGDB policies changed after the snapshot survived restore.
- Restored key files and retained artwork matched backup bytes. Unrelated Admin
  and reader logins, the reader's list, moderation hiding and public artwork
  remained correct. Deleted-owner login returned 401; private content stayed hidden.
- Runtime database role could perform DML on a new migrator-created table but
  could not CREATE, ALTER or DROP schema objects.

## Fixture boundaries and qualifications

All application, database, browser and maintenance containers shared a dedicated
network namespace created with Docker `--network none`. Its only interface was
loopback. Hosts aliases for API/web/PostgreSQL resolved inside that namespace.
No fixture service published a host port. `https://localhost:18443` was reachable
only by clients inside the namespace, not the PC browser or phone.

Containers used read-only roots, no-new-privileges, dropped capabilities, explicit
CPU/memory/process/file limits and sized tmpfs storage. Provisioning/restoration
received only the specific capabilities needed for ownership changes on synthetic
volumes. No application/scanner/browser container received a Docker socket,
ambient home, personal environment files, real credentials or existing data volumes.
Trusted parent orchestration used the local Docker engine. Its commands targeted
only `ratefreak-wsl-security-20261215-*` resources.

Builds ran inside Bubblewrap with external networking off, cleared allowlisted
environment, readonly source/toolchain/cache mounts, two CPUs, 4 GiB scratch,
16 GiB virtual-address limit per process, 1 GiB JS/.NET heaps, 512 processes,
1 GiB per file and 900 seconds wall time. Public base-image/tool/database acquisition
was a separate setup step. Requested temporary build artifacts were retained only
under ignored `.local/security-instance-20261215/` and local test image tags.

The API/web/tools were packaged from these offline artifacts using runtime layers
prepared from the repository-pinned bases and OS package operations. These are
**test images**, not outputs of the unmodified release pipeline. In particular:

- Local SDK was 10.0.403; the release Dockerfile specifies 10.0.405.
- EF migration-bundle generation stalled in its nested offline restore. This was
  not established as an application defect. The fixture schema was initialized
  from EF-generated migration SQL. The actual release `efbundle` remains unqualified.
- Actual backup/restore/replay helper code ran in its tools image, but the host
  operator CLI was not given a Docker socket inside a target sandbox. A trusted
  fixture controller orchestrated the helpers. Its startup guard was tested;
  this is not a new end-to-end qualification of all host-operator lifecycle logic.
- Google/GitHub sign-in and provider imports were disabled. Real OAuth/provider
  operations, expiration/recovery UI variations and physical iPhone behavior were
  not tested by this fixture.

Initial harness corrections included temporary-volume lifetime, PostgreSQL's
socket tmpfs, readiness waits, browser process reaping/budgets, and expecting 401
for deleted-account login. Successful targeted reruns resolved those harness
assertions; no application code change was needed for them.

## Temporary-image vulnerability scans

Grype **0.122.1** was acquired from its official release with the published archive
checksum verified. Advisory database build: **2026-12-15T06:25:18Z**. Each scan ran
inside a resource-limited Bubblewrap sandbox with no network or Docker socket,
readonly image archive/database/tool, and capped scratch. These counts are raw
package matches, with repeated CVEs across binary packages; they are not counts
of confirmed application vulnerabilities.

| Temporary image | Matches | Scanner high | Scanner critical |
| --- | ---: | ---: | ---: |
| API | 161 | 0 | 0 |
| Web | 320 | 90 | 4 |
| Tools | 351 | 96 | 4 |
| Caddy | 194 | 60 | 0 |
| PostgreSQL | 337 | 90 | 1 |

Raw JSON and exact scanned config digests are in ignored
`.local/security-instance-20261215/scan-results/`. Docker's image identity can also
include an OCI manifest/index digest; the JSON `imageId` is the scanner-observed
config digest, not an assertion that these are published registry digests.

### Initial triage and follow-up

- **Node 24.22.2:** scanner identifies seven high-rated Node CVEs with 24.22.3 as
  a patched 24.x release. Upgrade the pinned runtime/build inputs to a compatible
  patched version, then rebuild, test, refresh compliance evidence and rescan.
  HTTPS terminates at Caddy and Next serves private HTTP/1 here, so the presence
  of TLS/HTTP2 advisories does not demonstrate a public exploit in this topology.
  This does not waive the runtime update. Existing zstd policy stays in place
  unless separately reviewed. [Node's security release](https://nodejs.org/en/blog/release/v24.22.3).
- **Caddy Go modules:** the pinned vendor binary includes compress v1.20.1,
  x/net v0.60.0 and go-jose/v3 v3.0.5. Advisory fixed versions include compress
  1.20.2 and x/net 0.62.0; the reported go-jose v3 branch has no patched version.
  Current Caddy configuration has no request zstd decoder, template HTML parser or
  ACME-server/JWK endpoint enabled. Admin is off. A remote path to those affected
  operations was not established; a patched vendor binary and complete applicability
  review remain follow-up work. [compress advisory](https://github.com/klauspost/compress/security/advisories/GHSA-fpmh-frq8-7rj8),
  [x/net advisory](https://pkg.go.dev/vuln/GO-2026-6860),
  [go-jose advisory](https://github.com/go-jose/go-jose/security/advisories/GHSA-mgcc-cww5-fp2q).
- **Python critical matches:** four binary-package matches per web/tools image
  refer to CVE-2026-19445. It requires a Python TLS server that changes SSLContext
  in an SNI callback with the affected lifetime pattern. Supported entrypoints use
  Python for setup/CLI operations and exec the actual Node/.NET server, so that
  server path was not established. Debian still lists the installed package as
  vulnerable; it is not a claim that the package is patched.
  [Debian record](https://security-tracker.debian.org/tracker/CVE-2026-19445).
- **PostgreSQL libxml2 critical match:** CVE-2026-6653 affects XML parsing. No
  lower-trust public application route invoking the affected database XML parser
  was established. Database/native applicability still requires review; no malformed
  XML crash test was performed. [Debian record](https://security-tracker.debian.org/tracker/CVE-2026-6653).
- Remaining distro/native matches have not all been individually adjudicated.
  Do not label the image set clean, fully triaged or release-approved.

## What remains

1. Patch/assess the runtime/vendor image advisories, review remaining OS/native
   matches, rebuild and rescan. The earlier npm/NuGet OSV zero-match result does
   not cover these components.
2. Build and qualify the unmodified intended release pipeline and real migration
   bundle; repeat necessary packaging/host-operator checks on those exact images.
3. OAuth/provider acceptance, where enabled, needs its own authorized configuration.
4. Homelab firewall/Cloudflare/storage/GitHub controls remain separate owner or
   authorized deployment checks. This WSL-only task did not resume remote access.
5. Release publication and homelab upgrade are separate steps after validation.

The temporary fixture was shut down after checks; local test images, trusted setup
scripts and non-secret summaries remain available for follow-up. The personal
WSL PostgreSQL development container was left running unchanged.
