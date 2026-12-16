# Runtime security and operator qualification — 2026-12-15

> Subsequent individual native review: [native advisory triage](security-native-triage-2026-12-15.md) records 222 accepted low risks, three absent affected components, one compiled-branch exclusion and one open Caddy TLS/IDNA path. It supersedes the preliminary review statuses below.

The Node runtime update and real migration-bundle/operator lifecycle checks have passed in a disposable WSL fixture. Native image review remains open. No release has been published, no homelab command has been run, and `develop` has not changed. Work is on `security/remaining-validation`.

## Runtime change

The web build pins Node **24.24.0**, the December 9 security release, through official image index `sha256:115c0283a4266dd3efe6c0cd3841738842d8fd66fb8b4fd2eebbaee2ff7d27b8`. This supersedes the earlier recommendation to use 24.22.3. The [vendor release notes](https://nodejs.org/en/blog/release/v24.24.0/) and [December security notice](https://nodejs.org/en/blog/vulnerability/december-2026-security-releases) describe the fixes.

The complete vendor license and binary/license hashes in the runtime supplement change together. The binary SHA-256 is `33a44002e9325102d5c6b62ded489d780fa5de598991538bc3c83187718ce48f`; the complete license SHA-256 is `0d3371e921ea91519c5fb046f169eb2fb3ac3a9cee53d06a7e87604425dc491b`. The Node zstd mitigation remains in place.

The API Release publish, real EF migration bundle, and normal Next.js/Turbopack production build all succeeded using SDK **10.0.405** and Node 24.24.0. Notice checks covered 36 NuGet packages and 63 frontend packages, with no missing license texts. The existing operator, release, and compliance suites passed **111 + 316 + 20 tests**. Runtime evidence collection against the three actual local images also passed every pinned supplement hash check: API 147 license files/13 native binaries; web 124/2; tools 144/13.

The migration bundle is 49,824,436 bytes, SHA-256 `e1789011aa4ee37b6d8d819e0ed92a7560f2f9137aad0497640b3b1ea8b518e0`. It was applied through the real `migrate` entrypoint, rather than the SQL substitute used by the earlier fixture.

## Offline build diagnosis

A five-second path/wait-only trace showed NuGet repeatedly failing to open `/etc/passwd` in the minimal sandbox. Supplying a synthetic user/group entry allowed restore to return normal missing-package errors. Public dependencies were downloaded separately into a local feed, including the single-file bundler, .NET/ASP.NET Linux runtime packs, and the 10.0.16 Microsoft.Extensions closure. Target builds retained no network access. The scratch NuGet copy was deleted after bundling so frontend packaging fit the existing 4 GiB scratch quota. No application fix was needed for these harness failures.

## Real operator CLI acceptance

The unmodified `deploy/self-host/ratefreak.py` ran in a bounded container sharing only the fixture's isolated loopback namespace. A trusted parent broker handled 86 scoped Docker requests over private fixture files and pipes. Target processes received no Docker socket, host home, real secrets, or external network. Only the two fixture projects, five exact local image IDs, and fixture mounts were admitted. Compose overrides added resource limits, read-only roots, dropped capabilities, no-new-privileges, bounded tmpfs storage and no host ports.

The following passed through actual CLI commands and the packaged maintenance image:

- Fresh `init`, `prepare`, real-bundle `migrate`, explicit deletion-journal acknowledgment, and `start`.
- HTTPS setup, secure session cookies, CSRF/foreign-Origin rejection, forged ingress-header replacement, ordinary registration, PNG decode/storage/privacy, moderation hiding, and ZIP account export.
- Startup refused before migration; prepare and backup refused while application writers ran.
- Coordinated backup; restart; confirmed owner deletion after the snapshot; complete stop.
- A separate fresh restore, with current independent erasure journal and post-snapshot TMDB/IGDB policies supplied outside the backup.
- Startup refused while restore replay was pending; replay refused the wrong database; correct replay succeeded twice and cleared the pending marker.
- Restored administrator login, erased-owner login rejection, private/held item denial, public ownership detachment, and independent policy preservation.
- Changing accepted override bytes invalidated startup acceptance; restoring those exact bytes allowed startup.

The same updated Node build also passed six HTTPS/HSTS/CSP/framing/nosniff/referrer header routes and real Chromium acceptance: trusted fixture TLS, rendered homepage, UI login, private artwork, service-worker offline fallback with no persistent response caches, and no captured CSP violations or uncaught exceptions. Chromium used only the fixture CA and isolated loopback namespace. Its expected missing host D-Bus/component-update diagnostics were not application failures.

These results replace the earlier local gaps for **real migration bundle** and **full operator CLI lifecycle in the confined fixture**. They do not qualify the entire unmodified release publication pipeline or the actual homelab topology.

## Native image rescan

Grype **0.122.1**, database built **2026-12-15 06:25:18 UTC**, scanned all five rebuilt images offline. Counts are raw package/advisory matches, including repeated binary packages; scanner severities below are not confirmed RateFreak finding severities.

| Image | Total matches | Critical | High | Medium | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| API | 161 | 0 | 0 | 152 | 9 |
| Web | 305 | 4 | 83 | 114 | 104 |
| Tools | 351 | 4 | 96 | 121 | 130 |
| Caddy | 194 | 0 | 60 | 60 | 74 |
| PostgreSQL | 337 | 1 | 90 | 89 | 157 |

There are **1,348 raw matches**, grouped into **227 component/advisory pairs** across images. Web matches decreased from 320 to 305; its seven previous High Node matches disappeared, and there are no Node advisory matches in this cached database. No suppressions were added. The [machine-readable inventory](security-native-inventory-2026-12-15.json) records all remaining IDs, affected package versions, exact local image IDs and available Debian distribution statuses. Individual applicability review remains open; a vendor `no-dsa`, `wont-fix`, or `not-fixed` label does not mean the package is fixed.

Initial priority review:

| Components | Observed condition and next action |
| --- | --- |
| Caddy embedded `klauspost/compress` 1.20.1 and `x/net` 0.60.0 | [GO-2026-6865](https://pkg.go.dev/vuln/GO-2026-6865) has a fix in compress 1.20.2; [GO-2026-6860](https://pkg.go.dev/vuln/GO-2026-6860) has a fix in x/net 0.62.0. The configured reverse proxy does not enable an attacker-facing zstd request decoder or HTML template parser. No affected public path was established. Latest vendor Caddy remains 2.11.9, so a vendor binary update is unavailable; track upstream and retain these matches. |
| Caddy `go-jose/v3` 3.0.5 | The actual binary includes both older v3 and patched v4.1.6. The v4 update in the release notes does not eliminate v3 matches. The bundled configuration has no ACME-server JWK handler. Review the transitive v3 path; no blanket waiver. |
| Python 3.13 | [CVE-2026-19445](https://security-tracker.debian.org/tracker/CVE-2026-19445) requires a Python TLS server with a particular SNI/context-lifetime pattern. Runtime entrypoints execute Node/.NET or maintenance commands; no such server was found. Python HTML/XML parser and `wrap_bio` matches likewise need those specific call paths. Maintenance restore validates regular flat archive entries and copies with exclusive/no-follow opens; it does not use vulnerable general tar extraction filters. Keep distribution updates and individual IDs open. |
| PostgreSQL libxml2 | [CVE-2026-6653](https://security-tracker.debian.org/tracker/CVE-2026-6653) and the other parser matches remain present. No API path accepting arbitrary XML SQL was found. Database access requires separate authentication and is not exposed by this fixture. XML-function applicability and future distribution patches remain review items. |
| util-linux, ACL tools, glibc locales | Reviewed advisory conditions involve privileged local mount/namespace/ACL operations or attacker-selected locale environment. Application containers drop capabilities, prohibit privilege escalation, and accept no client-supplied process environment. These conditions do not establish a remote application exploit. Distribution maintenance remains necessary. |
| Perl, ncurses, SQLite, Kerberos/SASL, Expat, GCC/libstdc++ | Installed packages do not establish the affected parser/tool/protocol is called on an attacker-controlled path. The application database is PostgreSQL; no application Perl/POD/YAML or SQLite changeset/FTS workflow was found. Native image codec allocation paths and remaining per-ID conditions still require adjudication. No hostile crash payload was run and these matches are not dismissed. |

## Scope and remaining gates

The fixture used source commit `0cf67bbcc9ecd6da0a868260d3f5e2b1c5faaece`, plus the recorded Node Dockerfile/license/supplement overlay, and exact hashed local image IDs. Image labels remain local `0.1.5-security-test`; this is not an immutable official release candidate. The sanitized build context, manifests and harness are retained locally under ignored `.local/security-instance-20261215/`. Temporary application containers, databases, browser profiles, keys and backups are removed after the drill; public prerequisite images, build artifacts and scanner metadata remain.

Before publication: finish individual native advisory dispositions, select/freeze the intended release commit/version, regenerate complete image-bound source/compliance delivery for the changed Node/runtime bytes, and run exact packaged candidate/source/installer and predecessor-upgrade qualification. Existing 0.1.5 receipts cannot qualify changed images. These publication gates require a new candidate; the completed local CLI drill does not waive them. Auth recovery/expiry/OAuth, physical iPhone checks, and live deployment/GitHub/Cloudflare controls remain separate tasks.
