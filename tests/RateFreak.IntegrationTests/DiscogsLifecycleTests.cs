using System.Text.Json;
using System.Net;
using System.Net.Http.Json;
using Microsoft.Extensions.DependencyInjection;
using static RateFreak.IntegrationTests.CustomCatalogClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Options;
using RateFreak.Application.MetadataImport;
using RateFreak.Domain.Catalog;
using RateFreak.Domain.Collections;
using RateFreak.Domain.PersonalMedia;
using RateFreak.Infrastructure.Authentication;
using RateFreak.Infrastructure.Persistence;
using RateFreak.Infrastructure.Providers.Discogs;

namespace RateFreak.IntegrationTests;

public sealed class DiscogsLifecycleTests : IAsyncLifetime
{
    // Lifecycle operations sweep the catalog and refresh bounded batches. Each test
    // needs its own database so other tests cannot add competing due identities.
    private readonly AccountDatabase database = new();
    public ValueTask InitializeAsync() => database.InitializeAsync();
    public ValueTask DisposeAsync() => database.DisposeAsync();
    private static CancellationToken Ct => TestContext.Current.CancellationToken;
    private sealed class Clock(DateTimeOffset now) : TimeProvider
    {
        public DateTimeOffset Now { get; set; } = now;
        public override DateTimeOffset GetUtcNow() => Now;
    }
    private sealed class Provider(Clock clock) : IMediaProvider
    {
        public Dictionary<string, int> CallsById { get; } = [];
        public string Title { get; set; } = "Refreshed title";
        public bool Fail { get; set; }
        public string? Image { get; set; }
        public bool Missing { get; set; }
        public HashSet<string> InvalidIds { get; } = [];
        public ProviderCapability Capability => new("discogs", true, ["album"], "Discogs", "https://www.discogs.com");
        public Task<ExternalSearchPage> SearchAsync(string query, string type, int page, CancellationToken ct, string? artist = null) => throw new NotSupportedException();
        public Task<ExternalMediaResult?> GetDetailsAsync(string id, string type, CancellationToken ct)
        {
            CallsById[id] = CallsById.GetValueOrDefault(id) + 1;
            if (InvalidIds.Contains(id)) throw new MediaProviderException(ProviderFailure.InvalidResponse);
            if (Fail) throw new MediaProviderException(ProviderFailure.Unavailable);
            return Task.FromResult<ExternalMediaResult?>(Missing ? null : new("discogs", id, "album", Title, null, null, Image,
                JsonSerializer.SerializeToElement(new { artistCredit = "Artist", discogsSource = new DiscogsSource(id, clock.Now.AddHours(4)) { ArtworkChecked = true } })));
        }
    }
    private RateFreakDbContext Db() => new(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(database.ConnectionString).Options);
    private static MediaItem Album(string id, Clock clock) => new("album", "Original title", metadata: JsonSerializer.Serialize(new { discogsSource = new DiscogsSource(id, clock.Now.AddHours(4)) { ArtworkChecked = true } }));

    [Fact]
    public async Task Expiry_removes_only_provider_fields_and_preserves_opinions_and_memberships()
    {
        await using var db = Db(); var clock = new Clock(DateTimeOffset.FromUnixTimeMilliseconds(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds())); var provider = new Provider(clock);
        var handle = "discogs_" + Guid.NewGuid().ToString("N")[..16];
        var user = new AccountUser { Id = Guid.NewGuid(), UserName = handle, NormalizedUserName = handle.ToUpperInvariant(), Email = handle + "@example.test", NormalizedEmail = handle.ToUpperInvariant() + "@EXAMPLE.TEST", DisplayName = "Reader" };
        var album = Album("13814", clock); var collection = new Collection(user.Id, "My albums", null, "private");
        var mapping = new MediaExternalId(album.Id, "discogs", "master", "13814", "https://www.discogs.com/master/13814", clock.Now);
        db.AddRange(user, album, mapping, collection, new Rating(user.Id, album.Id, 4), new LibraryEntry(user.Id, album.Id, "completed", null, null), new CollectionItem(collection.Id, album.Id, 0));
        await db.SaveChangesAsync(Ct);
        var lifecycle = new DiscogsLifecycle(db, [provider], Options.Create(new DiscogsOptions { Enabled = true }), clock, new DiscogsRefreshState());
        clock.Now = clock.Now.AddHours(4); provider.Fail = true;
        await lifecycle.RefreshAsync(Ct); await lifecycle.ReconcileAsync(Ct); db.ChangeTracker.Clear();
        var result = await db.MediaItems.SingleAsync(m => m.Id == album.Id, Ct);
        Assert.Equal("Unavailable Discogs album", result.Title); Assert.Equal("{}", result.Metadata);
        Assert.Null(result.ImageReference); Assert.Null(result.Description); Assert.Null(result.ReleaseDate);
        Assert.Equal(4, (await db.Ratings.SingleAsync(r => r.MediaItemId == album.Id, Ct)).Score);
        Assert.True(await db.LibraryEntries.AnyAsync(x => x.MediaItemId == album.Id, Ct));
        Assert.True(await db.CollectionItems.AnyAsync(x => x.MediaItemId == album.Id, Ct));
        Assert.True(await db.MediaExternalIds.AnyAsync(x => x.Id == mapping.Id, Ct));
        provider.Fail = false; await lifecycle.RefreshAsync(Ct); db.ChangeTracker.Clear();
        Assert.Equal("Refreshed title", (await db.MediaItems.SingleAsync(m => m.Id == album.Id, Ct)).Title);
        Assert.Equal(clock.Now, (await db.MediaExternalIds.SingleAsync(x => x.Id == mapping.Id, Ct)).LastSyncedAt);
    }
    [Fact]
    public async Task Disabling_discogs_clears_its_snapshot_without_touching_musicbrainz()
    {
        await using var db = Db(); var clock = new Clock(DateTimeOffset.FromUnixTimeMilliseconds(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()));
        var discogs = Album("999", clock); var musicbrainz = new MediaItem("album", "MusicBrainz album");
        db.AddRange(discogs, musicbrainz, new MediaExternalId(discogs.Id, "discogs", "master", "999", lastSyncedAt: clock.Now));
        await db.SaveChangesAsync(Ct);
        await new DiscogsLifecycle(db, [], Options.Create(new DiscogsOptions { Enabled = false }), clock, new DiscogsRefreshState()).ReconcileAsync(Ct);
        db.ChangeTracker.Clear(); Assert.Equal("Unavailable Discogs album", (await db.MediaItems.SingleAsync(x => x.Id == discogs.Id, Ct)).Title);
        Assert.Equal("MusicBrainz album", (await db.MediaItems.SingleAsync(x => x.Id == musicbrainz.Id, Ct)).Title);
    }
    [Fact]
    public async Task Authoritative_removal_clears_a_snapshot_before_expiry()
    {
        await using var db = Db(); var clock = new Clock(DateTimeOffset.FromUnixTimeMilliseconds(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds())); var provider = new Provider(clock) { Missing = true };
        var album = Album("1000", clock); db.AddRange(album, new MediaExternalId(album.Id, "discogs", "master", "1000", lastSyncedAt: clock.Now)); await db.SaveChangesAsync(Ct);
        clock.Now = clock.Now.AddHours(3);
        await new DiscogsLifecycle(db, [provider], Options.Create(new DiscogsOptions { Enabled = true }), clock, new DiscogsRefreshState()).RefreshAsync(Ct);
        db.ChangeTracker.Clear(); Assert.Equal("Unavailable Discogs album", (await db.MediaItems.SingleAsync(x => x.Id == album.Id, Ct)).Title);
    }
    [Fact]
    public async Task Discogs_is_listed_imported_idempotently_and_credited_in_catalog_and_library()
    {
        var clock = new Clock(DateTimeOffset.FromUnixTimeMilliseconds(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()));
        var provider = new Provider(clock) { Title = "Imported Discogs " + Guid.NewGuid().ToString("N") };
        // Keep this assertion independent of fixture execution order and the catalog's first page.
        await using var db = Db();
        var preceding = Enumerable.Range(0, 21).Select(n => new MediaItem("album", $"A preceding album {n}")).ToArray();
        db.AddRange(preceding);
        await db.SaveChangesAsync(Ct);
        await using var factory = new ApiFactory(connectionString: database.ConnectionString, configureServices: services =>
        {
            services.Configure<DiscogsOptions>(o => { o.Enabled = true; o.PersonalAccessToken = "test-token"; o.Contact = "a@example.test"; });
            services.AddSingleton<IMediaProvider>(provider);
        });
        using var client = Client(factory); await SignIn(client, Ct);
        var capabilities = await Json(await client.GetAsync("/api/v1/media/providers", Ct), Ct);
        Assert.True(capabilities.EnumerateArray().Single(x => x.GetProperty("name").GetString() == "discogs").GetProperty("enabled").GetBoolean());
        var request = new { provider = "discogs", externalId = "1001", mediaType = "album" };
        var imported = await Json(await client.PostAsJsonAsync("/api/v1/media/import", request, Ct), Ct, HttpStatusCode.Created);
        var id = imported.GetProperty("mediaId").GetGuid();
        var repeated = await Json(await client.PostAsJsonAsync("/api/v1/media/import", request, Ct), Ct);
        Assert.Equal(id, repeated.GetProperty("mediaId").GetGuid()); Assert.False(repeated.GetProperty("created").GetBoolean());
        var details = await Json(await client.GetAsync($"/api/v1/media/{id}", Ct), Ct);
        Assert.Equal("1001", details.GetProperty("discogsSource").GetProperty("id").GetString());
        Assert.Equal("master", details.GetProperty("externalIds")[0].GetProperty("namespace").GetString());
        var catalog = await Json(await client.GetAsync("/api/v1/media?type=album&q=" + Uri.EscapeDataString(provider.Title), Ct), Ct);
        Assert.Equal("1001", catalog.GetProperty("items").EnumerateArray().Single(x => x.GetProperty("id").GetGuid() == id).GetProperty("discogsSource").GetProperty("id").GetString());
        var library = await Json(await client.PutAsJsonAsync($"/api/v1/users/me/library/{id}", new { status = "completed" }, Ct), Ct);
        Assert.Equal("1001", library.GetProperty("media").GetProperty("discogsSource").GetProperty("id").GetString());
        var listed = await Json(await client.GetAsync("/api/v1/users/me/library", Ct), Ct);
        Assert.Equal("1001", listed.GetProperty("items")[0].GetProperty("media").GetProperty("discogsSource").GetProperty("id").GetString());
    }

    [Fact]
    public async Task Malformed_sources_do_not_starve_later_refresh_batches()
    {
        await using var db = Db(); var clock = new Clock(DateTimeOffset.FromUnixTimeMilliseconds(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()));
        var provider = new Provider(clock); var mappings = new List<MediaExternalId>();
        for (var n = 0; n < 25; n++)
        {
            var id = (20000 + n).ToString(System.Globalization.CultureInfo.InvariantCulture);
            var album = Album(id, clock); var mapping = new MediaExternalId(album.Id, "discogs", "master", id, lastSyncedAt: clock.Now);
            db.AddRange(album, mapping); mappings.Add(mapping);
        }
        await db.SaveChangesAsync(Ct);
        var ordered = mappings.OrderBy(m => m.Id).ToArray();
        provider.InvalidIds.UnionWith(ordered.Take(20).Select(m => m.ExternalId));
        clock.Now = clock.Now.AddHours(3);
        var lifecycle = new DiscogsLifecycle(db, [provider], Options.Create(new DiscogsOptions { Enabled = true }), clock, new DiscogsRefreshState());
        await lifecycle.RefreshAsync(Ct); await lifecycle.RefreshAsync(Ct); db.ChangeTracker.Clear();
        foreach (var mapping in ordered.Skip(20))
            Assert.Equal("Refreshed title", (await db.MediaItems.SingleAsync(x => x.Id == mapping.MediaItemId, Ct)).Title);
    }

    [Theory]
    [InlineData("https://i.discogs.com/signature/front.jpg")]
    [InlineData(null)]
    public async Task Legacy_imports_are_checked_once_for_direct_cover_urls(string? image)
    {
        await using var db = Db(); var clock = new Clock(DateTimeOffset.FromUnixTimeMilliseconds(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds()));
        var provider = new Provider(clock) { Image = image }; var id = image is null ? "30001" : "30000";
        var album = new MediaItem("album", "Legacy album", metadata: JsonSerializer.Serialize(new { discogsSource = new DiscogsSource(id, clock.Now.AddHours(4)) }));
        db.AddRange(album, new MediaExternalId(album.Id, "discogs", "master", id, lastSyncedAt: clock.Now)); await db.SaveChangesAsync(Ct);
        var lifecycle = new DiscogsLifecycle(db, [provider], Options.Create(new DiscogsOptions { Enabled = true }), clock, new DiscogsRefreshState());
        for (var round = 0; round < 4; round++) await lifecycle.RefreshAsync(Ct);
        db.ChangeTracker.Clear();
        var result = await db.MediaItems.SingleAsync(m => m.Id == album.Id, Ct);
        Assert.Equal(image, result.ImageReference); Assert.True(DiscogsSource.FromMetadata(result.Metadata)!.ArtworkChecked);
        var calls = provider.CallsById[id]; await lifecycle.RefreshAsync(Ct); Assert.Equal(calls, provider.CallsById[id]);
    }

}
