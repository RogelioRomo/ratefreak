# Hosted build measurement and initial staging budget

The owner supplied the [numeric report](measurement.json) from successful
[run 46520690914](https://github.com/RogelioRomo/ratefreak/actions/runs/46520690914),
source `44ce6d424cdbbc257aa67092f6f7c64113b74b5a`. Public GitHub job metadata
independently confirms the run and every step succeeded. The numeric report was
copied from the signed-in summary, not obtained through the unauthenticated API.
Its sample count, phase minimum and initial-minus-minimum arithmetic agree.

Verification, five unofficial builds and archive exports took 1,261 seconds.
Sampled growth was 14,342,500,352 bytes (13.36 GiB), with 76,457,721,856 bytes
(71.21 GiB) free at the sampled peak. Image archives totaled 911,682,308 bytes
(869.45 MiB); installation source was another 10,635,972 bytes. These are measured
archive sizes, not registry transfer sizes or the small online installer size.
Images were discarded and are not accepted release artifacts.

## Initial planning envelope

[Historical footprints](historical-footprints.json) come from retained qualified
0.1.1 material metadata and regular-file sizes in its candidate, expanded
release and downloads. The flat source inventory contains 410 files totaling
3,297,504,451 bytes. That is the material files themselves, not recursive
expansion of every archive they contain. The recorded source-index SHA-256 binds
those indexed sizes to the historical release, not to any future candidate.

The [profile](initial-storage-profile.json) combines that history with the cloud
build peak. [Derivation](budget-derivation.json) spells out concurrent-copy
allowances. The source component is an initial storage allowance derived from
historical material/pack sizes; the actual new reviewed intake must still be
measured. Overlapping archive copies deliberately overcount. The policy adds
20% headroom, yielding 54,418,291,602 bytes (50.68 GiB) required free space at each
boundary. The run's observed starting free space exceeded that budget; future
jobs check their own available space and stop on shortfall.

This initial profile supports attempting a retained candidate build. It does
not establish final packaging, reviewed-source, operational, upgrade or recovery
qualification. Observe actual finalization peaks before declaring the runner
qualified for the complete release workload. No source or operational gate is
waived by this initial planning envelope.

## Candidate preparation

The existing public `v0.1.2` tag identifies `b4d2dbc`, before the measurement
workflow. Preserve it. The next candidate uses `0.1.3`; the latest published
stable release and intended qualification baseline remain `0.1.1`. Create its
new tag only after this preparation commit is integrated into main. No 0.1.3
image, source asset, registry envelope or final download exists yet.

First dispatch **Stage and publish approved registry images**, from main,
operation **stage**, tag **v0.1.3**, and paste the complete initial profile JSON.
Leave digest, approval and source-asset inputs empty for this first stage.
Retain the emitted immutable candidate digest and producer receipt. Review the
exact source/security evidence before source intake/finalization. A green stage
run alone does not produce qualified final downloads or authorize runtime image
publication.

The reviewed source intake is a separate pending input. Historical source packs
already total about 3.27 GB, while the current intake expects one tar.gz asset;
GitHub limits each release asset to under 2 GiB. Confirm actual intake size and
implement a bounded multi-asset intake if needed before uploading it. Do not
claim this unexecuted intake path is ready merely because the build fits disk.
See [GitHub release asset limits](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases).
