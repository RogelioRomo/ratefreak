using System.Net;
using System.Net.Http.Json;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.DependencyInjection;
using RateFreak.Infrastructure.Providers.MusicBrainz;

namespace RateFreak.IntegrationTests;

public sealed class MusicBrainzSearchTests
{
    private static CancellationToken Ct => TestContext.Current.CancellationToken;
    // This test owns queue occupancy and cancellation; wall time must not release its waiters.
    private sealed class PausedQueueClock : TimeProvider
    {
        public override long GetTimestamp() => 0;
        public override ITimer CreateTimer(TimerCallback callback, object? state, TimeSpan dueTime, TimeSpan period) =>
            new Timer(callback, state, Timeout.InfiniteTimeSpan, Timeout.InfiniteTimeSpan);
    }
    private sealed class Transport : HttpMessageHandler
    {
        public Uri? LastUri;
        public int Calls;
        public HttpStatusCode Status = HttpStatusCode.OK;
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct)
        {
            Calls++; LastUri = request.RequestUri;
            var response = new HttpResponseMessage(Status)
            { Content = new StringContent(request.RequestUri!.AbsolutePath.EndsWith("recording", StringComparison.Ordinal)
                ? """{"recordings":[],"count":0}""" : """{"release-groups":[],"count":0}""", Encoding.UTF8, "application/json") };
            if (Status == HttpStatusCode.ServiceUnavailable)
                response.Headers.RetryAfter = new System.Net.Http.Headers.RetryConditionHeaderValue(TimeSpan.FromSeconds(60));
            return Task.FromResult(response);
        }
    }
    private static ApiFactory Factory(Transport transport, MusicBrainzRequestGate? gate = null) => new(configureServices: services =>
    {
        ProviderTestAuthentication.Configure(services);
        if (gate is not null) services.AddSingleton(gate);
        services.PostConfigure<MusicBrainzOptions>(o => { o.Enabled = true; o.Contact = "https://example.test/contact"; });
        services.AddHttpClient("musicbrainz").ConfigurePrimaryHttpMessageHandler(() => transport);
    });

    [Theory]
    [InlineData("album", "q=Dark+Side&artist=Pink+Floyd", "releasegroup:\"Dark Side\" AND artist:\"Pink Floyd\" AND primarytype:album")]
    [InlineData("song", "q=Time&artist=Pink+Floyd", "recording:\"Time\" AND artist:\"Pink Floyd\"")]
    [InlineData("song", "artist=Pink+Floyd", "artist:\"Pink Floyd\"")]
    [InlineData("album", "artist=Pink+Floyd", "artist:\"Pink Floyd\" AND primarytype:album")]
    public async Task Search_fields_reach_the_adapter_through_validation_registry_and_cache(string type, string query, string expected)
    {
        using var transport = new Transport(); await using var factory = Factory(transport); using var client = factory.CreateClient();
        var route = $"/api/v1/media/external/search?provider=musicbrainz&type={type}&{query}";
        using var response = await client.GetAsync(route, Ct);
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal(expected, System.Web.HttpUtility.ParseQueryString(transport.LastUri!.Query)["query"]);
        using var cached = await client.GetAsync(route, Ct);
        Assert.Equal(HttpStatusCode.OK, cached.StatusCode); Assert.Equal(1, transport.Calls);
    }

    [Theory]
    [InlineData("q=&artist=")]
    [InlineData("q=Time&artist=%0A")]
    public async Task Malformed_fields_fail_before_outbound_access(string query)
    {
        using var transport = new Transport(); await using var factory = Factory(transport); using var client = factory.CreateClient();
        using var response = await client.GetAsync("/api/v1/media/external/search?provider=musicbrainz&type=song&" + query, Ct);
        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode); Assert.Equal(0, transport.Calls);
    }

    [Fact]
    public async Task Upstream_throttling_has_a_distinct_problem_type_and_honors_shared_cooldown()
    {
        using var transport = new Transport { Status = HttpStatusCode.ServiceUnavailable };
        await using var factory = Factory(transport); using var client = factory.CreateClient();
        for (var i = 0; i < 2; i++)
        {
            using var response = await client.GetAsync("/api/v1/media/external/search?provider=musicbrainz&type=song&q=Time&artist=Pink+Floyd", Ct);
            Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode); Assert.NotNull(response.Headers.RetryAfter);
            var problem = await response.Content.ReadFromJsonAsync<JsonElement>(Ct);
            Assert.Equal("urn:ratefreak:provider-rate-limited", problem.GetProperty("type").GetString());
        }
        Assert.Equal(1, transport.Calls);
    }

    [Fact]
    public async Task Local_congestion_is_distinguished_without_contacting_musicbrainz()
    {
        using var controlledGate = new MusicBrainzRequestGate(new PausedQueueClock());
        using var transport = new Transport(); await using var factory = Factory(transport, controlledGate); using var client = factory.CreateClient();
        using var occupied = new CancellationTokenSource();
        var gate = factory.Services.GetRequiredService<MusicBrainzRequestGate>();
        await gate.EnterAsync(Ct);
        var waiters = Enumerable.Range(0, 3).Select(_ => gate.EnterAsync(occupied.Token)).ToArray();
        try
        {
            using var response = await client.GetAsync("/api/v1/media/external/search?provider=musicbrainz&type=song&q=Time", Ct);
            Assert.Equal(HttpStatusCode.ServiceUnavailable, response.StatusCode); Assert.NotNull(response.Headers.RetryAfter);
            var problem = await response.Content.ReadFromJsonAsync<JsonElement>(Ct);
            Assert.Equal("urn:ratefreak:provider-busy", problem.GetProperty("type").GetString()); Assert.Equal(0, transport.Calls);
        }
        finally
        {
            await occupied.CancelAsync();
            foreach (var waiter in waiters) await Assert.ThrowsAnyAsync<OperationCanceledException>(() => waiter);
            gate.Exit();
        }
    }
}
