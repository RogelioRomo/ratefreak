using System.Globalization;
using System.Text.Json;
using System.Text.Json.Serialization;
using RateFreak.Domain.Catalog;

namespace RateFreak.Application.MetadataImport;

public sealed record ExternalMediaResult(string Provider, string ExternalId, string Type, string Title,
    string? Description, DateOnly? ReleaseDate, string? ImageReference, JsonElement Metadata)
{
    public DiscogsSource? DiscogsSource => DiscogsSource.FromMetadata(Metadata);
}
public sealed record ExternalSearchPage(string Provider, int Page, IReadOnlyList<ExternalMediaResult> Items)
{
    public int TotalPages { get; init; } = 1;
}
public sealed record ProviderCapability(string Name, bool Enabled, IReadOnlyList<string> SupportedTypes,
    string Attribution, string AttributionUrl);

public interface IMediaProvider
{
    ProviderCapability Capability { get; }
    Task<ExternalSearchPage> SearchAsync(string query, string type, int page, CancellationToken cancellationToken, string? artist = null);
    Task<ExternalMediaResult?> GetDetailsAsync(string externalId, string type, CancellationToken cancellationToken);
}

public enum ProviderFailure { Disabled, Unavailable, RateLimited, Timeout, InvalidResponse, Busy }
public sealed class MediaProviderException(ProviderFailure failure, int? retryAfterSeconds = null) : Exception("Metadata provider request failed.")
{
    public ProviderFailure Failure { get; } = failure;
    public int? RetryAfterSeconds { get; } = retryAfterSeconds;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public sealed record ImportMediaRequest(string? Provider, string? ExternalId, string? MediaType);
public sealed record ImportMediaResult(Guid MediaId, bool Created);
public interface IMediaImportService
{
    Task<ImportMediaResult?> ImportAsync(string provider, string externalId, string type, CancellationToken cancellationToken);
}

public static class MediaProviderInput
{
    public static bool ValidSearch(string provider, string query, string? artist)
    {
        var music = provider == "musicbrainz";
        return RateFreak.Domain.Collections.CollectionRules.ValidText(query.Trim(), 200, allowBlank: music)
            && !query.Any(char.IsControl)
            && (artist is null || music
                && RateFreak.Domain.Collections.CollectionRules.ValidText(artist.Trim(), 200, allowBlank: true)
                && !artist.Any(char.IsControl))
            && (!string.IsNullOrWhiteSpace(query) || music && !string.IsNullOrWhiteSpace(artist));
    }

    public static bool TryId(string? input, out string canonical)
    {
        canonical = "";
        if (string.IsNullOrEmpty(input) || input.Length > 10 || input.Any(c => c is < '0' or > '9') ||
            !int.TryParse(input, NumberStyles.None, CultureInfo.InvariantCulture, out var value) || value <= 0) return false;
        canonical = value.ToString(CultureInfo.InvariantCulture);
        return true;
    }

    public static bool ValidType(string? type) => type is MediaTypes.Movie or MediaTypes.TvShow;

    public static bool TryIdentity(string? provider, string? type, string? externalId, out ProviderIdentity identity)
    {
        identity = null!;
        if (provider == "openlibrary" && type == MediaTypes.Book && externalId is { Length: >= 4 and <= 18 }
            && externalId.StartsWith("OL", StringComparison.Ordinal) && externalId.EndsWith('W')
            && externalId[2] is >= '1' and <= '9' && externalId.AsSpan(2, externalId.Length - 3).IndexOfAnyExceptInRange('0', '9') < 0)
        {
            identity = new(provider, "work", externalId, $"https://openlibrary.org/works/{externalId}"); return true;
        }
        if (provider == "tmdb" && ValidType(type) && TryId(externalId, out var tmdbId))
        {
            var ns = type == MediaTypes.Movie ? "movie" : "tv";
            identity = new(provider, ns, tmdbId, $"https://www.themoviedb.org/{ns}/{tmdbId}"); return true;
        }
        if (provider == "discogs" && type == MediaTypes.Album && TryId(externalId, out var discogsId))
        {
            identity = new(provider, "master", discogsId, $"https://www.discogs.com/master/{discogsId}"); return true;
        }
        if (provider == "igdb" && type == MediaTypes.VideoGame && TryId(externalId, out var igdbId))
        {
            identity = new(provider, "game", igdbId, null); return true;
        }
        if (provider == "musicbrainz" && type is (MediaTypes.Album or MediaTypes.Song) && externalId is { Length: 36 }
            && Guid.TryParseExact(externalId, "D", out var uuid) && uuid != Guid.Empty)
        {
            var id = uuid.ToString("D");
            var ns = type == MediaTypes.Song ? "recording" : "release-group";
            identity = new(provider, ns, id, $"https://musicbrainz.org/{ns}/{id}"); return true;
        }
        return false;
    }
}
