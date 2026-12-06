# Hosted demo operator tooling

The demo is a read-only browser of the seeded fictional dataset. Sign-in,
registration and all API mutations are disabled; there are no visitor sessions.
The header notice links to self-hosting for the full feature set. Hosting and
physical-device acceptance remain pending in [the spec](specs/hosted-demo.md).
These instructions do not authorize provisioning or use of an existing database.

## Dedicated database preparation

Use a new, disposable PostgreSQL database and distinct storage/Data Protection
configuration when deployment is eventually authorized. Do not reuse the ordinary
development or production database. Supply configuration through the operator
environment or secret store; the API does not load `.env` automatically.

Required configuration for the commands below:

| Setting | Value |
| --- | --- |
| `ConnectionStrings__Default` | Dedicated demo PostgreSQL connection string; keep outside Git and shell command arguments. |
| `Demo__Enabled` | `true` |
| `Demo__InstanceId` | A new nonempty UUID, retained for this instance. This is a non-secret identity binding, not an authentication credential. |
| `Providers__Tmdb__Enabled` | `false` |
| `Providers__Igdb__Enabled` | `false` |
| `Providers__MusicBrainz__Enabled` | `false` |
| `Providers__OpenLibrary__Enabled` | `false` |

Apply schema migrations explicitly against that dedicated database, with all
writers stopped. No command here creates the PostgreSQL database or migrates it
implicitly. From the repository root, with the operator configuration already set:

```bash
dotnet build RateFreak.sln
dotnet ef database update --project src/RateFreak.Infrastructure --startup-project src/RateFreak.Api
dotnet run --no-build --project src/RateFreak.Api -- --demo-initialize --database-name '<exact-demo-database-name>' --confirm-disposable-demo-database
dotnet run --no-build --project src/RateFreak.Api -- --demo-seed --database-name '<exact-demo-database-name>'
```

The initialize command refuses missing/disabled demo mode, an empty instance UUID,
wrong database name, pending migrations, existing accounts/catalog/custom
categories/roles/audit data, a missing setup singleton or completed ordinary setup.
It marks only a fresh, migrated, uninitialized database. A matching repeat is a
no-op, including after seeding. A mismatched existing marker is never replaced.

Seeding requires the exact database name and the matching persisted instance UUID.
It cannot create a missing marker. Commands share a transaction lock with existing
domain writers and also lock the provisioning tables. Stop application writers
before running them; this is operator maintenance, not an application startup job.
Neither command starts HTTP listeners or background workers.

Exit status is 0 on success, 2 for invalid arguments and 1 for a refused/failed
operation. Failure output excludes connection strings and credentials. Seed output
reports fixture version, title/profile/collection counts and `AlreadySeeded`.

## Version-1 sample data

The deterministic fixture set contains 30 original fictional titles, five each for
movies, TV shows, albums, songs, video games and books; seven fictional profiles;
210 tracking entries and 210 ratings; varied reviews, spoiler flags and discussion
comments; and six public collections with eight entries each. IDs and activity
timestamps are stable. Identity security stamps are generated internally and are
not reusable credentials. No provider mappings or imported metadata are created.

All fixture profiles have no password, recovery state, external login or privilege
grant, and are permanently locked out through Identity. Seeding marks installation
setup complete without creating a bootstrap administrator. Database triggers protect
fixture accounts, catalog records, seeded categories, tracking, ratings, reviews,
comments, collections, memberships and credential/privilege records against later
row mutation. Fixture classification cannot be removed by ordinary row deletes.
These guards do not replace database-owner access controls or a backup policy.

A matching version-1 seed repeat verifies fixture membership/counts and returns
without rewriting fixture or visitor data. Concurrent repeats serialize. Unsupported
versions, incomplete fixtures and collisions are refused. Initial provisioning is
transactional: failure rolls back accounts, content and setup/fixture-version
changes while retaining the previously committed unseeded marker for retry.
Each fixture version has a fixed shape; future additions require an explicit new
version rather than silently redefining version-1 counts or identities.
There is no reset, repair, fixture-update or public seed endpoint in this slice.

The [original sample artwork](../web/public/images/demo/README.md) and fictional
text are distributed under the repository's MIT license. Artwork references point
only at six bundled `/images/demo/*.svg` files. The renderer permits exactly those
paths, without enabling arbitrary artwork URLs.

## Runtime and rollback boundaries

A demo HTTP host requires a matching marker, supported seed version and current
schema before any hosted worker starts. Enabled metadata providers are rejected
before startup validation completes. Normal mode retains its previous startup
behavior. Always retain `Demo__Enabled=true` for a demo database; changing that
configuration is not a supported way to turn a demo into a normal instance.

Demo mode permits only fixture catalog, seeded categories, public ratings/reviews/
discussions, fictional profiles and sample collections. All writes, account actions,
private APIs, feeds, follows, notifications, uploads and provider calls stay denied.
Capabilities report `temporarySessions=false` and `applicationAccess=true` for
these limited read surfaces. Supplied authentication cookies cannot sign anyone in.
See the [boundary inventory](specs/hosted-demo-boundaries.md) for the full policy.

The earlier additive `demo_accounts` visitor/session columns remain unused. They
are retained to preserve migration history; no temporary identities are created and
there is no visitor cleanup requirement. Fixture classifications still enforce
seeded-only reads and immutable fixture data. Normal installations are unaffected.

The two additive migrations preserve ordinary installation data and can be
downgraded/reapplied on an unmarked database. Downgrade is deliberately refused
once a demo marker exists: dropping classification would strip fixture and future
visitor safeguards. A disposable-database rebuild or fixture upgrade requires a
separate, explicitly authorized procedure. Production erasure/journal and retention
paths are unchanged and are not used to seed or reset demo data.
