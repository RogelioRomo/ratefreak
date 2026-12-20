using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using RateFreak.Application.MetadataImport;

namespace RateFreak.Infrastructure.Providers.MusicBrainz;

public sealed class MusicBrainzMediaProvider(HttpClient client,IOptions<MusicBrainzOptions> options,
    MusicBrainzRequestGate gate,TimeProvider clock,ILogger<MusicBrainzMediaProvider> logger) : IMediaProvider
{
    private readonly MusicBrainzOptions settings=options.Value;
    public ProviderCapability Capability => new("musicbrainz",settings.Enabled,["album","song"],"Music metadata provided by MusicBrainz.","https://musicbrainz.org");
    public async Task<ExternalSearchPage> SearchAsync(string query,string type,int page,CancellationToken cancellationToken, string? artist = null)
    {
        if (type is not ("album" or "song") || !MediaProviderInput.ValidSearch("musicbrainz", query, artist) || page is <1 or >500) throw new ArgumentException("Invalid provider search input.");
        static string Literal(string value) => value.Trim().Replace("\\", "\\\\", StringComparison.Ordinal).Replace("\"", "\\\"", StringComparison.Ordinal);
        var terms = new List<string>();
        if (!string.IsNullOrWhiteSpace(query)) terms.Add($"{(type == "song" ? "recording" : "releasegroup")}:\"{Literal(query)}\"");
        if (!string.IsNullOrWhiteSpace(artist)) terms.Add($"artist:\"{Literal(artist)}\"");
        if (type == "album") terms.Add("primarytype:album");
        var search = string.Join(" AND ", terms);
        var entity = type == "song" ? "recording" : "release-group";
        using var json=await GetJsonAsync($"{entity}?query={Uri.EscapeDataString(search)}&limit=20&offset={((page-1)*20).ToString(CultureInfo.InvariantCulture)}&fmt=json",cancellationToken);
        if (json is null || json.RootElement.ValueKind!=JsonValueKind.Object || !json.RootElement.TryGetProperty(type == "song" ? "recordings" : "release-groups",out var rows) || rows.ValueKind!=JsonValueKind.Array || rows.GetArrayLength()>20)
            throw new MediaProviderException(ProviderFailure.InvalidResponse);
        var items=new List<ExternalMediaResult>();
        foreach (var row in rows.EnumerateArray()) { var mapped=MusicBrainzMapping.Map(row,type); if(mapped is not null) items.Add(mapped); }
        return new("musicbrainz",page,items) { TotalPages = json.RootElement.TryGetProperty("count", out var total) && total.TryGetInt32(out var count) ? Math.Clamp((int)Math.Ceiling(count / 20d), 1, 500) : 1 };
    }
    public async Task<ExternalMediaResult?> GetDetailsAsync(string externalId,string type,CancellationToken cancellationToken)
    {
        if (!MediaProviderInput.TryIdentity("musicbrainz",type,externalId,out var identity)) throw new ArgumentException("Invalid provider identity.");
        var includes = type == "song" ? "artist-credits+releases+release-groups" : "artist-credits";
        using var json=await GetJsonAsync($"{identity.Namespace}/{identity.ExternalId}?inc={includes}&fmt=json",cancellationToken);
        if (json is null) return null;
        var mapped=MusicBrainzMapping.Map(json.RootElement,type);
        // Check identity even when a valid non-album response is excluded.
        if (json.RootElement.ValueKind!=JsonValueKind.Object || !json.RootElement.TryGetProperty("id",out var id)
            || id.ValueKind!=JsonValueKind.String || !Guid.TryParseExact(id.GetString(),"D",out var uuid) || uuid.ToString("D")!=identity.ExternalId)
            throw new MediaProviderException(ProviderFailure.InvalidResponse);
        return mapped;
    }
    private async Task<JsonDocument?> GetJsonAsync(string path,CancellationToken caller)
    {
        caller.ThrowIfCancellationRequested();
        if (!settings.Enabled) throw new MediaProviderException(ProviderFailure.Disabled);
        try { await gate.EnterAsync(caller); }
        catch (MediaProviderException error) when (error.Failure == ProviderFailure.Busy)
        {
            logger.LogInformation("MusicBrainz request rejected by the local queue before upstream access.");
            throw;
        }
        using var timeout=new CancellationTokenSource(TimeSpan.FromMilliseconds(settings.TimeoutMilliseconds),clock);
        using var deadline=CancellationTokenSource.CreateLinkedTokenSource(caller,timeout.Token);
        try
        {
            for(var attempt=0;attempt<2;attempt++)
            {
                await gate.PaceAsync(deadline.Token);
                using var request=new HttpRequestMessage(HttpMethod.Get,"https://musicbrainz.org/ws/2/"+path);
                request.Headers.UserAgent.ParseAdd(settings.UserAgent); request.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
                HttpResponseMessage response;
                try { response=await client.SendAsync(request,HttpCompletionOption.ResponseHeadersRead,deadline.Token); }
                catch(HttpRequestException) when(attempt==0)
                { logger.LogWarning("MusicBrainz upstream connection failed on attempt {Attempt}; retrying once.", attempt + 1); continue; }
                using(response)
                {
                    if(response.StatusCode==HttpStatusCode.NotFound) return null;
                    if (!response.IsSuccessStatusCode)
                        logger.LogWarning("MusicBrainz upstream returned HTTP {StatusCode} on attempt {Attempt}.", (int)response.StatusCode, attempt + 1);
                    var delay=RetryDelay(response.Headers.RetryAfter);
                    var retry=delay is { } duration ? (int?)Math.Clamp(Math.Ceiling(duration.TotalSeconds),1,86400) : null;
                    var limited=response.StatusCode is HttpStatusCode.TooManyRequests or HttpStatusCode.ServiceUnavailable;
                    if(limited) gate.Cooldown(delay ?? TimeSpan.FromSeconds(1));
                    var transient=response.StatusCode is HttpStatusCode.RequestTimeout or HttpStatusCode.InternalServerError or HttpStatusCode.BadGateway or HttpStatusCode.GatewayTimeout;
                    if(attempt==0 && (transient || limited && (delay ?? TimeSpan.FromSeconds(1))<=TimeSpan.FromSeconds(1))) continue;
                    if(!response.IsSuccessStatusCode)
                    {
                        throw new MediaProviderException(limited?ProviderFailure.RateLimited:ProviderFailure.Unavailable,limited?retry??1:null);
                    }
                    if(response.Content.Headers.ContentLength>1024*1024) throw new MediaProviderException(ProviderFailure.InvalidResponse);
                    await using var stream=await response.Content.ReadAsStreamAsync(deadline.Token);
                    using var buffer=new MemoryStream(); var bytes=new byte[8192]; int read;
                    while((read=await stream.ReadAsync(bytes,deadline.Token))!=0)
                    { if(buffer.Length+read>1024*1024) throw new MediaProviderException(ProviderFailure.InvalidResponse); buffer.Write(bytes,0,read); }
                    return JsonDocument.Parse(buffer.ToArray(),new JsonDocumentOptions { MaxDepth=32,AllowDuplicateProperties=false });
                }
            }
            throw new MediaProviderException(ProviderFailure.Unavailable);
        }
        catch(OperationCanceledException) when(!caller.IsCancellationRequested)
        { logger.LogWarning("MusicBrainz operation exceeded its upstream time budget."); throw new MediaProviderException(ProviderFailure.Timeout); }
        catch(HttpRequestException)
        { logger.LogWarning("MusicBrainz upstream connection failed after retry."); throw new MediaProviderException(ProviderFailure.Unavailable); }
        catch(IOException) { throw new MediaProviderException(ProviderFailure.Unavailable); }
        catch(JsonException) { throw new MediaProviderException(ProviderFailure.InvalidResponse); }
        finally { gate.Exit(); }
    }
    private TimeSpan? RetryDelay(RetryConditionHeaderValue? header)
    {
        var duration=header?.Delta ?? header?.Date-clock.GetUtcNow();
        return duration is null ? null : duration < TimeSpan.FromSeconds(1) ? TimeSpan.FromSeconds(1) : duration;
    }
}
