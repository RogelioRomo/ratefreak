using System.Net;
using System.Net.Http.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using RateFreak.Application.Moderation;
using RateFreak.Domain.Catalog;
using RateFreak.Infrastructure.Persistence;
using static RateFreak.IntegrationTests.CustomCatalogClient;

namespace RateFreak.IntegrationTests;
public sealed class ProviderItemManagementTests(AccountDatabase database) : IClassFixture<AccountDatabase>
{
    private static CancellationToken Ct => TestContext.Current.CancellationToken;
    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Only_current_staff_can_edit_remove_and_restore_provider_items(bool moderator)
    {
        await using var factory = new ApiFactory(connectionString: database.ConnectionString);
        using var staff = Client(factory); using var admin = Client(factory); using var reader = Client(factory);
        var staffId = await SignIn(staff, Ct); var adminId = await SignIn(admin, Ct); await SignIn(reader, Ct);
        await using var db = new RateFreakDbContext(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(database.ConnectionString).Options);
        var item = new MediaItem("movie", "Provider title", "Original description"); db.Add(item); await db.SaveChangesAsync(Ct);
        var path = $"/api/v1/media/{item.Id}";
        Assert.Equal(HttpStatusCode.NotFound, (await staff.GetAsync(path + "/manage", Ct)).StatusCode);
        await using var scope = factory.Services.CreateAsyncScope();
        var moderation = scope.ServiceProvider.GetRequiredService<IModerationService>();
        await moderation.AppointAdminAsync(adminId, "Provider test administrator", Ct);
        if (moderator) await moderation.ModeratorAsync(adminId, staffId, true, "Provider test moderator", Ct);
        else await moderation.AppointAdminAsync(staffId, "Provider test staff", Ct);
        var managed = await Json(await staff.GetAsync(path + "/manage", Ct), Ct);
        var categoryId = managed.GetProperty("category").GetProperty("id").GetGuid();
        var input = new { title = "Corrected provider title", description = "Corrected description", categoryId, expectedRevision = 1 };
        Assert.Equal(HttpStatusCode.NotFound, (await reader.PatchAsJsonAsync(path, input, Ct)).StatusCode);
        var updated = await Json(await staff.PatchAsJsonAsync(path, input, Ct), Ct);
        Assert.Equal("Corrected provider title", updated.GetProperty("title").GetString());
        Assert.Equal(HttpStatusCode.Conflict, (await staff.PatchAsJsonAsync(path, input, Ct)).StatusCode);
        await Json(await staff.PostAsJsonAsync(path + "/archive", new { expectedRevision = 2 }, Ct), Ct);
        Assert.Equal(HttpStatusCode.NotFound, (await reader.GetAsync(path, Ct)).StatusCode);
        Assert.Equal(HttpStatusCode.OK, (await staff.GetAsync(path + "/manage", Ct)).StatusCode);
        var restored = await Json(await staff.PostAsJsonAsync(path + "/restore", new { expectedRevision = 3 }, Ct), Ct);
        Assert.Equal("public", restored.GetProperty("visibility").GetString());
        Assert.Equal(HttpStatusCode.OK, (await reader.GetAsync(path, Ct)).StatusCode);
        if (moderator) await moderation.ModeratorAsync(adminId, staffId, false, "Revoke test moderator", Ct);
        else await moderation.RevokeAdminAsync(adminId, staffId, "Revoke test administrator", Ct);
        Assert.Equal(HttpStatusCode.NotFound, (await staff.GetAsync(path + "/manage", Ct)).StatusCode);
        Assert.Equal(HttpStatusCode.NotFound, (await staff.PostAsJsonAsync(path + "/archive", new { expectedRevision = 4 }, Ct)).StatusCode);
    }
    [Fact]
    public async Task Provider_artwork_can_only_be_replaced_by_current_staff()
    {
        var root = Path.Combine(Path.GetTempPath(), "ratefreak-provider-artwork-" + Guid.NewGuid().ToString("N"));
        try
        {
            await using var factory = new ApiFactory(connectionString: database.ConnectionString, configureServices: services => services.Configure<RateFreak.Infrastructure.Artwork.ArtworkOptions>(o => { o.Enabled = true; o.RootPath = root; }));
            using var staff = Client(factory); using var reader = Client(factory);
            var staffId = await SignIn(staff, Ct); await SignIn(reader, Ct);
            await using var scope = factory.Services.CreateAsyncScope();
            await scope.ServiceProvider.GetRequiredService<IModerationService>().AppointAdminAsync(staffId, "Artwork test administrator", Ct);
            await using var db = new RateFreakDbContext(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(database.ConnectionString).Options);
            var item = new MediaItem("movie", "Provider artwork title"); db.Add(item); await db.SaveChangesAsync(Ct);
            using var bitmap = new SkiaSharp.SKBitmap(2, 2); bitmap.Erase(SkiaSharp.SKColors.Blue);
            using var image = SkiaSharp.SKImage.FromBitmap(bitmap); using var data = image.Encode(SkiaSharp.SKEncodedImageFormat.Png, 100);
            async Task<HttpResponseMessage> Upload(HttpClient client)
            {
                using var form = new MultipartFormDataContent(); form.Add(new StringContent("1"), "expectedRevision");
                form.Add(new ByteArrayContent(data.ToArray()), "file", "poster.png");
                return await client.PutAsync($"/api/v1/media/{item.Id}/artwork", form, Ct);
            }
            Assert.Equal(HttpStatusCode.NotFound, (await Upload(reader)).StatusCode);
            var updated = await Json(await Upload(staff), Ct);
            var url = updated.GetProperty("imageReference").GetString()!;
            Assert.Equal(HttpStatusCode.OK, (await reader.GetAsync(url, Ct)).StatusCode);
            Assert.Equal(HttpStatusCode.Conflict, (await Upload(staff)).StatusCode);
        }
        finally { if (Directory.Exists(root)) Directory.Delete(root, true); }
    }

}
