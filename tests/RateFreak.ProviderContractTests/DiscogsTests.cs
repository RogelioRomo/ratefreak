using System.Net;
using System.Text;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using RateFreak.Application.MetadataImport;
using RateFreak.Infrastructure.MetadataImport;
using RateFreak.Infrastructure.Providers.Discogs;

namespace RateFreak.ProviderContractTests;

public sealed class DiscogsTests
{
    private static CancellationToken Ct => TestContext.Current.CancellationToken;
    private const string Cover = "https://i.discogs.com/signature/rs:fit/g:sm/q:90/h:600/w:600/cover.jpeg";
    private const string Master = """{"id":13814,"title":"Nevermind","year":1991,"artists":[{"name":"Nirvana"}],"images":[{"type":"primary","uri":"https://i.discogs.com/signature/rs:fit/g:sm/q:90/h:600/w:600/cover.jpeg"}],"lowest_price":25,"community":{"rating":{"average":4.5}},"tracklist":[{"title":"Example track"}]}""";
    private sealed class Handler(Func<HttpRequestMessage, CancellationToken, Task<HttpResponseMessage>> send) : HttpMessageHandler
    {
        protected override Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken ct) => send(request, ct);
    }
    private static HttpResponseMessage Json(string body, HttpStatusCode status = HttpStatusCode.OK) => new(status) { Content = new StringContent(body, Encoding.UTF8, "application/json") };
    private static DiscogsMediaProvider Provider(HttpClient client, DiscogsRequestGate gate, TimeProvider? clock = null, bool enabled = true) =>
        new(client, Options.Create(new DiscogsOptions { Enabled = enabled, PersonalAccessToken = "test-token", Contact = "maintainer@example.test" }), gate, clock ?? TimeProvider.System, NullLogger<DiscogsMediaProvider>.Instance);

    [Fact]
    public async Task Master_details_use_server_header_credentials_and_only_allowlisted_metadata()
    {
        using var handler = new Handler((request, _) =>
        {
            Assert.Equal("https://api.discogs.com/masters/13814", request.RequestUri!.AbsoluteUri);
            Assert.Equal("Discogs token=test-token", request.Headers.Authorization!.ToString());
            Assert.Contains("RateFreak/", request.Headers.UserAgent.ToString());
            Assert.Contains("maintainer@example.test", request.Headers.UserAgent.ToString());
            return Task.FromResult(Json(Master));
        });
        using var client = new HttpClient(handler); var clock = new ManualClock(); using var gate = new DiscogsRequestGate(clock);
        var result = await Provider(client, gate, clock).GetDetailsAsync("013814", "album", Ct);
        Assert.NotNull(result); Assert.Equal("13814", result.ExternalId); Assert.Equal("Nevermind", result.Title);
        Assert.Equal(Cover, result.ImageReference); Assert.True(result.DiscogsSource!.ArtworkChecked); Assert.Null(result.ReleaseDate); Assert.Null(result.Description);
        Assert.Equal("Nirvana", result.Metadata.GetProperty("artistCredit").GetString());
        Assert.Equal("1991", result.Metadata.GetProperty("firstReleaseDate").GetString());
        Assert.Equal(clock.GetUtcNow().AddHours(4), result.DiscogsSource!.ExpiresAt);
        Assert.DoesNotContain("lowest_price", result.Metadata.GetRawText()); Assert.DoesNotContain("images", result.Metadata.GetRawText());
        Assert.DoesNotContain("tracklist", result.Metadata.GetRawText()); Assert.DoesNotContain("community", result.Metadata.GetRawText());
    }
    [Fact]
    public async Task Search_uses_master_ids_encoded_query_and_bounded_pagination_without_detail_fanout()
    {
        var calls = 0;
        using var handler = new Handler((request, _) =>
        {
            calls++; var uri = request.RequestUri!;
            Assert.Equal("/database/search", uri.AbsolutePath);
            Assert.Contains("type=master", uri.Query); Assert.Contains("per_page=20&page=2", uri.Query);
            Assert.Contains("q=AC%2FDC%20%26%20Live", uri.Query);
            return Task.FromResult(Json("""{"pagination":{"pages":900},"results":[{"id":13814,"type":"master","title":"Nirvana - Nevermind","year":"1991","cover_image":"https://i.discogs.com/signature/rs:fit/g:sm/q:90/h:600/w:600/cover.jpeg"}]}"""));
        });
        using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        var result = await Provider(client, gate).SearchAsync("AC/DC & Live", "album", 2, Ct);
        Assert.Equal(1, calls); Assert.Equal(500, result.TotalPages); Assert.Equal(Cover, Assert.Single(result.Items).ImageReference);
    }
    [Theory]
    [InlineData("{}")]
    [InlineData("[]")]
    [InlineData("{\"id\":\"13814\",\"title\":\"Bad\"}")]
    [InlineData("{\"id\":1,\"title\":\"Wrong master\"}")]
    [InlineData("{\"id\":13814,\"title\":\"Bad\\nTitle\"}")]
    [InlineData("{\"id\":13814,\"title\":\"A\",\"title\":\"B\"}")]
    [InlineData("{\"id\":13814,\"title\":\"A\",\"year\":{}}")]
    public async Task Malformed_or_mismatched_responses_are_sanitized(string body)
    {
        using var handler = new Handler((_, _) => Task.FromResult(Json(body))); using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        Assert.Equal(ProviderFailure.InvalidResponse, (await Assert.ThrowsAsync<MediaProviderException>(() => Provider(client, gate).GetDetailsAsync("13814", "album", Ct))).Failure);
    }
    [Theory]
    [InlineData("13814", "album", true)] [InlineData("013814", "album", true)] [InlineData("0", "album", false)]
    [InlineData("13814", "song", false)] [InlineData("../13814", "album", false)] [InlineData("2147483648", "album", false)]
    public void Identity_is_a_separate_master_namespace(string id, string type, bool valid)
    {
        Assert.Equal(valid, MediaProviderInput.TryIdentity("discogs", type, id, out var identity));
        if (valid) { Assert.Equal("master", identity.Namespace); Assert.Equal("https://www.discogs.com/master/13814", identity.ExternalUrl); }
    }
    [Theory]
    [InlineData(false, null, null, true)] [InlineData(true, null, "a@example.test", false)]
    [InlineData(true, "test-token", "a@example.test", true)] [InlineData(true, "test-token", "https://example.test/contact", true)]
    [InlineData(true, "bad\r\ntoken", "a@example.test", false)] [InlineData(true, "test-token", "bad contact", false)]
    public void Enabled_configuration_requires_safe_credentials_and_contact(bool enabled, string? token, string? contact, bool valid) =>
        Assert.Equal(valid, new DiscogsOptions { Enabled = enabled, PersonalAccessToken = token, Contact = contact }.IsValid());

    [Fact]
    public async Task Rate_limits_share_cooldown_without_additional_http_requests()
    {
        var calls = 0; var clock = new ManualClock();
        using var handler = new Handler((_, _) => { calls++; var response = Json("{}", HttpStatusCode.TooManyRequests); response.Headers.RetryAfter = new(TimeSpan.FromSeconds(60)); return Task.FromResult(response); });
        using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(clock);
        var provider = Provider(client, gate, clock);
        var first = await Assert.ThrowsAsync<MediaProviderException>(() => provider.GetDetailsAsync("13814", "album", Ct));
        Assert.Equal(ProviderFailure.RateLimited, first.Failure); Assert.Equal(60, first.RetryAfterSeconds);
        await Assert.ThrowsAsync<MediaProviderException>(() => provider.GetDetailsAsync("13814", "album", Ct)); Assert.Equal(1, calls);
    }
    [Fact]
    public async Task Disabled_invalid_and_cancelled_requests_never_use_transport()
    {
        using var handler = new Handler((_, _) => throw new InvalidOperationException("No HTTP expected")); using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        var provider = Provider(client, gate, enabled: false);
        Assert.Equal(ProviderFailure.Disabled, (await Assert.ThrowsAsync<MediaProviderException>(() => provider.GetDetailsAsync("13814", "album", Ct))).Failure);
        await Assert.ThrowsAsync<ArgumentException>(() => provider.GetDetailsAsync("13814", "song", Ct));
        await Assert.ThrowsAsync<ArgumentException>(() => provider.SearchAsync("A", "album", 1, Ct, "Artist"));
        using var cancelled = new CancellationTokenSource(); cancelled.Cancel();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => provider.GetDetailsAsync("13814", "album", cancelled.Token));
    }
    [Fact]
    public async Task Details_cache_expires_after_five_minutes_and_reuses_actual_fetch_timestamp()
    {
        var clock = new ManualClock(); var calls = 0;
        using var handler = new Handler((_, _) => { calls++; return Task.FromResult(Json(Master)); }); using var client = new HttpClient(handler);
        using var gate = new DiscogsRequestGate(clock); using var cache = new ProviderMetadataCache(clock);
        var provider = new CachedMediaProvider(Provider(client, gate, clock), cache);
        var first = await provider.GetDetailsAsync("13814", "album", Ct);
        clock.Advance(TimeSpan.FromMinutes(4)); var second = await provider.GetDetailsAsync("13814", "album", Ct);
        Assert.Equal(first!.DiscogsSource, second!.DiscogsSource); Assert.Equal(1, calls);
        clock.Advance(TimeSpan.FromMinutes(2)); var third = await provider.GetDetailsAsync("13814", "album", Ct);
        Assert.Equal(2, calls); Assert.True(third!.DiscogsSource!.ExpiresAt > first.DiscogsSource!.ExpiresAt);
    }
    [Theory]
    [InlineData("\"bad\"")]
    [InlineData("{}")]
    [InlineData("-1")]
    public async Task Malformed_pagination_is_a_sanitized_provider_failure(string pages)
    {
        using var handler = new Handler((_, _) => Task.FromResult(Json("{\"pagination\":{\"pages\":" + pages + "},\"results\":[]}")));
        using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        Assert.Equal(ProviderFailure.InvalidResponse, (await Assert.ThrowsAsync<MediaProviderException>(() => Provider(client, gate).SearchAsync("Album", "album", 1, Ct))).Failure);
    }
    [Fact]
    public async Task Exhausted_quota_is_not_shortened_by_a_missing_retry_after_header()
    {
        var clock = new ManualClock(); var calls = 0;
        using var handler = new Handler((_, _) =>
        {
            calls++; var response = Json("{}", HttpStatusCode.TooManyRequests);
            response.Headers.Add("X-Discogs-Ratelimit-Remaining", "0"); return Task.FromResult(response);
        });
        using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(clock);
        var provider = Provider(client, gate, clock);
        await Assert.ThrowsAsync<MediaProviderException>(() => provider.GetDetailsAsync("13814", "album", Ct));
        clock.Advance(TimeSpan.FromSeconds(2));
        var second = await Assert.ThrowsAsync<MediaProviderException>(() => provider.GetDetailsAsync("13814", "album", Ct));
        Assert.Equal(58, second.RetryAfterSeconds); Assert.Equal(1, calls);
    }

    [Theory]
    [InlineData("https://evil.test/image.jpg")]
    [InlineData("http://i.discogs.com/signature/cover.jpg")]
    [InlineData("https://i.discogs.com.evil.test/signature/cover.jpg")]
    [InlineData("https://i.discogs.com@evil.test/cover.jpg")]
    [InlineData("https://i.discogs.com:443/signature/cover.jpg")]
    [InlineData("https://i.discogs.com/signature/cover.svg")]
    [InlineData("https://i.discogs.com/signature/cover.jpg?target=http://localhost")]
    [InlineData("https://i.discogs.com/signature/cover.jpg#fragment")]
    [InlineData("https://i.discogs.com/signature/cover.jpg\n")]
    [InlineData("https://i.discogs.com/../cover.jpg")]
    public async Task Unsafe_optional_artwork_is_ignored_without_losing_album_metadata(string url)
    {
        var body = System.Text.Json.JsonSerializer.Serialize(new { id = 13814, title = "Album", images = new[] { new { type = "primary", uri = url } } });
        using var handler = new Handler((_, _) => Task.FromResult(Json(body))); using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        var result = await Provider(client, gate).GetDetailsAsync("13814", "album", Ct);
        Assert.NotNull(result); Assert.Equal("Album", result.Title); Assert.Null(result.ImageReference);
    }
    [Fact]
    public async Task Primary_cover_is_preferred_without_fetching_image_bytes()
    {
        var calls = 0;
        using var handler = new Handler((_, _) => { calls++; return Task.FromResult(Json("""{"id":13814,"title":"Album","images":[{"type":"secondary","uri":"https://i.discogs.com/signature/back.jpg"},{"type":"primary","uri":"https://i.discogs.com/signature/front.jpg"}]}""")); });
        using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        var result = await Provider(client, gate).GetDetailsAsync("13814", "album", Ct);
        Assert.Equal("https://i.discogs.com/signature/front.jpg", result!.ImageReference); Assert.Equal(1, calls);
    }
    [Theory]
    [InlineData("null")]
    [InlineData("{}")]
    [InlineData("[null,42,{}]")]
    public async Task Missing_or_malformed_optional_images_keep_album_importable(string images)
    {
        using var handler = new Handler((_, _) => Task.FromResult(Json("{\"id\":13814,\"title\":\"Album\",\"images\":" + images + "}")));
        using var client = new HttpClient(handler); using var gate = new DiscogsRequestGate(TimeProvider.System);
        Assert.Null((await Provider(client, gate).GetDetailsAsync("13814", "album", Ct))!.ImageReference);
    }

}
