using RateFreak.Application.MetadataImport;

namespace RateFreak.Infrastructure.Providers.Igdb;

// Enforce the current policy outside the response cache, including cache hits and in-flight requests.
internal sealed class PolicyCheckedIgdbProvider(IMediaProvider inner, IgdbContentPolicy policy) : IMediaProvider
{
    public ProviderCapability Capability
    {
        get
        {
            var capability = inner.Capability;
            if (!capability.Enabled) return capability;
            try { return capability with { Enabled = !policy.Read().Terminated }; }
            catch (IOException) { return capability with { Enabled = false }; }
        }
    }
    public async Task<ExternalSearchPage> SearchAsync(string query, string type, int page, CancellationToken ct, string? artist = null)
    {
        policy.ForOperation();
        var result = await inner.SearchAsync(query, type, page, ct, artist);
        var current = policy.ForOperation();
        return result with { Items = result.Items.Select(current.Filter).OfType<ExternalMediaResult>().ToArray() };
    }

    public async Task<ExternalMediaResult?> GetDetailsAsync(string externalId, string type, CancellationToken ct)
    {
        if (!MediaProviderInput.TryIdentity("igdb", type, externalId, out var identity)) throw new ArgumentException("Invalid IGDB identity.");
        if (policy.ForOperation().Blocks(identity.Namespace, identity.ExternalId)) return null;
        var details = await inner.GetDetailsAsync(identity.ExternalId, type, ct);
        return policy.ForOperation().Filter(details);
    }
}
