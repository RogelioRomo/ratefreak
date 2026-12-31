using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Microsoft.Extensions.Logging;

namespace RateFreak.Infrastructure.Providers.Discogs;

public interface IDiscogsCatalogReadiness
{
    bool Ready { get; }
    Task EnsureCurrentAsync(CancellationToken ct);
}

internal sealed class DiscogsLifecycleWorker(IServiceScopeFactory scopes, TimeProvider clock,
    ILogger<DiscogsLifecycleWorker> logger, RateFreak.Infrastructure.MetadataImport.ProviderMetadataCache cache) : BackgroundService, IDiscogsCatalogReadiness, IHealthCheck
{
    private volatile bool ready;
    public bool Ready => ready;
    public Task<HealthCheckResult> CheckHealthAsync(HealthCheckContext context, CancellationToken ct = default) =>
        Task.FromResult(ready ? HealthCheckResult.Healthy() : HealthCheckResult.Unhealthy("Discogs expiry cleanup required."));
    public async Task EnsureCurrentAsync(CancellationToken ct)
    {
        await using var scope = scopes.CreateAsyncScope();
        await scope.ServiceProvider.GetRequiredService<DiscogsLifecycle>().ReconcileAsync(ct);
    }
    public override async Task StartAsync(CancellationToken ct)
    {
        await SweepAsync(ct);
        await base.StartAsync(ct);
    }
    private async Task SweepAsync(CancellationToken ct)
    {
        try { cache.RemoveExpired(); await EnsureCurrentAsync(ct); ready = true; }
        catch (Exception e) when (!ct.IsCancellationRequested)
        {
            ready = false;
            logger.LogError("Discogs expiry cleanup failed ({ExceptionType}). Catalog traffic awaits cleanup.", e.GetType().Name);
        }
    }
    protected override async Task ExecuteAsync(CancellationToken ct)
    {
        using var timer = new PeriodicTimer(TimeSpan.FromMinutes(1), clock);
        do
        {
            await SweepAsync(ct);
            if (ready)
            {
                try
                {
                    await using var scope = scopes.CreateAsyncScope();
                    await scope.ServiceProvider.GetRequiredService<DiscogsLifecycle>().RefreshAsync(ct);
                }
                catch (Exception e) when (!ct.IsCancellationRequested)
                { logger.LogWarning("Discogs refresh failed ({ExceptionType}). Expiry cleanup continues.", e.GetType().Name); }
            }
        } while (await timer.WaitForNextTickAsync(ct));
    }
}
