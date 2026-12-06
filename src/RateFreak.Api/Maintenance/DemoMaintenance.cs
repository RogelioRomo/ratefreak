using RateFreak.Infrastructure.Demo;
using Microsoft.AspNetCore.Identity;

namespace RateFreak.Api.Maintenance;

public static class DemoMaintenance
{
    private static bool TryParse(string[] args, out bool initialize)
    {
        initialize = args.Length == 4 && args[0] == "--demo-initialize" && args[3] == "--confirm-disposable-demo-database";
        var seed = args.Length == 3 && args[0] == "--demo-seed";
        return (initialize || seed) && args[1] == "--database-name" && !string.IsNullOrWhiteSpace(args[2]);
    }

    private static int Usage()
    {
        Console.Error.WriteLine("Usage: --demo-initialize --database-name <exact-name> --confirm-disposable-demo-database OR --demo-seed --database-name <exact-name>. Configure Demo:Enabled and Demo:InstanceId; stop writers first.");
        return 2;
    }

    public static async Task<int> RunAsync(string[] args, DemoProvisioning provisioning, CancellationToken ct)
    {
        if (!TryParse(args, out var initialize)) return Usage();
        try
        {
            if (initialize)
            {
                await provisioning.InitializeAsync(args[2], ct);
                Console.WriteLine("Disposable demo database marker initialized. No listener was started.");
            }
            else Console.WriteLine(System.Text.Json.JsonSerializer.Serialize(await provisioning.SeedAsync(args[2], ct)));
            return 0;
        }
        catch (OperationCanceledException) when (ct.IsCancellationRequested) { throw; }
        catch
        {
            Console.Error.WriteLine("Demo provisioning refused or failed. Check demo mode, disabled providers, instance marker, exact database name, current schema and fresh-database requirements. No automatic reset or repair was performed.");
            return 1;
        }
    }

    public static async Task<int> ExecuteAsync(string[] args)
    {
        if (!TryParse(args, out _)) return Usage();
        try
        {
            var builder = Host.CreateApplicationBuilder(new HostApplicationBuilderSettings
            {
                EnvironmentName = Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT")
                    ?? Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT")
            });
            builder.Logging.ClearProviders();
            RateFreak.Infrastructure.DependencyInjection.AddInfrastructure(builder.Services, builder.Configuration);
            builder.Services.AddAuthentication(IdentityConstants.ApplicationScheme).AddIdentityCookies();
            // Build only: no workers, listener, implicit migrations or seed writes.
            using var host = builder.Build();
            await using var scope = host.Services.CreateAsyncScope();
            return await RunAsync(args, scope.ServiceProvider.GetRequiredService<DemoProvisioning>(), CancellationToken.None);
        }
        catch
        {
            Console.Error.WriteLine("Demo maintenance configuration is unavailable. Check operator configuration; no listener was started.");
            return 1;
        }
    }
}
