using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using RateFreak.Infrastructure.Persistence;

namespace RateFreak.Infrastructure.Demo;

public interface IDemoInstanceGuard
{
    Task EnsureAsync(CancellationToken ct);
}

public sealed class DemoInstanceGuard(RateFreakDbContext db, IOptions<DemoOptions> options) : IDemoInstanceGuard
{
    public async Task EnsureAsync(CancellationToken ct)
    {
        if (!options.Value.Enabled) return;
        if (options.Value.InstanceId == Guid.Empty ||
            !await db.Set<DemoInstance>().AnyAsync(x => x.Id == 1 && x.InstanceId == options.Value.InstanceId && x.FixtureVersion == DemoProvisioning.FixtureVersion, ct))
            throw new InvalidOperationException("Demo startup requires a matching, explicitly initialized and seeded demo database.");
        if ((await db.Database.GetPendingMigrationsAsync(ct)).Any())
            throw new InvalidOperationException("Apply all demo schema migrations explicitly before starting the demo.");
    }
}
