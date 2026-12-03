# Touch rating implementation plan

**Goal:** Complete the selected half-star touch accuracy item in `docs/specs/pwa-foundation.md`.

**Approach:** Preserve the existing five-star native radio group and add large minus/plus buttons around its numeric readout on narrow screens or devices with a coarse pointer. Ten 44px targets cannot fit in a phone-width star row; adjacent buttons provide precise half-star adjustment without expanding that row beyond the viewport. Existing mouse previews and keyboard radios remain available.

**Behavior:** Increment/decrement the selected score by 0.5 within 0–5. Start an unrated score at 0.5 with Increase; disable Decrease until a score above zero exists. Disable both during saving and disable the relevant button at each boundary. Buttons change only the editor's score, never submit the form. Touch enters never activate hover previews. Clear preview state when stepping so the readout and filled stars reflect the committed selection.

**Files:** `web/features/personal/components/star-rating.tsx`, corresponding CSS and tests. Record completion and verification in the PWA spec. Preserve existing uncommitted draft recovery work and keep the app stopped afterward.

- [x] Add failing tests for half-star stepping, boundaries, disabled state, preview reset, no form submission and touch preview behavior.
- [x] Implement accessible labeled buttons using existing icons, theme tokens and focus styles; minimum 44×44px targets. Show on widths up to 40rem or any coarse pointer, including touch laptops/tablets.
- [x] Run focused tests, lint/typecheck and verify real touch, keyboard arrows, saving, target sizes, themes and narrow/desktop layouts in Chromium. Review the diff and stop after relevant checks pass.

Verification completed as recorded in the PWA spec. Changes remain uncommitted alongside the preceding draft recovery work. The app remains stopped.
