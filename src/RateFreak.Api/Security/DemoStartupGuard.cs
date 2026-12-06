using RateFreak.Infrastructure.Demo;

namespace RateFreak.Api.Security;

// Host runs every StartingAsync hook before any hosted-service StartAsync hook,
// including provider reconciliation, retention and artwork cleanup workers.
internal sealed class DemoStartupGuard(IServiceScopeFactory scopes) : IHostedLifecycleService
{
    public async Task StartingAsync(CancellationToken ct)
    {
        await using var scope = scopes.CreateAsyncScope();
        await scope.ServiceProvider.GetRequiredService<IDemoInstanceGuard>().EnsureAsync(ct);
    }
    public Task StartAsync(CancellationToken ct) => Task.CompletedTask;
    public Task StartedAsync(CancellationToken ct) => Task.CompletedTask;
    public Task StoppingAsync(CancellationToken ct) => Task.CompletedTask;
    public Task StopAsync(CancellationToken ct) => Task.CompletedTask;
    public Task StoppedAsync(CancellationToken ct) => Task.CompletedTask;
}
