using Microsoft.EntityFrameworkCore;
using System.Diagnostics;
using Microsoft.Extensions.Options;
using Npgsql;
using RateFreak.Api.Maintenance;
using RateFreak.Infrastructure.Demo;
using RateFreak.Infrastructure.Persistence;
using Testcontainers.PostgreSql;

namespace RateFreak.IntegrationTests;

[Trait("Category", "Database")]
public sealed class DemoMaintenanceTests
{
    [Theory]
    [InlineData("Production")]
    [InlineData("Development")]
    public async Task Executable_dispatches_demo_commands_without_starting_the_http_host(string environment)
    {
        var ct = TestContext.Current.CancellationToken;
        await using var pg = new PostgreSqlBuilder("postgres:17").Build(); await pg.StartAsync(ct);
        await using var db = new RateFreakDbContext(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(pg.GetConnectionString()).Options);
        await db.Database.MigrateAsync(ct);
        var name = new NpgsqlConnectionStringBuilder(pg.GetConnectionString()).Database!;
        var instance = Guid.NewGuid();
        async Task<int> Command(params string[] args)
        {
            var start = new ProcessStartInfo("dotnet") { RedirectStandardOutput = true, RedirectStandardError = true, UseShellExecute = false };
            start.ArgumentList.Add(typeof(Program).Assembly.Location);
            foreach (var arg in args) start.ArgumentList.Add(arg);
            start.Environment["ConnectionStrings__Default"] = pg.GetConnectionString();
            start.Environment["Demo__Enabled"] = "true";
            start.Environment["Demo__InstanceId"] = instance.ToString();
            start.Environment["DOTNET_ENVIRONMENT"] = environment;
            start.Environment["ASPNETCORE_ENVIRONMENT"] = environment;
            foreach (var provider in new[] { "Tmdb", "Igdb", "MusicBrainz", "OpenLibrary" })
                start.Environment[$"Providers__{provider}__Enabled"] = "false";
            using var process = Process.Start(start)!;
            var stdout = process.StandardOutput.ReadToEndAsync(ct);
            var stderr = process.StandardError.ReadToEndAsync(ct);
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeout.CancelAfter(TimeSpan.FromSeconds(30));
            try { await process.WaitForExitAsync(timeout.Token); }
            finally { if (!process.HasExited) process.Kill(entireProcessTree: true); }
            var output = await stdout + await stderr;
            Assert.DoesNotContain("Now listening", output);
            Assert.DoesNotContain(pg.GetConnectionString(), output);
            return process.ExitCode;
        }
        Assert.Equal(2, await Command("--demo-reset"));
        Assert.Equal(0, await Command("--demo-initialize", "--database-name", name, "--confirm-disposable-demo-database"));
        Assert.Empty(await db.Users.ToListAsync(ct));
        Assert.Equal(0, await Command("--demo-seed", "--database-name", name));
        Assert.Equal(30, await db.MediaItems.CountAsync(ct));
        Assert.Equal(7, await db.Users.CountAsync(ct));
    }

    [Fact]
    public async Task Malformed_commands_are_rejected_before_operator_configuration_is_needed()
    {
        Assert.Equal(2, await DemoMaintenance.ExecuteAsync(["--demo-initialize"]));
        Assert.Equal(2, await DemoMaintenance.ExecuteAsync(["--demo-reset"]));
    }

    [Fact]
    public async Task Operator_commands_require_exact_arguments_and_confirmation_then_initialize_and_seed_explicitly()
    {
        var ct = TestContext.Current.CancellationToken;
        await using var pg = new PostgreSqlBuilder("postgres:17").Build(); await pg.StartAsync(ct);
        await using var db = new RateFreakDbContext(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(pg.GetConnectionString()).Options);
        await db.Database.MigrateAsync(ct);
        var name = new NpgsqlConnectionStringBuilder(pg.GetConnectionString()).Database!;
        var service = new DemoProvisioning(db, Options.Create(new DemoOptions { Enabled = true, InstanceId = Guid.NewGuid() }));
        string[][] malformed =
        [
            [], ["--demo-initialize", "--database-name", name],
            ["--demo-initialize", "--database-name", name, "--confirm"],
            ["--demo-seed", "--database-name", name, "--demo-initialize"],
            ["--demo-seed", "--database-name", name, "--force"],
            ["--demo-seed", "--database-name", ""], ["--demo-reset", "--database-name", name]
        ];
        foreach (var args in malformed) Assert.Equal(2, await DemoMaintenance.RunAsync(args, service, ct));
        Assert.Equal(0, await db.Database.SqlQueryRaw<int>("SELECT count(*)::int AS \"Value\" FROM demo_instances").SingleAsync(ct));
        Assert.Equal(0, await DemoMaintenance.RunAsync(["--demo-initialize", "--database-name", name, "--confirm-disposable-demo-database"], service, ct));
        Assert.Empty(await db.Users.ToListAsync(ct));
        Assert.Equal(1, await DemoMaintenance.RunAsync(["--demo-seed", "--database-name", "wrong_database"], service, ct));
        Assert.Equal(0, await DemoMaintenance.RunAsync(["--demo-seed", "--database-name", name], service, ct));
        Assert.Equal(0, await DemoMaintenance.RunAsync(["--demo-seed", "--database-name", name], service, ct));
        Assert.Equal(30, await db.MediaItems.CountAsync(ct));
        Assert.Equal(7, await db.Users.CountAsync(ct));
    }
}
