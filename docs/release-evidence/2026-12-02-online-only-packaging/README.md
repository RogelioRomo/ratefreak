# Online-only v0.1.2 draft qualification

Completed 2026-12-02. The online-only implementation is integrated into `main`.
This records the completed **historical draft phase** and its original authorization scope.
The owner subsequently authorized publication and runtime retirement; see the
[final publication and anonymous download evidence](../2026-12-02-online-only-publication/README.md).
Frozen JSON snapshots below retain their original draft flags.

| Proof | Result |
| --- | --- |
| Retained sources verified/uploaded | [Run 46995102715](https://github.com/RogelioRomo/ratefreak/actions/runs/46995102715), passed |
| Small publication + anonymous five-image CLI acquisition | [Run 46996455956](https://github.com/RogelioRomo/ratefreak/actions/runs/46996455956), passed |
| Authenticated draft source downloads + exact CLI startup/HTTPS | [Run 46998258047](https://github.com/RogelioRomo/ratefreak/actions/runs/46998258047), both jobs passed |
| Final GitHub draft installer download | Hash and archive closure match the qualified bytes |
| Focused local tests | 282 release-tool tests; 111 self-host tests passed |

The installer is `ratefreak-0.1.2-linux-amd64-online.tar.gz`, **3,821,120 bytes**,
SHA-256 `ba953ce85d78ebc3e4d63ccc1b4fae0e3b8221173b2613c2dc26faa7759c1998`.
The five runtime images are additional downloads. The source gate downloaded and
hashed **3,274,838,595 bytes** in 66.502 seconds, including all seven unchanged
packs, the original index and matching current tooling source/metadata. Each
payload was deleted after verification; no source recompilation/repacking ran.

Routine publication consumed a 5,015,076-byte source metadata envelope. Its
archive-packaging phase took 0.263 seconds; full publish job took 62 seconds,
including admission, transfer and immutable staging. Anonymous acquisition took
66 seconds. The fresh startup journey took 63.091 seconds after input restoration;
the full startup job took 80 seconds. These are observed runs, not a throughput
or future capacity guarantee. No broad app CI, image rebuild or local application
container was run for this change.

## Exact identities and assets

- [Completed hosted acceptance](online-packaging-acceptance.json): exact installer,
  operator, source receipt, five image maps, live results, timings and provenance.
- [Final draft asset inventory](final-draft-assets.json): 21 assets, including 18
  current contract assets and three preserved historical source-intake parts.
- [Final draft download proof](final-draft-download-verification.json): authenticated
  download/hash and archive-closure checks for the four new small final assets.
- [Retained source inventory](source-retention.json): original seven-pack/index,
  image and historical evidence identities; every retained pack remains unchanged.
- [Implementation review and decisions](implementation-review.md): local review,
  boundaries, fixes and decisions. No reviewer agents were used, as requested.
- [Local rehearsal](native-packaging-rehearsal.json): earlier exact-commit rehearsal,
  distinct from the final hosted installer. It is not substituted for live proof.

The completed source envelope is
`sha256:2afd4b05179b9865eaa59c4356022ffd58c2b363f3dbc01d15f6c0958116f2b2`.
Its receipt SHA-256 is
`a1a3da3bcb8af2685c50e2db9e88cd1c37af19bdabbfc51ae803e820ae49c204`.
The final publication is
`sha256:98f63e30eb06ff1bf739634fb28cf47f0f50f60dbeec334f918c1c08fd467c46`.
Operator source is the trusted source job's exact commit `287d928916a12a70d7986c13fe01e4d5c8cea84f`;
final acceptance orchestration is commit `c30f0bd5ba4cda433c68139da1379132fb8f6569`.
Later harness-only fixes did not change exported installer/source bytes.

The uploaded `packaging-qualification.json` is the immutable static binding
sidecar, whose scope explicitly precedes hosted testing. The separate uploaded
`online-packaging-acceptance.json` records actual successful hosted qualification
of those exact bytes. It remains outside the closed installer/publication tree,
so no frozen document or inventory is rewritten to attach later evidence.
`SHA256SUMS` covers the installer/static sidecar and shared source metadata;
`SOURCE-SHA256SUMS` covers the separate source delivery. The final inventory
additionally records the hosted receipt's hash.

## Retained evidence and limits

Application revision `b4d2dbcc753cd3b3e5c276b7c9d738a4c6b2e2e3`, migration
`20261127222703_AddSongs`, tag, all five public digests, eight runtime-file
identities and all seven source-pack byte identities remain unchanged.
Original fresh/browser/recovery run `46978773377` and upgrade run `46977979852`
retain their original app/operator scope. Focused tests prove moved helpers,
all-five refusal/selection and backup producer identity; the new hosted gate
proves the changed installer. The broader browser/provider/recovery matrix was
not automatically repeated.

Attempt `46997273802` passed exact startup but failed before source downloads
because its read-only token could not list the draft. The corrected workflow
isolates authenticated source GETs into an owner/public/main guarded job with
ephemeral draft-visibility permission. Its subsequent application job remains
read-only. No persistent account-token secret was stored. Both corrected jobs
passed, and disposable stacks were removed.

Anonymous permanent source URLs/hash closure subsequently passed after
owner-authorized publication; see the final publication record above. A genuine online-to-online upgrade needs
two real released versions. Docker storage-backend, live-provider, capacity and
recovery matrix coverage retains its original recorded limits; the new gate did
not enumerate an additional backend matrix. The existing measured capacity guard
passed; these jobs did not produce a new sampled peak-capacity study.
