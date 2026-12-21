using RateFreak.Application.MetadataImport;
using RateFreak.Infrastructure.Providers.MusicBrainz;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace RateFreak.ProviderContractTests;

public sealed partial class MusicBrainzTests
{
    private sealed class DiagnosticLog : ILogger<MusicBrainzMediaProvider>
    {
        public readonly List<string> Messages = [];
        public IDisposable? BeginScope<TState>(TState state) where TState : notnull => null;
        public bool IsEnabled(LogLevel logLevel) => true;
        public void Log<TState>(LogLevel logLevel, EventId eventId, TState state, Exception? exception, Func<TState, Exception?, string> formatter)
            => Messages.Add(formatter(state, exception));
    }

    [Fact]
    public async Task Diagnostics_distinguish_upstream_status_from_local_congestion_without_logging_private_inputs()
    {
        var clock = new ManualClock(); var calls = 0; var log = new DiagnosticLog();
        using var handler = new Handler((_, _) =>
        {
            calls++; var response = Json("private-upstream-body", System.Net.HttpStatusCode.ServiceUnavailable);
            response.Headers.RetryAfter = new System.Net.Http.Headers.RetryConditionHeaderValue(TimeSpan.FromSeconds(60));
            return Task.FromResult(response);
        });
        using var client = new HttpClient(handler); using var gate = new MusicBrainzRequestGate(clock);
        var provider = new MusicBrainzMediaProvider(client, Options.Create(new MusicBrainzOptions
        { Enabled = true, Contact = "https://example.test/private-contact" }), gate, clock, log);
        await Assert.ThrowsAsync<MediaProviderException>(() => provider.SearchAsync("private-query", "album", 1, Ct, "private-artist"));
        Assert.Contains(log.Messages, message => message.Contains("upstream returned HTTP 503 on attempt 1", StringComparison.Ordinal));
        Assert.True(gate.TryEnter());
        var waiting = provider.GetDetailsAsync(Id, "album", Ct); clock.Advance(TimeSpan.FromSeconds(2));
        try { Assert.Equal(ProviderFailure.Busy, (await Assert.ThrowsAsync<MediaProviderException>(() => waiting)).Failure); }
        finally { gate.Exit(); }
        Assert.Contains(log.Messages, message => message.Contains("local queue before upstream access", StringComparison.Ordinal));
        Assert.Equal(1, calls);
        Assert.DoesNotContain(log.Messages, message => message.Contains("private-", StringComparison.Ordinal));
    }

    [Theory]
    [InlineData("album", "Dark Side", "Pink Floyd", "releasegroup:\"Dark Side\" AND artist:\"Pink Floyd\" AND primarytype:album")]
    [InlineData("song", "Time", "Pink Floyd", "recording:\"Time\" AND artist:\"Pink Floyd\"")]
    [InlineData("song", "", "Pink Floyd", "artist:\"Pink Floyd\"")]
    [InlineData("album", "", "Pink Floyd", "artist:\"Pink Floyd\" AND primarytype:album")]
    [InlineData("album", "Dark Side", null, "releasegroup:\"Dark Side\" AND primarytype:album")]
    [InlineData("song", "A\" OR artist:*", "A\\B", "recording:\"A\\\" OR artist:*\" AND artist:\"A\\\\B\"")]
    public async Task Artist_and_title_are_independent_escaped_search_fields(string type, string title, string? artist, string search)
    {
        using var handler = new Handler((request, _) =>
        {
            var query = System.Web.HttpUtility.ParseQueryString(request.RequestUri!.Query);
            Assert.Equal(search, query["query"]); Assert.Equal("20", query["limit"]); Assert.Equal("20", query["offset"]);
            return Task.FromResult(Json(type == "song" ? "{\"recordings\":[]}" : "{\"release-groups\":[]}"));
        });
        using var client = new HttpClient(handler); using var gate = new MusicBrainzRequestGate(TimeProvider.System);
        Assert.Empty((await Provider(client, gate).SearchAsync(title, type, 2, Ct, artist)).Items);
    }

    [Fact]
    public async Task Overlapping_operations_wait_instead_of_reporting_an_upstream_outage()
    {
        var clock = new ManualClock(); var calls = 0;
        var response = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var handler = new Handler((_, _) => Interlocked.Increment(ref calls) == 1
            ? response.Task : Task.FromResult(Json(Album())));
        using var client = new HttpClient(handler); using var gate = new MusicBrainzRequestGate(clock);
        var first = Provider(client, gate, clock).GetDetailsAsync(Id, "album", Ct);
        var second = Provider(client, gate, clock).GetDetailsAsync(Id, "album", Ct);
        try
        {
            Assert.False(second.IsCompleted);
            Assert.Equal(1, calls);
        }
        finally { response.TrySetResult(Json(Album())); }
        Assert.NotNull(await first);
        clock.Advance(TimeSpan.FromSeconds(1));
        Assert.NotNull(await second);
        Assert.Equal(2, calls);
    }

    [Fact]
    public async Task Local_queue_is_bounded_and_cancelled_waiters_release_capacity()
    {
        var clock = new ManualClock(); var calls = 0;
        using var handler = new Handler(async (_, ct) =>
        { calls++; await Task.Delay(Timeout.InfiniteTimeSpan, ct); return Json(Album()); });
        using var client = new HttpClient(handler); using var gate = new MusicBrainzRequestGate(clock);
        using var active = CancellationTokenSource.CreateLinkedTokenSource(Ct);
        using var waiting = CancellationTokenSource.CreateLinkedTokenSource(Ct);
        var provider = Provider(client, gate, clock);
        var first = provider.GetDetailsAsync(Id, "album", active.Token);
        var queued = Enumerable.Range(0, 3).Select(_ => provider.GetDetailsAsync(Id, "album", waiting.Token)).ToArray();
        var error = await Assert.ThrowsAsync<MediaProviderException>(() => provider.GetDetailsAsync(Id, "album", Ct));
        Assert.Equal(ProviderFailure.Busy, error.Failure); Assert.Equal(1, error.RetryAfterSeconds); Assert.Equal(1, calls);
        await waiting.CancelAsync();
        foreach (var task in queued) await Assert.ThrowsAnyAsync<OperationCanceledException>(() => task);
        // A fresh operation can queue after cancellations, rather than being rejected as full.
        using var next = CancellationTokenSource.CreateLinkedTokenSource(Ct);
        var accepted = provider.GetDetailsAsync(Id, "album", next.Token); Assert.False(accepted.IsCompleted);
        await next.CancelAsync(); await Assert.ThrowsAnyAsync<OperationCanceledException>(() => accepted);
        await active.CancelAsync(); await Assert.ThrowsAnyAsync<OperationCanceledException>(() => first);
        Assert.True(gate.TryEnter()); gate.Exit();
    }

    [Fact]
    public async Task A_queued_request_gets_its_own_upstream_timeout_after_admission()
    {
        var clock = new ManualClock(); var calls = 0;
        var response = new TaskCompletionSource<HttpResponseMessage>(TaskCreationOptions.RunContinuationsAsynchronously);
        var started = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        using var handler = new Handler(async (_, ct) =>
        {
            if (Interlocked.Increment(ref calls) == 1) return await response.Task;
            started.TrySetResult(); await Task.Delay(Timeout.InfiniteTimeSpan, ct); return Json(Album());
        });
        using var client = new HttpClient(handler); using var gate = new MusicBrainzRequestGate(clock);
        var first = Provider(client, gate, clock).GetDetailsAsync(Id, "album", Ct);
        var second = Provider(client, gate, clock).GetDetailsAsync(Id, "album", Ct);
        clock.Advance(TimeSpan.FromSeconds(1)); response.SetResult(Json(Album())); await first; await started.Task;
        clock.Advance(TimeSpan.FromSeconds(5)); Assert.False(second.IsCompleted);
        clock.Advance(TimeSpan.FromSeconds(1));
        Assert.Equal(ProviderFailure.Timeout, (await Assert.ThrowsAsync<MediaProviderException>(() => second)).Failure);
    }
}
