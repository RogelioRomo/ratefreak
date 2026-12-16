# Homelab Caddy TLS exposure review — 2026-12-15

**Result: the observed RateFreak homelab route uses HTTP at Caddy, excluding
Caddy's TLS SNI/IDNA processing from that route. The reference direct-TLS release
finding GO-2026-7051 remains open.**

Inspection completed at approximately 2026-12-16 01:20 UTC (December 15 Pacific),
using the existing dedicated SSH review key under explicit owner authorization.
Only metadata, configuration, existing logs and routing status were read. No
application request, TLS probe, availability test, deployment, container execution
or service/configuration change was performed. Secret values, container
environments, tunnel tokens and application data were not printed or retained.

## Observed route

```text
Client HTTPS -> Cloudflare -> cloudflared
                             -> HTTP 127.0.0.1:19080
                             -> personal Caddy :8080 -> web:3000
```

The connector's retained configuration updates, dated December 7 at 01:17:53Z
and 02:47:06Z, name `ratefreaks.win` with service
`http://127.0.0.1:19080` and a terminal `http_status:404` fallback. The later
update contains two entries for that hostname, both pointing to the same HTTP
origin. These were the only configuration-update entries found in the retained
496 log lines; no Cloudflare control-plane API or dashboard was consulted.
The observed origin is HTTP, so the normal public HTTPS route terminates before
Caddy. This is not an assessment of Cloudflare's own TLS implementation.

## Evidence

| Check | Personal instance | Older demo instance |
| --- | --- | --- |
| Container | `ratefreak-658618a5e186-caddy-1` | `ratefreak-834ce3ff7860-demo-edge-1` |
| Image | `sha256:a9ae56fca114e5710972c6f7f7034842ce20cd9dee4f41e801dc0f9c5528cab1` | `sha256:b4071fd548cc5e2c4bece2d67fa6e6124e2e39804af0028dd9387025a4380c10` |
| Published binding | `127.0.0.1:19080 -> 8080/tcp` | `127.0.0.1:18080 -> 8080/tcp` |
| Mounted Caddyfile | `Caddyfile.cloudflare` | `Caddyfile.private` |
| Configuration SHA-256 | `c3e0f166488b67c612ef76f34b573b1a8044b2df43a93eec90d10a8beb844dab` | `0580e99c50e4ae662c1140b1f6640e466396b563afb8f37f7e8f396b982f3d43` |
| Listener/config directives | `admin off`, `auto_https off`, `:8080`, `reverse_proxy web:3000`; no `tls` directive | Same |
| Startup evidence | Loaded `/etc/caddy/Caddyfile`; automatic HTTPS disabled; initial configuration served | Same |

Docker inspection reports no published mapping for either Caddy container's
443/tcp, 443/udp, 80/tcp or 2019/tcp. Image-declared ports are not proof of active
listeners. Both containers use their own Docker ingress networks, not host
networking. Personal Caddy started December 11 at 00:09:19Z; the inspected mounted
file and retained startup messages agree on HTTP-only operation. Container-network
socket tables were not independently inspected.

The connector uses host networking and a read-only token-file mount. Only mount
metadata was inspected; the token was not read. Its image is
`sha256:cfe98613e211b393c5dd7dfd7adc4d302a16d87d7601b5f193edf343cc1e0254`.

Host listening-socket inspection showed no wildcard/LAN 443 or 80 listener.
Port 443 is bound on Tailscale addresses. `tailscale serve status --json` reports
HTTPS termination for the homelab's tailnet name, proxying to
`http://127.0.0.1:18080`. Thus this observed alternate route also forwards HTTP
to Caddy. The returned status contained no `AllowFunnel` entry; tailnet ACLs and
external Funnel reachability were not independently reviewed.

The LAN interface has private IPv4 and link-local IPv6 addresses; no globally
routable IPv6 address was shown. This is a point-in-time interface observation,
not proof of the router's forwarding policy. Other host services were outside
the RateFreak exposure review.

## Decision and remaining limits

For the inspected routes, a remote TLS ClientHello is not passed to Caddy's
TLS listener: the origins are HTTP and Caddy is configured HTTP-only. This
supports a topology-specific caller exclusion for the TLS SNI/IDNA hypothesis.
It does not mean the bundled dependency is patched, that all IDNA callers are
excluded, or that arbitrary RateFreak deployments are unaffected. No change to
the candidate native inventory or its one-open-finding count is warranted.

The review account cannot read the privileged firewall policy: `sudo -n nft
list ruleset` failed. Router/NAT/forwarding rules, privileged Docker/firewall
redirects, current Cloudflare dashboard configuration and broader Tailscale
access controls remain unverified. Therefore an unconditional assertion of
"no alternate public route" is not established.

To complete the infrastructure review, obtain owner-observed evidence of:

1. Current Cloudflare hostname routes showing the same HTTP origin and no
   alternate HTTPS origin for this installation.
2. Router port-forwarding/DMZ/IPv6 exposure and host firewall/Docker redirect
   rules, including any forwarding directly to container addresses.
3. Tailscale Serve/Funnel access policy and whether the older demo is still needed.

Reassess this exclusion if Caddy HTTPS/automatic HTTPS is enabled, the tunnel
origin changes to HTTPS, another TLS listener is introduced, or networking and
routing change. Preserve HTTP-only, loopback-bound origin behavior during any
future upgrade unless a separately qualified topology is selected. Continue
tracking and qualifying the official Caddy fix for the supported direct-TLS
release as described in the [native review](security-native-triage-2026-12-15.md).
