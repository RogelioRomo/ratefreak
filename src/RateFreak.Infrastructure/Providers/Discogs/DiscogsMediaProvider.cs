using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using RateFreak.Application.MetadataImport;

namespace RateFreak.Infrastructure.Providers.Discogs;

public sealed class DiscogsMediaProvider(HttpClient client, IOptions<DiscogsOptions> options,
    DiscogsRequestGate gate, TimeProvider clock, ILogger<DiscogsMediaProvider> logger) : IMediaProvider
{
    private readonly DiscogsOptions settings = options.Value;
    public ProviderCapability Capability => new("discogs", settings.Enabled, ["album"], "Album metadata provided by Discogs.", "https://www.discogs.com");
    public async Task<ExternalSearchPage> SearchAsync(string query, string type, int page, CancellationToken cancellationToken, string? artist = null)
    {
        if (type != "album" || !MediaProviderInput.ValidSearch("discogs", query, artist) || page is < 1 or > 500) throw new ArgumentException("Invalid provider search input.");
        var fetchedAt = clock.GetUtcNow();
        using var json = await GetJsonAsync($"database/search?type=master&q={Uri.EscapeDataString(query.Trim())}&per_page=20&page={page.ToString(CultureInfo.InvariantCulture)}", cancellationToken);
        if (json is null || json.RootElement.ValueKind != JsonValueKind.Object || !json.RootElement.TryGetProperty("results", out var rows) || rows.ValueKind != JsonValueKind.Array || rows.GetArrayLength() > 20) throw DiscogsMapping.Invalid();
        var pages = 1;
        if (json.RootElement.TryGetProperty("pagination", out var pagination) && pagination.ValueKind == JsonValueKind.Object && pagination.TryGetProperty("pages", out var total))
        {
            if (total.ValueKind != JsonValueKind.Number || !total.TryGetInt32(out var count) || count < 0) throw DiscogsMapping.Invalid();
            pages = Math.Clamp(count, 1, 500);
        }
        return new("discogs", page, rows.EnumerateArray().Select(row => DiscogsMapping.Map(row, true, fetchedAt)).ToArray()) { TotalPages = pages };
    }
    public async Task<ExternalMediaResult?> GetDetailsAsync(string externalId, string type, CancellationToken cancellationToken)
    {
        if (!MediaProviderInput.TryIdentity("discogs", type, externalId, out var identity)) throw new ArgumentException("Invalid provider identity.");
        var fetchedAt = clock.GetUtcNow();
        using var json = await GetJsonAsync("masters/" + identity.ExternalId, cancellationToken);
        if (json is null) return null;
        var result = DiscogsMapping.Map(json.RootElement, false, fetchedAt);
        if (result.ExternalId != identity.ExternalId) throw DiscogsMapping.Invalid();
        return result;
    }
    private async Task<JsonDocument?> GetJsonAsync(string path, CancellationToken caller)
    {
        caller.ThrowIfCancellationRequested();
        if (!settings.Enabled) throw new MediaProviderException(ProviderFailure.Disabled);
        await gate.EnterAsync(caller);
        using var timeout = new CancellationTokenSource(TimeSpan.FromMilliseconds(settings.TimeoutMilliseconds), clock);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(caller, timeout.Token);
        try
        {
            for (var attempt = 0; attempt < 2; attempt++)
            {
                await gate.PaceAsync(deadline.Token);
                using var request = new HttpRequestMessage(HttpMethod.Get, "https://api.discogs.com/" + path);
                request.Headers.Authorization = new AuthenticationHeaderValue("Discogs", "token=" + settings.PersonalAccessToken);
                request.Headers.UserAgent.ParseAdd(settings.UserAgent); request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
                HttpResponseMessage response;
                try { response = await client.SendAsync(request, HttpCompletionOption.ResponseHeadersRead, deadline.Token); }
                catch (HttpRequestException) when (attempt == 0) { continue; }
                using (response)
                {
                    if (response.StatusCode == HttpStatusCode.NotFound) return null;
                    if (response.Headers.TryGetValues("X-Discogs-Ratelimit-Remaining", out var remaining) && remaining.FirstOrDefault() == "0")
                        gate.Cooldown(TimeSpan.FromSeconds(60));
                    if (response.StatusCode is HttpStatusCode.TooManyRequests or HttpStatusCode.ServiceUnavailable)
                    {
                        var seconds = response.Headers.RetryAfter?.Delta?.TotalSeconds ?? (response.Headers.RetryAfter?.Date - clock.GetUtcNow())?.TotalSeconds ?? 60;
                        var retry = (int)Math.Clamp(Math.Ceiling(seconds), 1, 86400); gate.Cooldown(TimeSpan.FromSeconds(retry));
                        throw new MediaProviderException(ProviderFailure.RateLimited, retry);
                    }
                    if (attempt == 0 && response.StatusCode is HttpStatusCode.RequestTimeout or HttpStatusCode.InternalServerError or HttpStatusCode.BadGateway or HttpStatusCode.GatewayTimeout) continue;
                    if (!response.IsSuccessStatusCode)
                    {
                        logger.LogWarning("Discogs request failed with status {StatusCode}", (int)response.StatusCode);
                        throw new MediaProviderException(ProviderFailure.Unavailable);
                    }
                    if (response.Content.Headers.ContentLength > 1024 * 1024) throw DiscogsMapping.Invalid();
                    await using var stream = await response.Content.ReadAsStreamAsync(deadline.Token);
                    using var buffer = new MemoryStream(); var bytes = new byte[8192]; int read;
                    while ((read = await stream.ReadAsync(bytes, deadline.Token)) != 0)
                    { if (buffer.Length + read > 1024 * 1024) throw DiscogsMapping.Invalid(); buffer.Write(bytes, 0, read); }
                    return JsonDocument.Parse(buffer.ToArray(), new JsonDocumentOptions { MaxDepth = 32, AllowDuplicateProperties = false });
                }
            }
            throw new MediaProviderException(ProviderFailure.Unavailable);
        }
        catch (OperationCanceledException) when (!caller.IsCancellationRequested) { throw new MediaProviderException(ProviderFailure.Timeout); }
        catch (HttpRequestException) { throw new MediaProviderException(ProviderFailure.Unavailable); }
        catch (IOException) { throw new MediaProviderException(ProviderFailure.Unavailable); }
        catch (JsonException) { throw DiscogsMapping.Invalid(); }
        finally { gate.Exit(); }
    }
}
