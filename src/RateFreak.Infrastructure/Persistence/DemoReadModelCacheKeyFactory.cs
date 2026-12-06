using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;

namespace RateFreak.Infrastructure.Persistence;

// Normal/maintenance SQL must not mention demo membership tables (including
// during an ordinary schema downgrade). Cache a separate read-only HTTP model.
internal sealed class DemoReadModelCacheKeyFactory : IModelCacheKeyFactory
{
    public object Create(DbContext context, bool designTime) =>
        (context.GetType(), context is RateFreakDbContext { DemoFixtureReads: true }, designTime);
}
