using System.Globalization;
using System.Text.Json;
using RateFreak.Application.MetadataImport;

namespace RateFreak.Infrastructure.Providers.Discogs;

internal static class DiscogsMapping
{
    internal static MediaProviderException Invalid() => new(ProviderFailure.InvalidResponse);
    internal static ExternalMediaResult Map(JsonElement row, bool search, DateTimeOffset fetchedAt)
    {
        try { return MapCore(row, search, fetchedAt); }
        catch (Exception e) when (e is InvalidOperationException or FormatException or ArgumentException) { throw Invalid(); }
    }
    private static ExternalMediaResult MapCore(JsonElement row, bool search, DateTimeOffset fetchedAt)
    {
        if (row.ValueKind != JsonValueKind.Object || !row.TryGetProperty("id", out var idValue) || !idValue.TryGetInt32(out var number) || number <= 0) throw Invalid();
        var id = number.ToString(CultureInfo.InvariantCulture);
        if (search && Text(row, "type", 20) != "master") throw Invalid();
        var title = Text(row, "title", 300) ?? throw Invalid();
        string? artist = null;
        if (!search && row.TryGetProperty("artists", out var artists))
        {
            if (artists.ValueKind != JsonValueKind.Array || artists.GetArrayLength() > 50) throw Invalid();
            artist = string.Join(", ", artists.EnumerateArray().Select(a => Text(a, "name", 300) ?? throw Invalid()));
            if (artist.Length > 2000) throw Invalid();
        }
        int? year = null;
        if (row.TryGetProperty("year", out var value) && value.ValueKind != JsonValueKind.Null)
        {
            if (value.ValueKind == JsonValueKind.Number && value.TryGetInt32(out var y)) year = y;
            else if (value.ValueKind == JsonValueKind.String && int.TryParse(value.GetString(), NumberStyles.None, CultureInfo.InvariantCulture, out y)) year = y;
            else throw Invalid();
            if (year == 0) year = null;
            if (year is < 1 or > 9999) throw Invalid();
        }
        // Keep allowlisted metadata and a direct cover URL. Never fetch image bytes or retain raw responses.
        var source = new DiscogsSource(id, fetchedAt.AddHours(4)) { ArtworkChecked = true };
        var metadata = JsonSerializer.SerializeToElement(new { artistCredit = artist, firstReleaseDate = year?.ToString("D4", CultureInfo.InvariantCulture), discogsSource = source });
        return new("discogs", id, "album", title, null, null, DiscogsArtwork.Select(row, search), metadata);
    }
    private static string? Text(JsonElement row, string name, int max)
    {
        if (row.ValueKind != JsonValueKind.Object || !row.TryGetProperty(name, out var value) || value.ValueKind == JsonValueKind.Null) return null;
        if (value.ValueKind != JsonValueKind.String || value.GetString() is not { } text || string.IsNullOrWhiteSpace(text) || text.Length > max || text.Any(char.IsControl)) throw Invalid();
        return text.Trim();
    }
}
