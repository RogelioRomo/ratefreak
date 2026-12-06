using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using RateFreak.Infrastructure.Installation;
using RateFreak.Infrastructure.Moderation;
using RateFreak.Infrastructure.Persistence;

namespace RateFreak.Infrastructure.Demo;

public sealed record DemoSeedResult(int FixtureVersion, int Titles, int Profiles, int Collections, bool AlreadySeeded);

public sealed class DemoProvisioning(RateFreakDbContext db, IOptions<DemoOptions> options)
{
    public const int FixtureVersion = 1;

    private void RequireTarget(string expectedDatabase)
    {
        if (!options.Value.Enabled || options.Value.InstanceId == Guid.Empty)
            throw new InvalidOperationException("Demo mode and a nonempty Demo:InstanceId are required.");
        if (string.IsNullOrWhiteSpace(expectedDatabase) || !string.Equals(expectedDatabase, db.Database.GetDbConnection().Database, StringComparison.Ordinal))
            throw new InvalidOperationException("The exact configured database name is required.");
    }

    private Task LockAsync(CancellationToken ct) => db.Database.ExecuteSqlRawAsync("""
        LOCK TABLE users, media_items, catalog_categories, catalog_category_aliases,
            collections, installation_state, demo_instances IN SHARE ROW EXCLUSIVE MODE
        """, ct);

    private async Task RequireFreshAsync(CancellationToken ct)
    {
        var state = await db.Set<InstallationState>().AsNoTracking().SingleOrDefaultAsync(x => x.Id == 1, ct);
        if (state is null || state.CompletedAt is not null ||
            await db.Users.AnyAsync(ct) || await db.MediaItems.AnyAsync(ct) || await db.Collections.AnyAsync(ct) ||
            await db.Roles.AnyAsync(ct) || await db.ModerationEvents.AnyAsync(ct) || await db.ContentReports.AnyAsync(ct) ||
            await db.CategoryAliases.AnyAsync(ct) || await db.Categories.AnyAsync(x => !x.IsSeeded, ct) ||
            await db.Categories.CountAsync(ct) != 6)
            throw new InvalidOperationException("Only a fresh, migrated, uninitialized database may be marked or initially seeded as a disposable demo.");
    }

    public async Task InitializeAsync(string expectedDatabase, CancellationToken ct)
    {
        RequireTarget(expectedDatabase);
        await RequireSchemaAsync(ct);
        await using var tx = await db.Database.BeginTransactionAsync(ct);
        await ModerationLock.AcquireAsync(db, ct);
        await LockAsync(ct);
        var existing = await db.Set<DemoInstance>().AsNoTracking().SingleOrDefaultAsync(ct);
        if (existing is not null)
        {
            if (existing.InstanceId != options.Value.InstanceId) throw new InvalidOperationException("The demo instance marker does not match configuration.");
            await tx.CommitAsync(ct);
            return;
        }
        await RequireFreshAsync(ct);
        db.Add(new DemoInstance { InstanceId = options.Value.InstanceId, CreatedAt = DateTimeOffset.UtcNow });
        await db.SaveChangesAsync(ct);
        await tx.CommitAsync(ct);
    }

    public async Task<DemoSeedResult> SeedAsync(string expectedDatabase, CancellationToken ct)
    {
        RequireTarget(expectedDatabase);
        await RequireSchemaAsync(ct);
        await using var tx = await db.Database.BeginTransactionAsync(ct);
        await ModerationLock.AcquireAsync(db, ct);
        await LockAsync(ct);
        var marker = await db.Set<DemoInstance>().AsNoTracking().SingleOrDefaultAsync(ct);
        if (marker is null || marker.InstanceId != options.Value.InstanceId)
            throw new InvalidOperationException("A matching persistent demo instance marker is required before seeding.");
        if (marker.FixtureVersion == FixtureVersion)
        {
            await VerifyFixturesAsync(ct);
            await tx.CommitAsync(ct);
            return new(FixtureVersion, 30, 7, 6, true);
        }
        if (marker.FixtureVersion != 0) throw new InvalidOperationException("Unsupported demo fixture version. No automatic fixture replacement is permitted.");
        await RequireFreshAsync(ct);
        await DemoFixtures.AddAsync(db, marker.InstanceId, ct);
        await db.Set<DemoInstance>().Where(x => x.Id == 1).ExecuteUpdateAsync(set => set.SetProperty(x => x.FixtureVersion, FixtureVersion), ct);
        // A demo has no bootstrap administrator or reusable credentials. Marking
        // setup complete prevents the ordinary setup flow from provisioning one.
        await db.Set<InstallationState>().Where(x => x.Id == 1).ExecuteUpdateAsync(set => set.SetProperty(x => x.CompletedAt, marker.CreatedAt), ct);
        await VerifyFixturesAsync(ct);
        await tx.CommitAsync(ct);
        return new(FixtureVersion, 30, 7, 6, false);
    }

    private async Task VerifyFixturesAsync(CancellationToken ct)
    {
        var accounts = await db.Set<DemoAccount>().Where(x => x.IsFixture).Select(x => x.UserId).ToListAsync(ct);
        var media = await db.Set<DemoFixtureMedia>().Select(x => x.MediaItemId).ToListAsync(ct);
        if (accounts.Count != 7 || Enumerable.Range(1, 7).Any(i => !accounts.Contains(DemoFixtures.Id(1, i))) ||
            media.Count != 30 || Enumerable.Range(1, 30).Any(i => !media.Contains(DemoFixtures.Id(2, i))) ||
            await db.Collections.CountAsync(x => accounts.Contains(x.OwnerUserId), ct) != 6 ||
            await db.LibraryEntries.CountAsync(x => accounts.Contains(x.UserId), ct) != 210 ||
            await db.Ratings.CountAsync(x => accounts.Contains(x.UserId), ct) != 210)
            throw new InvalidOperationException("The versioned demo fixtures are incomplete. Refusing an automatic repair.");
    }

    private async Task RequireSchemaAsync(CancellationToken ct)
    {
        if ((await db.Database.GetPendingMigrationsAsync(ct)).Any())
            throw new InvalidOperationException("Apply all schema migrations explicitly before demo provisioning.");
    }
}
