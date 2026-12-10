# Identity and runtime security update — 2026-12-10

This change adopts the vendor fix for
[CVE-2026-136581](https://github.com/advisories/GHSA-47j5-f64q-w7xc), replacing
a proposed advisory exception. No NuGet audit suppression is applied.

ASP.NET Core and Entity Framework package references and the EF tool are updated
to 10.0.16. The API and maintenance images select ASP.NET Core 10.0.16 and SDK
10.0.405 through exact Microsoft registry digests. Both final images consume the
same patched framework payload; updating the host runtime alone would not
replace the container runtime.

The runtime manifest index is
`sha256:e4f02c02f087efd118ac2d279306df7ef2c686945dd9e42e53a5666564830cd7`;
its Linux amd64 manifest is
`sha256:f0dc895284a838b8b097657afb60a5daa7432b988f9e9aa173d01b4a672e18b5`.
The SDK manifest index is
`sha256:aff8e56307cc2389d1b07d60a2d9512402361d445be6e24630e1edf89ae50bcd`.

The runtime was pulled by digest and inspected through a stopped container,
without executing it. Both shared framework version markers identify 10.0.16
and source commit `70751fcf866e05a69b085a8d9e233b5da81aef80`.
The complete original in-image notices and runtime/ASP.NET source notices from
that exact commit replace the previous supplement. MIT license and ASP.NET
notice text remain unchanged. Runtime notices change, including updated Unicode
attribution and additional ICU license text; the complete vendor text is retained.
The supplement index pins the new text and marker hashes. Native Skia evidence
is unchanged.

These changes require a new application candidate and image-bound source review.
The earlier frozen v0.1.4 tag, source intake, published image identities and
candidate receipts are preserved and do not qualify these changed artifacts.
No stable publication, installer acceptance or production deployment is claimed.
Full CI, candidate/source qualification and fresh/upgrade acceptance remain
required before publishing the updated application.

## Local verification

Package and EF tool restore passed with audit enabled. The Release API build
passed with zero warnings/errors. Notice collection covered36 packages with no
missing licenses;20 compliance and316 release-tool tests passed. Full application
CI and account/integration acceptance remain pending.

ASP.NET OpenApi10.0.16 requires Microsoft.OpenApi>=2.13.0 and<3.0.0,
so the direct reference moves to2.13.0. EF Design also selects Newtonsoft.Json
13.0.4 transitively. Fresh source closures for these exact versions and the
changed framework commit remain mandatory during candidate source review.

## Release qualification follow-up

The earlier pending statements describe the initial local update stage. Official 0.1.5
candidate verification, complete source closure, anonymous image acquisition,
exact-installer fresh HTTPS and the genuine v0.1.3 upgrade subsequently passed. Version
0.1.5 is public and latest; all published asset hashes were verified anonymously. See
the [completed release
evidence](release-evidence/2026-12-10-mobile-security-release/README.md). The server was
not deployed or updated by this work.
