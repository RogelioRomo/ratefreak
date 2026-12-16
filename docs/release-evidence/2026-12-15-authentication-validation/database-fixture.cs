using Microsoft.EntityFrameworkCore;
using Npgsql;
using RateFreak.Infrastructure.Persistence;
namespace RateFreak.IntegrationTests;
public sealed class AccountDatabase : IAsyncLifetime
{
    private readonly string name = "authcheck_" + Guid.NewGuid().ToString("N");
    private const string Admin = "Host=127.0.0.1;Port=55432;Database=postgres;Username=postgres;Pooling=false";
    public string ConnectionString => new NpgsqlConnectionStringBuilder(Admin) { Database = name }.ConnectionString;
    public async ValueTask InitializeAsync()
    {
        await using var admin = new NpgsqlConnection(Admin);
        await admin.OpenAsync(TestContext.Current.CancellationToken);
        await using var command = new NpgsqlCommand($"CREATE DATABASE {name}", admin);
        await command.ExecuteNonQueryAsync(TestContext.Current.CancellationToken);
        await using var context = new RateFreakDbContext(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(ConnectionString).Options);
        await context.Database.MigrateAsync(TestContext.Current.CancellationToken);
        await context.Database.ExecuteSqlRawAsync("UPDATE installation_state SET completed_at = CURRENT_TIMESTAMP WHERE id = 1", TestContext.Current.CancellationToken);
    }
    public async ValueTask DisposeAsync()
    {
        NpgsqlConnection.ClearAllPools();
        await using var admin = new NpgsqlConnection(Admin);
        await admin.OpenAsync();
        await using var command = new NpgsqlCommand($"DROP DATABASE {name} WITH (FORCE)", admin);
        await command.ExecuteNonQueryAsync();
    }
}
