# Discogs album provider

Implemented for the owner's personal, noncommercial instance. Discogs is a separate
provider in discovery; MusicBrainz remains available for albums and songs. This is
an implementation of the published API obligations, not a negotiated license or a
guarantee that Discogs will approve every use. Recheck terms before opening the
instance to others, monetizing it, or expanding artwork use beyond personal viewing.

## Setup

Generate a personal access token in [Discogs developer settings](https://www.discogs.com/settings/developers).
A personal token is sufficient for this single-user, read-only catalog integration;
no consumer key/secret or user OAuth flow is needed. Configure the **API server**:

```text
Providers:Discogs:Enabled = true
Providers:Discogs:PersonalAccessToken = your private token
Providers:Discogs:Contact = your monitored email or HTTPS contact URL
Providers:Discogs:TimeoutMilliseconds = 6000
```

Use .NET user-secrets during development or the existing private deployment secret
store. Environment equivalents use double underscores, for example
`Providers__Discogs__PersonalAccessToken`. .NET does not automatically load `.env`.
Never put the token in source control, NEXT_PUBLIC variables, browser storage,
URLs, screenshots, or issue reports. Each independent deployment should use its
own credentials, without pooling keys to evade rate limits.

For the packaged self-host installation, install the token in the instance's
`runtime/api/discogs-token` file, owned by UID/GID 10001 with mode 0600. The API
entrypoint reads that private file only when enabled. Set the non-secret environment
variables `RATEFREAK_DISCOGS_ENABLED=true` and `RATEFREAK_DISCOGS_CONTACT` when running
the operator command, then recreate the API container. Optionally set
`RATEFREAK_DISCOGS_TIMEOUT_MS` (default 6000). The token is not interpolated into
Compose configuration. Provision it separately on a new host; ordinary data backups
do not supply provider credentials. No token has been configured by this change. Until configured and enabled, Discogs appears as an
unavailable option, and its public capability reports `enabled: false`.

## Catalog behavior

- `GET /database/search?type=master&q=...&per_page=20&page=...` supplies discovery.
  Enter artist and album title together in the search field to narrow results.
- `GET /masters/{id}` supplies authoritative preview/import details.
- Only albums are supported. A Discogs `master` integer ID is independent of a
  MusicBrainz release-group UUID; existing imports and opinions are not rewritten
  or automatically merged. Searching both providers can produce separate entries
  for the same album. MusicBrainz fallback is an explicit provider choice.
- We retain only title, artist credit, first-release year and the source identity.
  A year stays a year; no January 1 date is invented. Cover URLs from search results
  and primary master images load directly from `https://i.discogs.com` in the browser.
  The server never fetches, proxies, optimizes or caches image bytes. Raw JSON,
  tracklists, user data, marketplace fields and provider ratings are not retained.
  Missing or invalid URLs use the ordinary missing-cover fallback.
- Requests use HTTPS, a unique RateFreak User-Agent with the configured contact,
  and an Authorization header. Redirects are disabled. Authorization and
  User-Agent headers are redacted in HTTP logs. Responses have a 1 MiB / depth-32
  bound and strict mapping; no credentials are returned through capabilities.
- One process-wide bounded queue paces request starts at least 1.1 seconds apart.
  HTTP 429/503 and Retry-After create a shared cooldown; exhausted remaining quota
  also pauses requests. Never run multiple instances behind a shared identity/IP
  without coordinating their rate budget. This implementation targets one instance.

## Freshness, retention and attribution

The [API terms](https://support.discogs.com/hc/en-us/articles/360009334593-API-Terms-of-Use),
checked 2026-12-30 (page last updated 2025-05-27), identify core metadata as CC0 but
also impose API storage, freshness, attribution and commercial-use conditions.
Images have separate restricted-data terms, are not CC0, and remain subject to their owners’ rights. This implementation supports personal, noncommercial viewing through direct image URLs. User and marketplace data remain excluded.

Search and detail responses are cached in bounded process memory for five minutes.
Expired entries are swept every minute. Imported provider fields are renewable
snapshots, with their actual upstream fetch time preserved across cache hits:
refresh starts after three hours, and fields expire at four hours. This leaves a
margin before the terms' six-hour display limit. A one-minute worker refreshes
bounded batches, backfills cover URLs for older imports, and clears expired fields, authoritative removals and disabled
provider content. Startup and stored-catalog HTTP reads also enforce cleanup;
failed startup reconciliation blocks stored-catalog traffic.

Expiry replaces the provider title with `Unavailable Discogs album` and clears
metadata, description, artwork and release date. Local IDs, Discogs identity,
ratings, reviews, tracking records and collection memberships remain. A later
successful refresh repopulates the same local item. Browser query caches also
clear expired snapshots, including while offline and when resuming a suspended
tab. Provider-derived titles are excluded from account-data archives, while users'
records and local item IDs remain exportable.

Source links beside provider data say `Data provided by Discogs.` and link to the
exact master page without `nofollow`. The Credits page carries the required
non-affiliation/trademark disclaimer. RateFreak's MIT source license does not
license Discogs content. Backups are private operational copies, not redistributable
catalog dumps; restored instances must reconcile before serving catalog traffic.
No bulk download, scrape, dataset export, marketplace bypass or paid API access is
implemented. Only the browser requests Discogs artwork directly; no server-side image downloader or cache is used.

## Validation

Contract tests use synthetic JSON/HTTP fixtures without real credentials. They
cover identity, headers, payload minimization, malformed data, cooldown and cache
age. PostgreSQL integration tests cover expiry, refresh, source removal, disabling
and preservation of user records. Web tests cover provider selection, exact-source
attribution and nested browser-cache expiry. Live API latency, real search coverage
and token validity still require an operator-configured token.

Verification on 2026-12-30: 1,296 web tests, 274 provider contract tests, 50 focused
integration/readiness tests, 67 unit tests and 84 deployment tests passed. API and
production web builds, web lint/type checking and whitespace checks passed. The
first full integration run exposed a new fixture error (fixed) and a timing-sensitive
MusicBrainz congestion failure; all affected tests passed in the focused rerun.

Direct-cover follow-up: 1,310 web tests, 288 provider contracts and 51 focused
integration tests passed, including older-import cover backfill. Lint, type checks
and the production build passed. Live Discogs JSON checks confirmed direct CDN
URLs for search results, previews and the existing imported album; image bytes
were not fetched by the verification script or application server.
