using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using RateFreak.Application.MetadataImport;
using RateFreak.Infrastructure.Persistence;

namespace RateFreak.Infrastructure.Providers.Discogs;

// Provider fields are a renewable snapshot. Opinion/list records and source identities are independent.
public sealed class DiscogsLifecycle(RateFreakDbContext db, IEnumerable<IMediaProvider> providers,
    IOptions<DiscogsOptions> options, TimeProvider clock, DiscogsRefreshState refreshState)
{
    private const long MaintenanceLock = 81432946401;
    internal static Task AcquireWriterAsync(RateFreakDbContext context, CancellationToken ct) =>
        context.Database.ExecuteSqlInterpolatedAsync($"SELECT pg_advisory_xact_lock({MaintenanceLock})", ct);

    public async Task ReconcileAsync(CancellationToken ct)
    {
        var now = clock.GetUtcNow();
        var cutoff = now.AddHours(-4);
        var enabled = options.Value.Enabled;
        await using var tx = await db.Database.BeginTransactionAsync(ct);
        await AcquireWriterAsync(db, ct);
        await db.Database.ExecuteSqlInterpolatedAsync($"""
            UPDATE media_items m SET title = 'Unavailable Discogs album', description = NULL,
                release_date = NULL, image_reference = NULL, metadata = jsonb_build_object(),
                revision = revision + 1, updated_at = {now}
            WHERE EXISTS (SELECT 1 FROM media_external_ids x WHERE x.media_item_id = m.id AND x.provider = 'discogs'
                AND (NOT {enabled} OR x.last_synced_at IS NULL OR x.last_synced_at <= {cutoff} OR x.last_synced_at > {now}))
                AND (m.title <> 'Unavailable Discogs album' OR m.description IS NOT NULL OR m.release_date IS NOT NULL
                     OR m.image_reference IS NOT NULL OR m.metadata <> jsonb_build_object())
            """, ct);
        await tx.CommitAsync(ct);
    }

    public async Task RefreshAsync(CancellationToken ct)
    {
        var provider = providers.LastOrDefault(p => p.Capability.Name == "discogs");
        if (provider?.Capability.Enabled != true) return;
        var cutoff = clock.GetUtcNow().AddHours(-3);
        var ids = await db.MediaExternalIds.AsNoTracking().Where(x => x.Provider == "discogs" &&
            (x.LastSyncedAt == null || x.LastSyncedAt <= cutoff || x.LastSyncedAt > clock.GetUtcNow() ||
             db.MediaItems.Any(m => m.Id == x.MediaItemId && m.Title != "Unavailable Discogs album" && !EF.Functions.JsonContains(m.Metadata, """{"discogsSource":{"artworkChecked":true}}"""))))
            .OrderBy(x => x.Id.CompareTo(refreshState.Cursor) <= 0).ThenBy(x => x.Id).Select(x => x.Id).Take(20).ToArrayAsync(ct);
        foreach (var id in ids)
        {
            refreshState.Cursor = id;
            var mapping = await db.MediaExternalIds.AsNoTracking().SingleAsync(x => x.Id == id, ct);
            ExternalMediaResult? details;
            try { details = await provider.GetDetailsAsync(mapping.ExternalId, "album", ct); }
            catch (MediaProviderException error)
            {
                // A bad source must not starve healthy albums. Global outages/quota stop this batch.
                if (error.Failure == ProviderFailure.InvalidResponse) continue;
                break;
            }
            await using var tx = await db.Database.BeginTransactionAsync(ct);
            await AcquireWriterAsync(db, ct);
            var current = await db.MediaExternalIds.SingleAsync(x => x.Id == id, ct);
            var item = await db.MediaItems.SingleAsync(x => x.Id == mapping.MediaItemId, ct);
            if (details is null)
            {
                item.RefreshProviderFields("Unavailable Discogs album", null, null, null, "{}", clock.GetUtcNow());
                // The last checked timestamp also backs off authoritative misses.
                current.MarkSynchronized(clock.GetUtcNow());
            }
            else
            {
                var source = DiscogsSource.FromMetadata(details.Metadata);
                if (details.Provider != "discogs" || details.Type != "album" || details.ExternalId != mapping.ExternalId || source?.Id != mapping.ExternalId)
                    throw new MediaProviderException(ProviderFailure.InvalidResponse);
                var fetchedAt = source.ExpiresAt.AddHours(-4);
                if (source.ExpiresAt <= clock.GetUtcNow() || fetchedAt > clock.GetUtcNow()) continue;
                if (current.LastSyncedAt is null || current.LastSyncedAt <= fetchedAt)
                {
                    item.RefreshProviderFields(details.Title, null, null, details.ImageReference, details.Metadata.GetRawText(), clock.GetUtcNow());
                    current.MarkSynchronized(fetchedAt);
                }
            }
            await db.SaveChangesAsync(ct);
            await tx.CommitAsync(ct);
            db.ChangeTracker.Clear();
        }
    }
}
