using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using RateFreak.Infrastructure.Persistence;
using Testcontainers.PostgreSql;

namespace RateFreak.IntegrationTests;

[Trait("Category", "Database")]
public sealed class DemoSchemaTests
{
    [Fact]
    public async Task Migration_adds_empty_demo_metadata_without_converting_an_ordinary_installation()
    {
        var ct = TestContext.Current.CancellationToken;
        await using var pg = new PostgreSqlBuilder("postgres:17").Build();
        await pg.StartAsync(ct);
        await using var db = new RateFreakDbContext(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(pg.GetConnectionString()).Options);
        var migrator = db.GetService<IMigrator>();
        await migrator.MigrateAsync("20261127222703_AddSongs", ct);
        await db.Database.ExecuteSqlRawAsync("INSERT INTO users (id,user_name,normalized_user_name,email,normalized_email,display_name,email_confirmed,phone_number_confirmed,two_factor_enabled,lockout_enabled,access_failed_count,created_at,updated_at) VALUES ('11111111-1111-1111-1111-111111111111','ordinary','ORDINARY','ordinary@example.test','ORDINARY@EXAMPLE.TEST','Ordinary',false,false,false,false,0,now(),now())", ct);
        await db.Database.MigrateAsync(ct);
        var tables = await db.Database.SqlQueryRaw<int>("SELECT count(*)::int AS \"Value\" FROM information_schema.tables WHERE table_schema = current_schema() AND table_name IN ('demo_instances','demo_accounts','demo_fixture_media')").SingleAsync(ct);
        Assert.Equal(3, tables);
        Assert.Equal(0, await db.Database.SqlQueryRaw<int>("SELECT count(*)::int AS \"Value\" FROM demo_instances").SingleAsync(ct));
        Assert.Single(await db.Users.ToListAsync(ct));
        Assert.False(db.Database.HasPendingModelChanges());
        await migrator.MigrateAsync("20261127222703_AddSongs", ct);
        Assert.Single(await db.Users.ToListAsync(ct));
        await db.Database.MigrateAsync(ct);
        Assert.Single(await db.Users.ToListAsync(ct));
    }
}
