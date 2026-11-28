# Docker storage maintenance review — 2026-11-28

Status: owner approved the exact 53-image cleanup; removal completed and preservation checks passed. Baseline reuse and cache policy remain proposals.

The release handoff's commit/merge/feature-branch cleanup is already complete:
main is `77cadb8`, the initial working tree was clean, and the frozen source clone
is detached at its preserved revision. No new tests or builds were run.

## Approved cleanup result

The owner replied “Yes approved” to removal of the 53 listed historical images.
Rechecked every image ID/tag, all current container references and live release/
baseline identities before removal, with per-image checks during the operation.
Removed exactly the approved 53 tags using `docker image rm --no-prune`, without
force or broad pruning. All 53 approved identities are now absent; all other
image IDs and tags remain unchanged. Containers, mounts and volume names match
the pre-cleanup snapshot; all 15 protected IDs remain present. The final release
manifest hash is unchanged. No tests, builds or product-code changes.

Docker's reported image count fell from 96 to 43 and reported image storage from
48.5 GB to 23.93 GB (a 24.57 GB reduction in image accounting, not a measurement of
filesystem free space). Build cache remains 82 records / 8.688 GB. Volumes and
containers retain the same counts and reported sizes. No cache pruning or daemon
configuration changes were performed.

The [cleanup receipt](release-evidence/2026-11-28-storage-maintenance/approved-removal.json)
records the exact successful removals, preservation checks and before/after usage.
The full command output receipt is preserved privately beside the raw cache
inventory. The retained [artifact readback receipt](release-evidence/2026-11-28-storage-maintenance/artifact-preservation.json)
records all 21 release artifact hashes verified before this cleanup; removal
commands do not modify those files.

## Original storage and preservation snapshot

Fresh Docker snapshot:

```
TYPE            TOTAL     ACTIVE    SIZE      RECLAIMABLE
Images          96        1         48.5GB    41.26GB (85%)
Containers      3         1         118.8kB   32.77kB (27%)
Local Volumes   23        3         772.2MB   620.5MB (80%)
Build Cache     82        0         8.688GB   6.572GB
```

These are Docker's reported figures, not promised recovery. Shared layers mean
image sizes and cache usage cannot be added to estimate recovered disk space.
The snapshot has 96 image identities: 15 protected, 53 historical project trial
or proof images proposed for removal review, and 28 held for classification.
Every protected image ID is present. All 53 proposed images have no container
references at snapshot time; this must be checked again before removing tags.

The only running container is the developer `ratefreak-postgres-1`. Two historical
acceptance containers are stopped. All three refer to a protected PostgreSQL
image. Preserve every container, volume, developer image, baseline set, original
candidate and final five-image release. Keep frozen source, source archives,
Git bundle, original proof and release artifacts on disk.

The exact IDs, tag names, classifications and container references are in
[inventory.json](release-evidence/2026-11-28-storage-maintenance/inventory.json).
Private raw builder-cache records remain under
`.local/stable-qualification-2026-11-27/storage-maintenance-2026-11-28/`.
This is a dated snapshot, not an executable deletion allowlist.

## Confirmed causes

Historical trial/security/proof tags remain after disposable container cleanup.
`deploy/release/prepare.py:baseline_images` exports the same initial source revision
and invokes three Docker builds whenever finalization omits `--baseline-bundle`.
The existing stable-bundle path validates/loads the supplied bundle instead.
No change is needed to the already completed frozen finalization.

Both historical acceptance baseline IDs and the finalizer's newer baseline IDs
are retained; they differ despite representing the same baseline source. A tag
or revision alone therefore cannot establish that a rebuilt image has the same
bytes as a previously accepted baseline.

The current builder is the default Docker driver. Its cache records are
builder-wide and do not establish exclusive project ownership. Daemon GC policy
has not been inspected; there is no evidence that GC is disabled.
[Docker's GC documentation](https://docs.docker.com/build/cache/garbage-collection/)
describes periodic age/size policies and driver-dependent configuration.

## Proposed next work

Recommended: scoped historical-image cleanup plus validated baseline reuse.
Cleanup alone leaves repeated baseline builds in place. Changing the shared
builder's daemon-wide GC settings has broader effects and is deferred.

1. **Completed with owner authorization.** Original removal procedure: re-inspect each of the 53 proposed image
   IDs and every tag below, and re-read all container references and retained
   release/baseline identities. Stop on drift, daemon failure, new references or
   a protected identity. Remove only approved tag names without force or broad
   pruning; retain the before/after receipt and measure actual storage change.
   Docker distinguishes removing a tag from deleting an image with remaining
   tags; see [image removal documentation](https://docs.docker.com/reference/cli/docker/image/rm/).
   Old trial images may cease to be available locally after their last tag is
   removed; no promise of byte-for-byte reconstruction is made.
2. Add an explicit initial-release baseline receipt input to current development
   tooling, alongside the existing published-stable `--baseline-bundle` path.
   Require a complete three-service set, expected source revision and platform,
   exact IDs, and verified archive hashes/identity if archives are supplied.
   Reuse the exact retained IDs only after inspecting the complete set; restore
   only from validated archives when needed. Fail on missing/mismatched evidence
   or daemon errors. Never silently rebuild a receipt-selected baseline or trust
   its tag name alone. Keep intentional baseline creation explicit. This is a
   proposed interface; product code has not been modified.
3. Separately design future trial lifecycle metadata and a project-isolated
   cache budget. Proposed starting budget: 10 GB with age-based expiry after
   seven days, to be assessed against normal build performance and free space.
   Do not apply that policy to the current shared builder or prune its cache
   under the image-removal approval. Dependency-layer restructuring is deferred.

Any code change needs focused validation when authorized. The prior no-tests/no-
builds instruction was honored during this read-only/documentation continuation.
Do not rebuild the frozen candidate, rerun finalization, publish, push tags or
send the pending maintainer test report as part of storage maintenance.

## Approved and removed tag inventory

Each row was approved and removed successfully. Full IDs and pre-cleanup
classifications remain in the original JSON inventory; results are in the cleanup receipt.

| Tag | Exact image ID |
| --- | --- |
| `ratefreak-api:before-candidate-2026-11-23` | `sha256:e1d9d9b5eac51e9cb3fdc34f27ae290cb479d69cb32ec9767f2a04879c7a7789` |
| `ratefreak-api:credits-review` | `sha256:4455f572ee9550fa648a942d32988802d3b67f205510a44087b6c9a184ec6005` |
| `ratefreak-api:debian-trial-2026-11-23` | `sha256:1ca2ebd62204c0582ca7cf4010e98791359319e90bee5c31c681436f29480209` |
| `ratefreak-api:final-release-proof` | `sha256:2318584ca628c142a512eaddd632d0ff759ff9b55228160c808ac74f3be68746` |
| `ratefreak-api:release-proof` | `sha256:5a19bb7ad7fa6549c6744a43f3449416b325f76dbe4c27c1a78c2f480567af6c` |
| `ratefreak-api:runtime-compliance-proof` | `sha256:c9ba5af3c81cbff763a83e83abd801412aa326b1f32bf093e75e95352b257db0` |
| `ratefreak-api:runtime-license-proof` | `sha256:2c725a1fcc3bdd1495824bbd84099f557c6358fd9a910c6e78b6ec7cf03bf2bc` |
| `ratefreak-api:security-clearance-2026-11-25` | `sha256:fa9acb48ba34c37801e702eca0f15179d37678e907537adac66db548cb63d1fb` |
| `ratefreak-api:security-clearance-final-2026-11-25` | `sha256:f45911e7f43d995ff085f49a9c04baf826e0cc6587fe17181a75772b9785b53f` |
| `ratefreak-api:security-clearance-secured-2026-11-25` | `sha256:9750197a2a3f9b86a3b2f89020ad311fa18d83e7948e08652c1316656190d555` |
| `ratefreak-api:security-clearance-verified-2026-11-25` | `sha256:ed6892b5bb0217a3a8d21d251a8af0818eed1b397705b7f54afa5f38cd44b9c6` |
| `ratefreak-api:security-runtime-guard-2026-11-25` | `sha256:3984e4af4f632a888cdb60337103b44bc8c88a9450e89631761fef1b87e822e0` |
| `ratefreak-api:security-skia-qualified-2026-11-25` | `sha256:f3359d3594f31e845fa9cf1058a10effdbcd9260a5a6fff4a1a0a13261e18f83` |
| `ratefreak-api:security-skia-update-2026-11-25` | `sha256:f7aa55a7974f954f1fd6e959c32f8bc43ac35ae8806aa893180d267a843b3748` |
| `ratefreak-api:security-trial-2026-11-27` | `sha256:738c8837fdc4b9a985122b9454535e0bba3a4de96bc3b586e8459c5d44863445` |
| `ratefreak-api:security-update-2026-11-23` | `sha256:8c7b6a49bb4cb1f3f76a8eab4e30d1607d2a7d7fd3213a41ef3156d4a715a3bd` |
| `ratefreak-native-builder:source-review` | `sha256:dcd90b3211de093e77da8c09dfeba6a16ac7b1a9768b6da1458ac75c2a01e552` |
| `ratefreak-reference-trial-caddy:20261127-security-v1` | `sha256:69a4e8bcf8c0eb168ba47d817c4163bfb5ccf82b681b9ad4362b4513344cdfbf` |
| `ratefreak-reference-trial-postgres:20261127-security-v1` | `sha256:6038dc4023fb2c9b997fa2b9064e0cccd7f2f38c9814e3367d2f9e8d21dca86e` |
| `ratefreak-tools:before-candidate-2026-11-23` | `sha256:f9925eb2fc0b3ffad633d0f364b3b4c6c927b82521cacbc22153762e7b69cb94` |
| `ratefreak-tools:credits-review` | `sha256:e6cf0899458c75c2080c26d2a014267bcaa4bd27532c94591e3a6a49c3ddee1f` |
| `ratefreak-tools:debian-trial-2026-11-23` | `sha256:9adcc76c8211b5b7b31c1b3c3b75cc311b8a151c3e1fd6ba9e940dacd63cf050` |
| `ratefreak-tools:final-release-proof` | `sha256:2e9b87cd84c25026a3ae14fa501aade978b654e7275fc1ee6cedcf2739cad3c3` |
| `ratefreak-tools:release-proof` | `sha256:c817dd872bb37d43eba2be18ada67417f3c9d6de1fd3390335fcc5469114af13` |
| `ratefreak-tools:runtime-compliance-proof` | `sha256:70a3ee6071002397684ca19fd42df41a91400f654e2535dfcf27df6ee4130c2b` |
| `ratefreak-tools:runtime-license-proof` | `sha256:7d91b7ccb68a91c1b8055bb85f22dc13b3fe5f4f23ae15366e38bbffddc72d2e` |
| `ratefreak-tools:security-clearance-2026-11-25` | `sha256:d37f3ca6d435b1e1951aa2f4a1450e16e0d5409fdfed9482602b2b2f59d2346a` |
| `ratefreak-tools:security-clearance-final-2026-11-25` | `sha256:acd1e7bdb00fa26568c116e10a7d448ba78c0ba2feb462acff896e5fd842aabc` |
| `ratefreak-tools:security-clearance-secured-2026-11-25` | `sha256:16859b574cda517652f29a52e43da5fbf977900e799d6da7fb40a303efaf2fd2` |
| `ratefreak-tools:security-clearance-verified-2026-11-25` | `sha256:57e7688f79384a7a80539dc19f5664cca48da1bc1bae5e75fb8e0a18b65fa365` |
| `ratefreak-tools:security-runtime-guard-2026-11-25` | `sha256:4a3f1d57fecb70da5aadc05d16eb604545b0de59a502b6753511298e3804f772` |
| `ratefreak-tools:security-skia-qualified-2026-11-25` | `sha256:b1d9464dd3fb3c3f109c9161b2cb03fc8132a149e1c8fb449fe3ea1176b49a9b` |
| `ratefreak-tools:security-skia-update-2026-11-25` | `sha256:06d52350c27a05d81abda0d1091f02166739277c265c3076f0b63f9f9816f08d` |
| `ratefreak-tools:security-trial-2026-11-27` | `sha256:8d7450f8da17b9cccf1544be6c260810a7c1a357db698443980c9ebf9911031c` |
| `ratefreak-tools:security-update-2026-11-23` | `sha256:c04ff6ae9989ad32d31e17a6ab9bbbd14cc1353dfc6f348469cc4e2fa50fa74b` |
| `ratefreak-web:before-candidate-2026-11-23` | `sha256:0b93c0f1d6bbcc17ad43d86593801a3bac8bedbf1ce260d44e737271d61508e3` |
| `ratefreak-web:books-cache-proof` | `sha256:e990c90ce33ab82d32b4fdc4e530d53c795b10a8ee7c0a7b42e3a230bf3a3c26` |
| `ratefreak-web:credits-review` | `sha256:06b94da5647bf9c55e2d2e702aa6c9123329632f5e5e0b1117e89ee5876ef55b` |
| `ratefreak-web:debian-trial-2026-11-23` | `sha256:a56952300faac34885ea061879bf15b3adebb211f92e3537e0bfbcbfbabdede0` |
| `ratefreak-web:final-release-proof` | `sha256:8a969cd0f6161bb47db4e6f9f0b464545466f1ef2a68a370fd0b0d2a6f7731a1` |
| `ratefreak-web:release-proof` | `sha256:301e7089de608de2d2756ed19b47428b330dd305f6b53a238a257ce0319406e7` |
| `ratefreak-web:runtime-compliance-proof` | `sha256:6363a343b140910a396a6cc5378c8a65ee66c2dc747d57c0db0d5ba55746c776` |
| `ratefreak-web:runtime-license-proof` | `sha256:cdeaf927f704af71954516adec85643616a89a51ed907d91d759ed3d5f778489` |
| `ratefreak-web:security-clearance-2026-11-25` | `sha256:318600611a3a835d55e0160ccf1545db92c360d24a1ff55680bb59ef789066b8` |
| `ratefreak-web:security-clearance-final-2026-11-25` | `sha256:8ecc6945b96cb3d58b1b4a1b4f184e5b2832f328684e9d85cb2195bceb1d31c2` |
| `ratefreak-web:security-clearance-secured-2026-11-25` | `sha256:462da97dd46d0a5f1852675eaf0f129f9cf15b540629a06e24cb2f5547d64e11` |
| `ratefreak-web:security-clearance-verified-2026-11-25` | `sha256:dd22e0040bacac02a97147c36eb4090b0aae37f735042f43ec1a1f51e42d6e09` |
| `ratefreak-web:security-runtime-guard-2026-11-25` | `sha256:c04ceb1759155f4b84d00b0bf51f24e0280a174affb8197430f3934316952e1e` |
| `ratefreak-web:security-skia-qualified-2026-11-25` | `sha256:4a6b8ab7205e4876631bcd76313c756c74f2a1fb144340774f68fb9cd9e42bad` |
| `ratefreak-web:security-skia-update-2026-11-25` | `sha256:f2822bf4369f7ab86f6e28e4c4d90c33a7e710d58e6a4413efc4816de9762380` |
| `ratefreak-web:security-trial-2026-11-27` | `sha256:6689f4a07c3cf1b8243ed1aafb1e6ec606591101fb503ba4409e3011b60b9c64` |
| `ratefreak-web:security-update-2026-11-23` | `sha256:21d9a27a3eb29c7f657f97d66a34a59f6da928d787d8d0ce49092c42e4afcc03` |
| `ratefreak-web:source-review` | `sha256:d5fabe162b2cd4719f6e0cd8d1f7b727d1302f86a15cdeea0bbd77aa12a5bc53` |
