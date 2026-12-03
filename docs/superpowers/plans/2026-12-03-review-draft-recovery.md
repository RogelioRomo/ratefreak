# Review draft recovery implementation plan

> Execute inline with superpowers:executing-plans, using failing behavioral tests before implementation.

**Goal:** Implement the selected draft-recovery item in `docs/specs/pwa-foundation.md`.

**Architecture:** A small browser-storage module owns versioned, account/title-scoped review drafts. ReviewForm offers explicit restore/discard and persists only user edits. Existing session transitions clear drafts and invalidate mounted writers before private queries are replaced.

**Tech stack:** Existing React, TypeScript, CSS Modules, localStorage and Vitest. No dependencies or backend changes.

## Constraints and decisions

- Persist only review text, spoiler flag and saved-review revision; never credentials or recovery codes.
- Device-local recovery across reload/navigation; no offline submission or automatic replay.
- Restore into the current editor only by explicit choice; never automatically replace a newer saved review. Explain when the saved review changed.
- Unresolved recovery disables editing until Restore or Discard, preventing accidental overwrite of the recoverable draft.
- Successful save/delete, explicit discard and loading a conflict's saved review remove the draft. Failed writes retain it.
- Logout, expiry and account replacement remove drafts; initial session discovery retains only the verified account's drafts. Stale mounted forms cannot recreate cleared storage.
- Storage unavailable/corrupt: preserve ordinary editing, show honest recovery status, never claim persistence succeeded.
- Keep the supplied checkout, leave changes uncommitted and keep the app stopped after verification.

## Review focus

Cross-account visibility; pending writes during logout; failed saves; saved-review changes between visits; storage access/quota failures.

## Tasks

- [x] Add failing storage tests for scope, malformed records, limits, storage failures and stale writers; implement the storage boundary.
- [x] Add failing form tests for explicit recovery/discard, changed saved reviews, failed/successful writes and unavailable storage; integrate recovery without altering existing review conflict handling.
- [x] Add failing session transition tests for logout, replacement and initial discovery; wire cleanup and cross-tab identity signals.
- [x] Run focused tests, full frontend suite, lint, typecheck and production build. Review the diff and record verification in the PWA spec.


## Execution record

Implemented inline in the supplied checkout. Independent review found older-tab
cleanup could delete newer drafts, failed discard could claim success, and delayed
account replacement could delete the new account's draft. Added failing regression
tests, fixed all three cases, and verified the complete suite/build and Chromium
journeys. Final verification details are in the PWA spec. Changes remain
uncommitted; the temporary server is stopped.
