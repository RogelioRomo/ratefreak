# PWA foundation

Implement the first pass accepted after the frontend/mobile review: make RateFreak
installable and give installed users a useful recovery screen when disconnected.
Keep the existing Next.js App Router, CSS Modules, authentication and editorial theme.

## Approach

Use native manifest metadata and a small dependency-free service worker. The worker
embeds a self-contained offline document and uses the network for every application
request. It never stores API responses, private artwork, rendered pages, RSC payloads
or account data. This deliberately favors privacy and predictable recovery over a
general-purpose caching library or an offline database. Full offline browsing,
queued writes, bottom navigation and draft persistence belong to later passes.

The manifest uses `/` for its stable id, start URL and scope, `standalone` display,
the existing dark background, and branded regular/maskable icons. Preserve zoom.
Add safe-area support to the shared shell and synchronize browser chrome with the
selected theme. Show installation help from the footer, use the browser prompt
only when offered, and hide the control in installed mode.

Register only in production, outside installation/session gates. Register failures
must not interrupt ordinary browsing. A failed same-origin GET document navigation
gets an offline page with a retry link to the requested location. Requests under
`/api/`, writes, cross-origin requests and non-document requests pass through.
HTTP error responses retain their normal server behavior.

Updates wait until the user explicitly chooses to refresh. Explain that they
should save their work first. Never reload other tabs automatically. Network
status messages explain connectivity without promising that a save succeeded.

## Implementation plan

- [x] Add behavioral tests for worker request isolation, offline recovery, lifecycle
  and explicit activation; watch them fail, then implement worker and route.
- [x] Add manifest and reproducibly generated SVG/PNG/ICO icons; verify sizes.
- [x] Add tested installation help, connection feedback and deliberate update UI;
  wire outside setup gates and add safe-area/theme integration.
- [x] Run the full frontend suite, lint, typecheck and production build. Exercise
  production service-worker/offline behavior and narrow/desktop layouts in Chromium
  where the environment permits. Record real-device acceptance still outstanding.

Work in the supplied clean checkout. Keep changes reviewable and uncommitted.

## Remaining frontend/mobile plan

The PWA foundation, loading/404 pass and mobile navigation pass are implemented.
Durable draft recovery and installed-device acceptance remain planned.

### 1. Mobile navigation and return journeys

- [x] Add persistent access to Home, Catalog, Library, Collections and More on
  phones, preserving the desktop navigation and accessible active states.
- [x] Preserve validated return destinations, submitted search/category filters,
  pagination and scroll position across catalog, library and provider detail trips.
  Direct links need a useful fallback destination.
- [x] Reduce mobile scrolling before library results and title actions: retain
  visible search, collapse secondary filters and bring library/rating actions
  closer to the title. Preserve the existing visual identity.

### 2. Not-found pages, loading states and skeletons

Baseline before this pass: there were no custom App Router `not-found.tsx`, `loading.tsx`
or `error.tsx` files. Shared `LoadingState` rendered a text status in a bordered
surface. The implementation extends the existing feedback components and keeps
client-query pending/error handling alongside route fallbacks.

- [x] Add a branded global `web/app/not-found.tsx` for unknown routes, with a clear
  explanation and working Home/Catalog recovery links. Reuse the application shell
  without duplicating navigation, main landmarks or nested shells. Verify direct
  unknown URLs return HTTP 404; a client-rendered missing view alone cannot change
  the initial document status, and streaming behavior must be checked in production.
- [x] Standardize missing-resource views for catalog titles, provider previews,
  collections/entries, profiles and review discussions. Offer context-specific
  return links; distinguish missing resources from offline, expired sessions,
  forbidden access, rate limits and server failures. Preserve the API's existing
  visibility rules and avoid revealing whether an inaccessible private item exists.
- [x] Introduce small shared skeleton primitives and layout-specific compositions
  in `web/components/ui/` and the owning feature folders. Match real artwork ratios,
  text blocks, list/grid geometry and responsive layouts to reduce layout shifts.
  Prioritize catalog/discovery results and title details, then library/history,
  collections, profiles, feed, notifications and discussions.
- [x] Add route-level `loading.tsx`/Suspense fallbacks where they cover actual route
  work. Also replace appropriate client-query initial loading branches: route files
  alone do not cover requests started in mounted client components. Keep page
  headings, navigation and filters available while their results load.
- [x] Separate first load, background refresh, pagination/load-more and saving.
  Show skeletons for absent data; retain usable content during eligible background
  reads with a quiet refresh indicator. Preserve query/identity/visibility guards:
  never show another account's data or old results as if they match new filters.
  Keep editors mounted and preserve drafts/focus wherever access remains valid.
- [x] Make skeleton decoration `aria-hidden`, announce one meaningful loading
  status per region and apply `aria-busy` to the region being updated. Skeletons
  must not be focusable or imitate working controls. Respect reduced motion, use
  existing light/dark tokens, and avoid artificial waits or flicker on fast loads.
- [x] Keep empty results, missing content, recoverable fetch errors and unexpected
  render errors distinct. Preserve contextual Retry actions and add appropriately
  scoped App Router error boundaries for render failures. A retry must not silently
  replay a write whose outcome is unknown. Never leave an error behind a skeleton.
- [x] Run automated and Chromium checks for delayed initial responses, background
  refresh, next-page/load-more,
  404/401/403/429/500 responses, offline/reconnect, and a rejected write. Check both
  themes, narrow/desktop widths, keyboard focus, live-region structure and reduced
  motion. Physical-device and assistive-technology acceptance remains below. Confirm setup/session transitions and unsaved
  reviews survive the changes according to their existing access protections.

### 3. Draft recovery and installed-device acceptance

- [ ] Add deliberate review-draft recovery scoped to account and title, with clear
  discard behavior and cleanup on logout/account changes. Keep credential and
  recovery-code material out of persistent draft storage.
- [ ] Improve touch accuracy for half-star selection while preserving keyboard and
  screen-reader support.
- [ ] Validate the complete journeys on physical iPhone/iPad and Android devices:
  installation, safe areas, virtual keyboards, back gestures, deep links, OAuth
  returns, slow/interrupted connections and updates with unsaved work.


## Verification — 2026-12-03

- Full frontend suite: 131 files / 1,125 tests passed (`pnpm exec vitest run`).
- Lint, Next route type generation, TypeScript checking, direct production build
  (`pnpm exec next build`) and `git diff --check` passed.
- Existing ignored `.build-identity.json` declares `0.1.0-dev.1`, unlike `VERSION`
  (`0.1.2`), so standard pnpm lifecycle hooks fail before running tests/build.
  Direct commands bypassed those hooks; that artifact was left untouched.
- Sandbox filesystem/process restrictions caused failures in existing artwork
  tests and Next's TypeScript subprocess; the full suite and build passed outside
  that sandbox. No application protections were changed.
- Production Chromium with fixture APIs: eight width/theme checks
  (320/390/768/1440px, light/dark) fit without horizontal overflow. Verified manifest,
  Apple icon, worker headers, theme-color synchronization and mobile menu.
- Real worker: offline `/library?q=film` returns recovery, retry preserves the URL,
  API requests fail normally while disconnected, and Cache Storage stays empty.
- Real worker update through a temporary local proxy: first installation stays
  quiet; both tabs offer a new version; choosing refresh reloads only that document
  once; the other tab retains unsaved textarea content. Document-load counters
  distinguish actual reloads from Next.js same-document history events.
- Browser inspection found the first-install update-notice race. A regression test
  failed before the fix and passed afterward; final suite/build and browser checks
  include that fix. Independent code review found no actionable issues.
- Temporary scripts, JSON results and inspected screenshots are under
  `/tmp/ratefreak-pwa-browser/`, not durable release artifacts.
- Still required for release: physical iPhone/iPad and Android installation,
  standalone safe areas/keyboard behavior, real OAuth returns and HTTPS ingress.

## Loading/404 implementation verification — 2026-12-03

- Added branded root not-found and route-render error recovery, eleven route loading
  compositions, static accessible skeleton layouts, contextual missing-resource
  feedback and read-error feedback for session/access/rate/network/server failures.
- Updated mounted client-query loading branches in catalog/discovery/details,
  library/history, collections/entries, profiles, feed/recent ratings,
  notifications, reviews and discussions. Session/setup checks retain compact
  text status feedback. No placeholder data crosses account/filter query keys.
- Background reads keep existing content; pagination appends to the feed without
  hiding earlier entries. Title, library-status and profile-report drafts/focus
  survive transient read failures. Missing/access-denied content is concealed.
  Existing discussion and collection editor protections remain in place.
- Full suite: **133 files / 1,155 tests passed** via `pnpm exec vitest run` outside
  the sandbox. Lint, direct production build (including TypeScript), standalone
  `tsc --noEmit`, and `git diff --check` passed. The pre-existing build-identity
  lifecycle-hook mismatch described above still requires direct commands.
- Independent review identified library/profile draft loss on transient read
  errors and a collection loading announcement within a busy ancestor. Regression
  tests reproduced the draft losses; fixes pass. Busy attributes now leave initial
  loading announcements outside busy ancestors.
- Production Chromium with fixture APIs: 15 delayed-loading cases across nine
  surfaces, including catalog/detail at 320px and 1440px in both themes. No
  horizontal overflow, animated skeletons, loading-status busy ancestors or page
  errors. Four direct unknown-route checks returned **HTTP 404**, rendered the
  branded recovery links and retained exactly one main landmark.
- Resource missing views still follow client API reads and do not change the
  initial document status. A streamed not-found response can retain HTTP 200;
  route-level not-found checks need to happen before streaming for server 404s.
- Inspected phone/desktop loading and 404 captures. Temporary browser fixtures,
  captures and results live under `/tmp/ratefreak-pwa-browser/`; they are not
  durable release evidence. Impeccable's detector reported no findings in the
  shared loading/recovery UI.
- Remaining acceptance: physical iOS/Android devices, real screen-reader
  announcements and perceived layout stability with production-sized datasets.
  Offline/reconnect service-worker checks from the foundation pass remain valid;
  this pass leaves the worker unchanged. No writes are automatically replayed.


## Mobile navigation implementation — 2026-12-03

The existing mobile menu remains the account/secondary navigation destination,
opened by More in a five-item bottom bar. It uses the same 36rem breakpoint as the
header, existing Tabler icons, native dialog, theme tokens and account actions.
The footer and focused/anchor destinations reserve bottom safe-area space.
Desktop navigation stays in the header.

The return journey uses explicit, validated list URLs rather than relying on an
arbitrary previous history entry. Existing catalog, library and discovery parsers
validate submitted filters. Result links carry that URL; details offer a contextual
return link and a useful direct-link fallback. Review pagination and login also
preserve the validated source. A bounded in-memory map restores result scroll and
focus once data is available. It is per-tab and intentionally disappears on reload;
URL filters remain available after reload or opening a new tab.

Mobile library search and submission remain visible while status/type/sort are
collapsed behind an accessible disclosure with the active count. Desktop shows
all filters. Compact title artwork and a jump to tracking/rating/review actions
reduce scrolling; importing precedes long provider descriptions. Existing editors
stay mounted and existing account/access guards continue to control them.

Implementation choices: continue in the supplied checkout so the user's preview
uses these changes; leave this pass uncommitted. Use explicit URLs and ephemeral
scroll state instead of persistent navigation storage. Draft persistence remains
the separate next pass, with physical-device acceptance still outstanding.

### Verification

- Full frontend suite: **135 files / 1,198 tests passed**. After the final equivalent
  validation cleanup, 67 navigation/auth tests passed again. Production build
  (including TypeScript), lint and diff whitespace checks passed.
- Chromium production build with fixture APIs: eight width/theme cases at
  320/390/768/1440px, dark/light. Checked no horizontal overflow, desktop/mobile
  navigation visibility, active route, dialog Escape/focus restoration, collapsed
  mobile filters and visible desktop filters, and footer clearance above the bar.
- Catalog, library and discovery result trips preserve submitted filters and pages,
  restoring exact scroll positions after results load. Checked browser Back,
  review pagination, title login, provider login, direct-link fallback, and the
  mobile shortcut to tracking/rating/review forms. No browser page errors.
- The first browser Back assertion ran before detail navigation committed. An
  isolated trace reproduced the timing problem; waiting for the specific title
  heading confirms the original and restored scroll positions match exactly.
  No application workaround was added for the test race.
- Independent review found the More control's accessible name omitted its visible
  label, and review pagination/title login dropped browsing context. Fixed the name
  and both return paths; regression tests failed before the fixes and pass after.
- Inspected phone captures in both themes, including title actions. Browser fixture
  scripts, traces and captures are temporary under `/tmp/ratefreak-pwa-browser/`.
  Physical iOS/Android keyboards, gesture navigation and assistive technology still
  require real-device acceptance. The service worker and offline behavior are
  unchanged by this pass.
