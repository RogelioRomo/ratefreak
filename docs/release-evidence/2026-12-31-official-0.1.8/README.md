# Official 0.1.8 candidate review — 2026-12-31

Frozen application tag `v0.1.8` identifies accepted main revision
`3f1f3598007bef6ad80d424b77141b24b883ef27`.
[Official staging](https://github.com/RogelioRomo/ratefreak/actions/runs/53016591203)
passed all 15 checks: 67 unit, 288 provider-contract and 569 PostgreSQL integration
tests, **924 passed with zero failures/skips**. Frontend checks, API publish,
operator/release/compliance suites and model consistency passed.

The immutable candidate envelope is
`sha256:0405a6caae3927192ab426d659b47cee9b1ea1d29cfcfc064ef868e5ed4e65ec`.
Independent producer authentication and complete download size/hash validation
passed before local archive inspection. No image was rebuilt for this review.

## Source review

Complete serialized-layer comparison against published 0.1.7 found six updated
Ubuntu API packages: curl, libcurl4t64, libc-bin, libc6, libexpat1 and libsqlite3-0.
All **288** added native fingerprints match exact binary packages authenticated
by signed Ubuntu indices. Matching source descriptors and complete source-member
closures were acquired and verified. Other images' third-party native payloads,
fonts, WASM, embedded migration dependencies and original license texts match the
baseline. No runtime npm dependency changed.

The web native sidecar was rebound only after checking all unchanged binary,
profile and source-file identities. Complete local corresponding-source coverage
passed the repository validator for all five images. Historical sources and
reviews retain their original identities. Current operator-source names remain
reserved for the hosted source operation.

The locally prepared intake has 965 regular files and **6,209,539,018 bytes**
in four bounded parts. Independent verification checked every archive member,
part hash and the concatenated archive hash against the validated materials.
Its [packaging receipt](source-intake-packaging.json) records `uploaded: false`.
No draft source assets or release-input asset bindings have been created.

On 2026-12-31 the owner **declined the source-intake upload** and adopted the
[release artifact policy](../../release-artifact-policy.md). These archives must
remain local. The existing draft-source upload path is no longer the approved
next step for 0.1.8; source delivery requires a reviewed alternative and tooling
changes before installer publication. The packaging receipt retains its accurate
`uploaded: false` state. The draft has no uploaded assets.

## Dependency security review

Network-isolated, resource-limited scans used verified official Grype 0.124.0
and its **2026-12-31T06:20:45Z** advisory database. The 1,686 repeated matches
represent **289** component/advisory pairs, not confirmed application
vulnerabilities. Fifty-seven new pairs received individual assessments, and 232
prior pairs were reassessed against current image bytes and supported settings.
Two previous pairs are absent from the current scan.

The individual [inventory](native-inventory.json) records 283 supported-configuration
low practical risk acceptances under the existing [owner policy](../../security-risk-policy.md),
three affected-component absences, one conditional compiled-branch exclusion,
one x86-64 exclusion for an ARM CMSE finding, and **one open Caddy finding**.
New assessments cover the specific SQLite/XML/YAML parser, Kerberos KDB,
interactive pager, OpenSSL configuration and OTLP exporter conditions. Installed
affected packages remain visible; no general absence, patch or exploit-free
claim is made. Upstream exporter fix-version metadata does not establish a new
official Caddy release. The current Caddy release remains 2.11.9.

The supported configuration diff explicitly includes optional Discogs managed
HTTPS/JSON requests, direct browser artwork, and optional persistent sessions;
it does not assume all application/authentication configuration is unchanged.
No new native parser, arbitrary SQL, shell/pager, GSS/KDC, custom crypto caller
or OTLP exporter workflow was introduced. Changes to those boundaries require
reassessment. Current CISA KEV data has no direct inventoried-CVE intersection;
this is not full alias expansion or proof of absent exploitation.

**Caddy TLS/IDNA GO-2026-7051 remains open.** Its native bytes and bundled Caddyfile
match the preceding review. The latest official Caddy release still lacks the
needed dependency update. The 0.1.7 publication acceptance applies only to that
release; no owner acceptance for publishing this exact 0.1.8 candidate is claimed.
See the [path assessment](../../security-native-triage-2026-12-15.md).

## Provider and acceptance scope

Discogs is opt-in and disabled by default, uses operator-owned credentials and
is documented for personal, noncommercial use. The
[current API terms](https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use)
retain separate content/image, freshness, attribution and use conditions. The
[implementation guide](../../discogs-provider.md) records the supported limits.
Source-code distribution does not transfer rights to provider content or approve
arbitrary commercial/public deployments. No provider catalog, credentials or
artwork payload was acquired for this qualification. Existing provider-review
limits, including pending TMDB clarification, retain their scope.

Hosted source delivery, anonymous image acquisition, exact-installer startup,
fresh HTTPS installation, the published **0.1.7 → 0.1.8** upgrade, publication
authorization and final public-download verification remain pending. There is no
new schema migration; the latest remains `20261127222703_AddSongs`.
Physical mobile, live provider/OAuth, recovery variations, infrastructure and
capacity evidence retain their recorded limits. No production server was updated.
