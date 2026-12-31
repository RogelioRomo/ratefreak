using System.Text.Json;
using System.Text.Json.Serialization;
namespace RateFreak.Application.MetadataImport;

public sealed record DiscogsSource(
    [property: JsonPropertyName("id")] string Id,
    [property: JsonPropertyName("expiresAt")] DateTimeOffset ExpiresAt)
{
    [JsonPropertyName("artworkChecked")]
    public bool ArtworkChecked { get; init; }

    public static DiscogsSource? FromMetadata(string metadata)
    {
        using var json = JsonDocument.Parse(metadata);
        return FromMetadata(json.RootElement);
    }
    public static DiscogsSource? FromMetadata(JsonElement metadata)
    {
        if (metadata.ValueKind != JsonValueKind.Object || !metadata.TryGetProperty("discogsSource", out var source) || source.ValueKind != JsonValueKind.Object ||
            !source.TryGetProperty("id", out var id) || id.ValueKind != JsonValueKind.String || !MediaProviderInput.TryId(id.GetString(), out var canonical) || canonical != id.GetString() ||
            !source.TryGetProperty("expiresAt", out var expires) || expires.ValueKind != JsonValueKind.String || !expires.TryGetDateTimeOffset(out var expiry)) return null;
        return new(canonical, expiry) { ArtworkChecked = source.TryGetProperty("artworkChecked", out var checkedValue) && checkedValue.ValueKind == JsonValueKind.True };
    }
}
