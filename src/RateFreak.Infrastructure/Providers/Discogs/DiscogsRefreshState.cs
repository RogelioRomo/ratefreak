namespace RateFreak.Infrastructure.Providers.Discogs;

// One background refresher per instance rotates through due identities, even when a source fails.
public sealed class DiscogsRefreshState
{
    public Guid Cursor { get; set; }
}
