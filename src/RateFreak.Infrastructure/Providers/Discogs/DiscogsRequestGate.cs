using RateFreak.Application.MetadataImport;

namespace RateFreak.Infrastructure.Providers.Discogs;

public sealed class DiscogsRequestGate(TimeProvider clock) : IDisposable
{
    private readonly SemaphoreSlim slot = new(1,1);
    private readonly SemaphoreSlim admitted = new(4,4);
    private long? lastStart;
    private long? cooldownStart;
    private TimeSpan cooldown;
    public bool TryEnter()
    {
        if (!admitted.Wait(0)) return false;
        if (slot.Wait(0)) return true;
        admitted.Release(); return false;
    }
    public async Task EnterAsync(CancellationToken caller)
    {
        caller.ThrowIfCancellationRequested();
        // One active operation and at most three waiters. Keep local waiting
        // separate from the upstream deadline; the defaults fit the web proxy budget.
        if (!admitted.Wait(0)) throw new MediaProviderException(ProviderFailure.Busy, 1);
        var entered = false;
        using var timeout = new CancellationTokenSource(TimeSpan.FromSeconds(2), clock);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(caller, timeout.Token);
        try
        {
            await slot.WaitAsync(deadline.Token);
            entered = true;
        }
        catch (OperationCanceledException) when (!caller.IsCancellationRequested)
        { throw new MediaProviderException(ProviderFailure.Busy, 1); }
        finally { if (!entered) admitted.Release(); }
    }
    public void Exit() { slot.Release(); admitted.Release(); }
    public void Cooldown(TimeSpan duration)
    {
        if (cooldownStart is { } start) duration = Max(duration, cooldown - clock.GetElapsedTime(start));
        cooldownStart = clock.GetTimestamp(); cooldown = duration;
    }
    public int? RemainingCooldown()
    {
        if (cooldownStart is not { } start) return null;
        var remaining = cooldown - clock.GetElapsedTime(start);
        return remaining > TimeSpan.Zero ? (int)Math.Clamp(Math.Ceiling(remaining.TotalSeconds),1,86400) : null;
    }
    public async Task PaceAsync(CancellationToken ct)
    {
        // The exclusive operation slot protects timestamps and cooldown across clients.
        if (RemainingCooldown() is > 1 and var retry) throw new MediaProviderException(ProviderFailure.RateLimited,retry);
        var wait = lastStart is { } last ? TimeSpan.FromMilliseconds(1100) - clock.GetElapsedTime(last) : TimeSpan.Zero;
        if (cooldownStart is { } start) wait = Max(wait,cooldown - clock.GetElapsedTime(start));
        if (wait > TimeSpan.Zero) await Task.Delay(wait,clock,ct);
        ct.ThrowIfCancellationRequested(); lastStart = clock.GetTimestamp();
    }
    private static TimeSpan Max(TimeSpan a,TimeSpan b) => a > b ? a : b;
    public void Dispose() { slot.Dispose(); admitted.Dispose(); }
}
