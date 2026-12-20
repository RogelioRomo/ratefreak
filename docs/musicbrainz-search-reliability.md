# MusicBrainz search reliability

Implemented on `fix/musicbrainz-search-reliability`, following the owner's
2026-12-20 request. This update adds no new provider, dependency, schema, or stored
catalog identity.

## Diagnosis

The reported UI message, “Provider unavailable. Please wait a moment before
trying again.”, previously represented more than one failure:

- `MusicBrainzMediaProvider` used a singleton gate's nonblocking `TryEnter`.
  If another uncached operation was active, a request failed immediately with
  `Unavailable` and `Retry-After: 1`, without attempting HTTP access. The frontend
  rendered the reported message for that combination.
- Genuine HTTP 503 responses also set the provider's shared cooldown and could
  produce that same message. Existing local HTTP-client logs contain real
  MusicBrainz 503 responses as well as successes. Logs were inspected for status
  codes and event templates without copying queries or maintainer contact.

The regression test
`Overlapping_operations_wait_instead_of_reporting_an_upstream_outage` failed
against the original implementation because the second operation had already
failed while the first request was pending. It passes after bounded admission.
This demonstrates a local defect, but does not attribute every historical user
error to that defect or establish that MusicBrainz is consistently available.

## Search behavior

The MusicBrainz form has separate Artist and Title fields. Either can be used
alone; both together narrow results using `AND`. Each field allows up to 200
characters without control characters. Title searches target `recording` for
songs and `releasegroup` for albums. Album queries retain `primarytype:album`.
Both values are escaped as quoted search literals, then URL encoded; user text
cannot close a literal and introduce another search clause.

The application API retains `q` for the title and adds an optional MusicBrainz-only
`artist`. Both empty is invalid. Old title-only URLs remain accepted; their title
now searches the title field rather than an OR across title and artist. Users
searching an artist should use the Artist field. The browser proxy, login return
validation, pagination, client query keys, and server cache all preserve and
separate artist values. Blank/omitted artists normalize to the same cache key.

The indexed-search fields and AND syntax are documented in the official
[MusicBrainz search reference](https://musicbrainz.org/doc/MusicBrainz_API/Search).

## Request admission and failures

The gate admits one active operation plus at most three waiters. A waiter has a
two-second budget and honors caller cancellation. Once admitted to the active
slot, the existing upstream operation timeout begins; the default six seconds
plus the maximum local wait fits within the web proxy's ten-second deadline.
Custom long upstream timeouts can still exceed that proxy deadline and should
be configured accordingly. All attempts retain at least one second between
request starts, including the existing single transient retry. The shared
Retry-After cooldown is preserved. Limits remain process-local; shared egress
across multiple instances still needs coordinated pacing.

Queue overflow or expiry produces `Busy`, HTTP 503, `Retry-After: 1`, and problem
type `urn:ratefreak:provider-busy`. The UI says “Search is busy.” Upstream
throttling retains HTTP 503/Retry-After with problem type
`urn:ratefreak:provider-rate-limited`; the UI says “Provider is busy.” Network
failures and upstream timeouts remain errors rather than fabricated empty pages.

MusicBrainz documents both per-IP throttling and global overload as causes of
HTTP 503. See its [rate-limit guidance](https://musicbrainz.org/doc/MusicBrainz_API/Rate_Limiting).

## Operator diagnostics

The existing request trace scope correlates these messages with the API request:

- `MusicBrainz request rejected by the local queue before upstream access.`
  means capacity or local wait exhaustion, not an HTTP response from MusicBrainz.
- `MusicBrainz upstream returned HTTP {StatusCode} on attempt {Attempt}.`
  records actual upstream failures, including the first attempt before a retry.
- Connection-failure and upstream-budget messages distinguish transport failures
  from local admission failures.

New messages exclude search text, contact values, exception payloads, and upstream
response bodies. Cancellation and rejected/expired waiters release admission
capacity. No unbounded queue or automatic browser retry loop is added.

## Verification

Provider contract tests passed 246 tests (245 in the full suite plus the subsequent
diagnostic regression). The focused frontend suite passed 97 tests;
API/search/import integration passed 56 tests, including the existing PostgreSQL
import and identity tests. TypeScript,
ESLint on changed files, and whitespace checks passed. Provider tests cover both
field construction, artist cache isolation, overlapping requests, queue overflow,
wait expiry/cancellation, per-operation deadlines, shared cooldown, transient
retry, normalization, and bounded responses.

A temporary console check outside the repository called the actual updated
adapter with the existing configured maintainer contact (not copied here).
Two read-only searches for Pink Floyd were made sequentially: song title `Time`
returned 20 results and 19 pages in approximately 2.5 seconds; album title
`The Dark Side of the Moon` returned four results in approximately 1.7 seconds.
Each operation received HTTP 503 and then HTTP 200 on its retry. This verifies
real response mapping and the narrowed query, and independently confirms current
upstream 503s. It does not establish an availability guarantee or identify the
cause of each historical error. No user records were imported by that check.
