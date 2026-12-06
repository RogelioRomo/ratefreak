using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.TestHost;
using RateFreak.Application.Installation;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace RateFreak.IntegrationTests;

public sealed class ApiFactory(string environment = "Production", string? connectionString = null,
    string? dataProtectionKeysPath = null, Action<IServiceCollection>? configureServices = null, string? setupSecret = null,
    IReadOnlyDictionary<string, string?>? configurationOverrides = null)
    : WebApplicationFactory<Program>
{
    private readonly string keyDirectory = dataProtectionKeysPath
        ?? Path.Combine(Path.GetTempPath(), "ratefreak-test-keys-" + Guid.NewGuid());

    private readonly DirectoryInfo policyDirectory = Directory.CreateTempSubdirectory("ratefreak-test-policy-");
    public string IgdbPolicyPath => Path.Combine(policyDirectory.FullName, "igdb-policy.json");
    public string PolicyPath => Path.Combine(policyDirectory.FullName, "tmdb-policy.json");
    public override async ValueTask DisposeAsync()
    {
        await base.DisposeAsync();
        policyDirectory.Delete(true);
        if (dataProtectionKeysPath is null && Directory.Exists(keyDirectory))
            Directory.Delete(keyDirectory, recursive: true);
    }

    private sealed class ReadyCatalog : RateFreak.Infrastructure.Providers.Tmdb.ITmdbCatalogReadiness, RateFreak.Infrastructure.Providers.Igdb.IIgdbCatalogReadiness { public bool Ready => true; }

    private sealed class CompletedInstallation : IInstallationService
    {
        public Task<InstallationStatus?> StatusAsync(CancellationToken ct) => Task.FromResult<InstallationStatus?>(new(false,false));
        public Task<SetupResult> CompleteAsync(SetupRequest request, CancellationToken ct) => throw new NotSupportedException();
    }

    private sealed class ReadyDemoInstance : RateFreak.Infrastructure.Demo.IDemoInstanceGuard
    {
        public Task EnsureAsync(CancellationToken ct) => Task.CompletedTask;
    }

    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment(environment);
        File.WriteAllText(PolicyPath, """{"format":1,"terminated":false,"blockedIdentities":[],"blockedPosters":[]}""");
        if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(PolicyPath, UnixFileMode.UserRead | UnixFileMode.UserWrite);
        File.WriteAllText(IgdbPolicyPath, """{"format":1,"terminated":false,"blockedIdentities":[],"blockedPosters":[]}""");
        if (!OperatingSystem.IsWindows()) File.SetUnixFileMode(IgdbPolicyPath, UnixFileMode.UserRead | UnixFileMode.UserWrite);
        // Database-free contract tests isolate their endpoint behavior. Real setup
        // tests always supply PostgreSQL and never replace the production guard.
        if (connectionString is null) builder.ConfigureTestServices(services =>
        {
            services.AddScoped<IInstallationService, CompletedInstallation>();
            // HTTP policy tests isolate only the demo-database prerequisite. Real
            // demo startup/seed tests supply PostgreSQL and retain the real guard.
            services.AddScoped<RateFreak.Infrastructure.Demo.IDemoInstanceGuard, ReadyDemoInstance>();
            services.AddSingleton<RateFreak.Infrastructure.Providers.Tmdb.ITmdbCatalogReadiness, ReadyCatalog>();
            services.AddSingleton<RateFreak.Infrastructure.Providers.Igdb.IIgdbCatalogReadiness, ReadyCatalog>();
        });
        if (configureServices is not null) builder.ConfigureServices(configureServices);
        builder.ConfigureAppConfiguration((_, configuration) =>
        {
            configuration.AddInMemoryCollection(
                new Dictionary<string, string?>
                {
                    ["Providers:Tmdb:PolicyPath"] = PolicyPath,
                    ["Providers:Igdb:PolicyPath"] = IgdbPolicyPath,
                    ["Installation:SetupSecret"] = setupSecret,
                    ["Authentication:DataProtectionKeysPath"] = keyDirectory,
                    ["ConnectionStrings:Default"] = connectionString ??
                        "Host=127.0.0.1;Port=1;Database=unavailable;Username=test;Password=test;Timeout=1;Pooling=false"
                });
            if (configurationOverrides is not null) configuration.AddInMemoryCollection(configurationOverrides);
        });
    }
}
