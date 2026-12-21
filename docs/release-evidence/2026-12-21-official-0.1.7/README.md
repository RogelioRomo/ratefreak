# Official 0.1.7 candidate review — 2026-12-21

Application tag `v0.1.7` identifies accepted main revision
`b57383e8c416ad248a52c5f2ac4b5c80bf81f76b`.
[Corrected staging run](https://github.com/RogelioRomo/ratefreak/actions/runs/50906813281)
passed all 15 release checks, including 67 unit, 246 provider-contract and 548
PostgreSQL integration tests: 861 passed, zero failures/skips. The immutable
candidate envelope and independent producer receipt were authenticated before
complete local archive hash verification.

## Source review

Complete serialized-layer comparison against published 0.1.6 found nine updated
Ubuntu packages in the API image (curl, Kerberos libraries, shadow utilities and
Perl). All 47 added native fingerprints match exact binary packages authenticated
by signed Ubuntu indices. Complete matching source descriptor/member closures,
binaries and index/signature evidence are retained. Initial acquisition receipts
keep their original candidate identity; exact current package/native comparisons
bind their reuse without relabelling those receipts.

Other third-party native payloads, fonts, WASM, migration-bundle third-party bytes
and original runtime license texts match the retained baseline. Semver 7.8.6 is
the only updated runtime npm package: its official JavaScript source archive
matches the lockfile integrity and the shipped original ISC license. The native
web source sidecar was rebound to the exact corrected image after checking all
unchanged source inputs, binary/profile identities and source hashes. Complete
source coverage for all five images passed the repository validator. Current
operator-source names remain reserved for the hosted source operation.

## Security scope

A network-isolated, resource-limited scan of every corrected image used verified
Grype 0.124.0 and the 2026-12-21 advisory database. The 1,465 repeated scanner
matches represent 234 component/advisory pairs, not confirmed application
vulnerabilities. Each pair has an individual disposition: 229 low practical risk
acceptances under the existing owner policy, three affected-component absences,
one compiled-branch exclusion and one open Caddy finding. Twenty-eight new pairs
received supported-configuration assessments; 206 previous pairs were reassessed
against exact current payloads and unchanged operator/authentication settings.
Current distribution/vendor records and remaining exposure are retained in the
[individual inventory](native-inventory.json).

Semver GHSA-rfgr-cjwv-66j6 is absent from the exact corrected web image scan.
The compatible official semver and Vite tooling fixes passed frozen installation,
lint, types, all 1,288 frontend tests, notices and production build locally;
package audit reported zero advisories. Official candidate verification repeated
the application and tooling checks on the corrected tagged revision.

Caddy TLS/IDNA GO-2026-7051 remains open. Its relevant native bytes and bundled
configuration match 0.1.6. Upstream master contains a fix, but the latest inspected
official Caddy release remains 2.11.9. Per the owner policy, no custom binary or
dependency override is introduced. On 2026-12-21 the owner explicitly accepted
this documented risk for publication of this exact 0.1.7 candidate. This does not
claim remediation, low practical risk, current deployment safety or new dynamic
coverage. See the [original path assessment](../../security-native-triage-2026-12-15.md).

Historical tests and decisions retain their recorded scope. Physical mobile,
real provider/OAuth, recovery variations, infrastructure and capacity coverage
remain bounded by the existing evidence. No production server was changed.

## Pending release gates

Hosted source delivery, anonymous five-image acquisition, exact-installer fresh
HTTPS installation and published 0.1.6 upgrade acceptance, stable publication
and anonymous final download/hash verification remain pending.

The first staged revision `fecf62439b57185c7bef3015fb6fd2dfa9cf5270` was not
published. After the security fixes, the owner explicitly chose to keep version
0.1.7 and authorized replacing its unpublished candidate tag. Its initial
candidate and review records remain preserved locally with their original scope.

The reviewed source intake contains **947 regular files**, **5,946,094,172 bytes**
in four bounded parts. Independent verification checked every member, part hash
and concatenated archive hash before draft upload. Exact uploaded asset IDs and
hashes are pinned in the [release inputs](../../releases/0.1.7-inputs.json).
