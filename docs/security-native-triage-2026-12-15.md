# Native advisory triage — 2026-12-15

The 227 component/advisory pairs in the current five-image inventory now have individual dispositions. **One remains open: `golang.org/x/net` / `GO-2026-7051`, reachable through Caddy TLS SNI processing.** This review does not approve a release or establish a production outage.

The [existing owner policy](security-risk-policy.md) authorizes documented acceptance of low practical risks without a new approval per CVE. It requires available compatible vendor fixes and keeps uncertain/materially exploitable cases open. Decisions below are bound to the recorded local image IDs, supported **linux/amd64** execution and bundled configuration. They do not qualify arbitrary plugins, SQL, alternate authentication, startup options or the current homelab.

| Disposition | Component/advisory pairs |
| --- | ---: |
| Low practical risk accepted under existing policy | 222 |
| Affected component/binding absent | 3 |
| Vulnerable compiled branch excluded | 1 |
| Needs validation / patched edge required | 1 |

Every row retains package versions, per-image scanner severities, fix metadata, mechanism/rationale, evidence, remaining exposure and reassessment conditions in the [inventory](security-native-inventory-2026-12-15.json). Nothing is suppressed or relabelled as patched. Raw counts remain **1,348**; these are repeated package/advisory matches, not confirmed application vulnerabilities.

## Open TLS/IDNA path

The [upstream IDNA advisory](https://pkg.go.dev/vuln/GO-2026-7051) describes excessive processing of overlong Unicode labels and lists `x/net` **0.64.0** as fixed. The current vendor Caddy binary contains **x/net 0.60.0** and **Go 1.27.3**. Updating only Go would leave Caddy's explicit x/net call affected.

The exact verified source establishes two pre-HTTP routes:

- `caddy/v2@v2.11.9/modules/caddytls/matchers.go`, `asciiServerNameForMatch`, passes non-ASCII names to `idna.ToASCII`.
- `certmagic@v0.25.6/handshake.go`, `getNameFromClientHello`, calls `idna.Lookup.ToASCII` on the TLS client name. That Lookup profile does not enable `verifyDNSLength` in the affected source.

Go's ClientHello parser reads the SNI bytes without an ASCII/63-byte label rejection at that point. Therefore an exact HTTP host route does **not** exclude the TLS conversion path. This corrects the preliminary hostname-only reasoning; it is not an acceptable basis for risk acceptance of this x/net row.

A fresh network-none Caddy container used the bundled configuration, a synthetic local CA and no application backend. A second confined client made only five TLS handshakes, then both were removed. Each received either a normal handshake response or a TLS alert:

| Unicode codepoints in invalid label | Total input bytes | Observed time to first response |
| ---: | ---: | ---: |
| Normal `localhost` control | 92 | 0.385 ms |
| 256 | 851 | 1.673 ms |
| 512 | 1,619 | 3.926 ms |
| 1,024 | 3,155 | 16.876 ms |
| 2,048 | 6,227 | 57.191 ms |

This small local sample establishes increasing pre-routing rejection cost. It is not a statistical benchmark, maximum-input test, concurrency test or demonstrated shared-service denial of service. No public or shared service was tested; no crash or availability severity is claimed.

**Next action:** wait for an official Caddy release containing x/net >=0.64.0 and a patched Go toolchain (the current stdlib advisories list Go 1.27.5), then qualify that artifact and its behavior. The latest inspected upstream Caddy release is still 2.11.9. Per the owner's December 15 clarification in the [risk policy](security-risk-policy.md), do not create a custom Caddy build or override its dependencies. While waiting, keep this row open and assess actual deployment exposure and supported configuration mitigations. A normal HTTP middleware/header rule executes too late to guard pre-IDNA TLS processing. The prior homelab inspection described Cloudflare TLS with an HTTP origin; that historical topology does not qualify the bundled direct-TLS installation or prove the current server's exposure. Waiting for the official update does not itself establish release approval.

## Subsequent homelab exposure assessment

The [authorized read-only inspection](security-homelab-exposure-2026-12-15.md)
found a Cloudflare HTTP origin, HTTP-only Caddy configurations and loopback-only
published origin ports. Tailscale also terminates HTTPS before forwarding HTTP
to the demo. This supports excluding Caddy TLS SNI processing from those observed
routes. Router/privileged firewall policy and current hosted configuration remain
coverage limits. The reference direct-TLS candidate and its open advisory
inventory disposition are unchanged; no vendor fix or release approval is implied.

## Critical/High and native evidence

The corrected summary uses the **highest** scanner severity across images, while preserving each package/image's original severity. The earlier first-match aggregation understated six pairs. Current totals are **2 Critical, 40 High, 113 Medium, 16 Low, 46 Negligible, 10 Unknown**. The IDNA row was scanner Unknown; practical review is independent of that label.

- **Python TLS/SNI Critical:** the shipped wrapper/maintenance code has no Python TLS server or SNI callback. Other Python records are individually assessed against their specific HTML/XML/mail/base64/CSV/archive/client/path conditions. Maintenance rejects archive links and copies validated regular entries; it never invokes the affected general extraction filters. Host installer Python is outside the container inventory.
- **libxml2 Critical:** the installed PostgreSQL library is retained. The application uses fixed parameterized text/JSON queries, with no XML SQL, arbitrary SQL or XML-function interface. Added XML functions/extensions or different database callers invalidate this risk acceptance. The separate Python SAX binding record has an absent affected binding, verified by the package/ELF inventory.
- **Caddy modules:** offline adaptation confirms disabled admin and only headers, reverse proxy, static response and subroute handlers. Source review distinguishes disabled admin/body-limit/HTML/ACME-server/tracing workflows from the reachable IDNA call. Smallstep's v3 JOSE path is retained despite the binary also carrying patched v4.1.6. Proxy trailer/media-type risks are accepted only with fixed trusted application backends and controlled response headers; an arbitrary proxy backend is outside scope.
- **GCC/C++:** 4,049 ELF files across the five exact images were inspected without executing their payloads. Canonical path comparison rebinds 44/45 old web consumer paths (Node changed), 63 old tools paths (bundle/runtime changes recorded), and 29/30 PostgreSQL paths (the already reviewed pzstd C-only security delta). The Debian libstdc++ hash still matches the reviewed direct-posix_memalign branch, excluding the aligned-rounding defect. Changed Node source was reviewed separately; no whole-program/compiler attestation is claimed.
- **Updated Node:** the official 24.24.0 source SHA-256 was verified. C++14 preprocessing retains three `write_padding` mentions as a positive control; C++20 removes them. V8 graph-output source remains bound to the prior sink review and all three relevant flags remain off in the actual updated executable. New simdjson bool-vector counts come from an existing vector of larger elements; other sized constructors use bounded IDs or existing larger-element vectors. GNU pb_ds/parallel and wide-stream bitset uses were not found.
- **Authentication, OS tools and other native packages:** each record identifies the relevant protocol, privileged operation, parser or utility and supported caller constraints. PostgreSQL **does contain systemd binaries**, but does not boot systemd or expose its host control sockets. The affected GnuPG TPM daemon and bzip2 recovery utility are absent. Only sasldb plugins were found, not DIGEST-MD5. Installed tools/libraries are not globally dismissed merely because the application normally starts another process.

Existing glibc stack-guard/address-predictability risks remain accepted under the owner policy; they still matter if a separate native memory-corruption primitive emerges. This review does not treat lack of an exploit alone as low risk, or assume that every PostgreSQL/maintenance/edge container inherits the stricter temporary fixture's privileges.

## Fix availability and scope

The selected distribution scanner records do not list compatible OS fixed versions for these residual matches. Upstream fixes in other distribution branches are not automatically compatible backports. Caddy has module/Go fixes upstream but no newer inspected vendor binary. Accepted records remain scheduled for reassessment during each release/dependency review; compatible maintained updates remain the default. No custom runtime fork, distro migration or scanner ignore rule was introduced.

The CISA catalog downloaded on December 15 had no intersection with the inventoried CVE IDs. That is one dated input, not proof that exploitation does not exist. Current Caddy source comparison verifies 146 module version/hash bindings against retained source archives; x/sys differs from that older combined source inventory and has no advisory match in this set. Current changed-runtime source delivery remains a separate release gate.

[Compact evidence](release-evidence/2026-12-15-native-triage/evidence.json) binds image/source/scan hashes, metadata counts, source rebinding, Caddy configuration, Node preprocessing/defaults, TLS timings, bounds and limitations. Complete public source archives, probe metadata and trusted harnesses remain under ignored `.local/security-instance-20261215/triage/`. No application container, test database, CA or backup is retained running. No homelab command or deployment occurred.
