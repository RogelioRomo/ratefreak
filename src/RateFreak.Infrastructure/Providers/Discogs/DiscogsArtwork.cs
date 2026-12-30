using System.Text.Json;
using System.Text.RegularExpressions;

namespace RateFreak.Infrastructure.Providers.Discogs;

internal static class DiscogsArtwork
{
    // Preserve signed URLs exactly. Only the current Discogs image CDN and raster formats are allowed.
    internal static string? Reference(JsonElement row, string property)
    {
        if (row.ValueKind != JsonValueKind.Object || !row.TryGetProperty(property, out var value) || value.ValueKind != JsonValueKind.String) return null;
        var url = value.GetString();
        return url is { Length: <= 2048 } && Regex.IsMatch(url,
            @"\Ahttps://i\.discogs\.com/[A-Za-z0-9_/:,=-]+\.(?:jpe?g|png|webp)\z", RegexOptions.CultureInvariant) ? url : null;
    }

    internal static string? Select(JsonElement row, bool search)
    {
        if (search) return Reference(row, "cover_image") ?? Reference(row, "thumb");
        if (!row.TryGetProperty("images", out var images) || images.ValueKind != JsonValueKind.Array) return null;
        string? fallback = null;
        foreach (var image in images.EnumerateArray().Take(100))
        {
            var url = Reference(image, "uri") ?? Reference(image, "uri150");
            if (url is null) continue;
            fallback ??= url;
            if (image.TryGetProperty("type", out var type) && type.ValueKind == JsonValueKind.String && type.GetString() == "primary") return url;
        }
        return fallback;
    }
}
