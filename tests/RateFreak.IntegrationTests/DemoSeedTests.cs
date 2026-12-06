using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Authentication.Cookies;
using System.Security.Claims;
using Microsoft.AspNetCore.Identity;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Options;
using Npgsql;
using RateFreak.Domain.Catalog;
using RateFreak.Infrastructure.Authentication;
using RateFreak.Infrastructure.Demo;
using RateFreak.Infrastructure.Persistence;
using Testcontainers.PostgreSql;

namespace RateFreak.IntegrationTests;

[Trait("Category", "Database")]
public sealed class DemoSeedTests : IAsyncLifetime
{
    private readonly PostgreSqlContainer pg = new PostgreSqlBuilder("postgres:17").Build();
    private static CancellationToken Ct => TestContext.Current.CancellationToken;
    private static readonly Guid InstanceId = Guid.Parse("22222222-2222-2222-2222-222222222222");
    private string DatabaseName => new NpgsqlConnectionStringBuilder(pg.GetConnectionString()).Database!;
    private RateFreakDbContext Db() => new(new DbContextOptionsBuilder<RateFreakDbContext>().UseNpgsql(pg.GetConnectionString()).Options);
    private static DemoProvisioning Provisioning(RateFreakDbContext db, bool enabled = true, Guid? instanceId = null) =>
        new(db, Options.Create(new DemoOptions { Enabled = enabled, InstanceId = instanceId ?? InstanceId }));

    public async ValueTask InitializeAsync() { await pg.StartAsync(Ct); await using var db = Db(); await db.Database.MigrateAsync(Ct); }
    public async ValueTask DisposeAsync() => await pg.DisposeAsync();
    private async Task Seed()
    {
        await using var db = Db();
        await Provisioning(db).InitializeAsync(DatabaseName, Ct);
        await Provisioning(db).SeedAsync(DatabaseName, Ct);
    }
    private static AccountUser User(string handle) => new()
    {
        Id = Guid.NewGuid(), UserName = handle, NormalizedUserName = handle.ToUpperInvariant(),
        Email = handle + "@example.invalid", NormalizedEmail = handle.ToUpperInvariant() + "@EXAMPLE.INVALID", DisplayName = handle
    };
    private static Task<int> Count(RateFreakDbContext db, string table)
    {
        if (table is not ("demo_instances" or "demo_accounts" or "demo_fixture_media" or "user_logins" or "user_roles" or "account_recovery_states"))
            throw new ArgumentException("Only explicitly listed test tables may be counted.", nameof(table));
        var query = $"SELECT count(*)::int AS \"Value\" FROM {table}";
        return db.Database.SqlQueryRaw<int>(query).SingleAsync(Ct);
    }

    [Fact]
    public async Task Seeding_refuses_an_unmarked_database_without_creating_accounts_or_marker()
    {
        await using var db = Db();
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db).SeedAsync(DatabaseName, Ct));
        Assert.Equal(0, await Count(db, "demo_instances"));
        Assert.Empty(await db.Users.ToListAsync(Ct));
        Assert.Empty(await db.MediaItems.ToListAsync(Ct));
    }

    [Fact]
    public async Task Initialization_and_seed_require_demo_mode_exact_database_and_matching_instance()
    {
        await using var db = Db();
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db, false).InitializeAsync(DatabaseName, Ct));
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db).InitializeAsync("wrong_database", Ct));
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db, instanceId: Guid.Empty).InitializeAsync(DatabaseName, Ct));
        Assert.Equal(0, await Count(db, "demo_instances"));
        await Provisioning(db).InitializeAsync(DatabaseName, Ct);
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db, false).SeedAsync(DatabaseName, Ct));
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db).SeedAsync("wrong_database", Ct));
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db, instanceId: Guid.NewGuid()).SeedAsync(DatabaseName, Ct));
        Assert.Empty(await db.Users.ToListAsync(Ct));
    }

    [Theory]
    [InlineData("account")]
    [InlineData("catalog")]
    [InlineData("category")]
    [InlineData("completed_setup")]
    [InlineData("missing_setup")]
    public async Task Initialization_never_converts_a_populated_or_previously_initialized_ordinary_database(string existing)
    {
        await using var db = Db();
        if (existing == "account") db.Users.Add(User("ordinary"));
        if (existing == "catalog") db.MediaItems.Add(new MediaItem("movie", "Ordinary catalog record"));
        if (existing == "category") db.Categories.Add(new Category("Ordinary category", "public", null));
        await db.SaveChangesAsync(Ct);
        if (existing == "completed_setup") await db.Database.ExecuteSqlRawAsync("UPDATE installation_state SET completed_at = now()", Ct);
        if (existing == "missing_setup") await db.Database.ExecuteSqlRawAsync("DELETE FROM installation_state", Ct);
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db).InitializeAsync(DatabaseName, Ct));
        Assert.Equal(0, await Count(db, "demo_instances"));
        if (existing == "account") Assert.Equal("ordinary", (await db.Users.SingleAsync(Ct)).UserName);
        if (existing == "catalog") Assert.Equal("Ordinary catalog record", (await db.MediaItems.SingleAsync(Ct)).Title);
    }

    [Fact]
    public async Task Seed_is_repeatable_and_preserves_visitor_activity_and_fixture_dates()
    {
        await Seed();
        await using var db = Db();
        var original = await db.MediaItems.AsNoTracking().OrderBy(x => x.Id).Select(x => new { x.Id, x.Title, x.CreatedAt }).ToListAsync(Ct);
        Assert.Equal(30, original.Count);
        Assert.Equal(7, await db.Users.CountAsync(Ct));
        Assert.Equal(6, await db.Collections.CountAsync(Ct));
        Assert.Equal(6, await db.MediaItems.Select(x => x.MediaType).Distinct().CountAsync(Ct));
        Assert.True(await db.LibraryEntries.CountAsync(Ct) > 20);
        Assert.True(await db.Reviews.AnyAsync(x => x.IsSpoiler, Ct));
        Assert.True(await db.Ratings.AnyAsync(x => x.Score == 4.5m, Ct));
        Assert.All(await db.MediaItems.ToListAsync(Ct), item => Assert.StartsWith("/images/demo/", item.ImageReference));
        var visitor = User("visitor");
        db.Users.Add(visitor); await db.SaveChangesAsync(Ct);
        var ownReview = new RateFreak.Domain.PersonalMedia.Review(visitor.Id, original[0].Id, "My visitor review", false);
        db.Reviews.Add(ownReview); await db.SaveChangesAsync(Ct);
        await db.Database.ExecuteSqlInterpolatedAsync($"INSERT INTO demo_accounts (user_id,instance_id,is_fixture,session_id,created_at,expires_at) VALUES ({visitor.Id},{InstanceId},false,{Guid.NewGuid()},now(),now()+interval '2 hours')", Ct);
        await Provisioning(db).InitializeAsync(DatabaseName, Ct);
        var repeated = await Provisioning(db).SeedAsync(DatabaseName, Ct);
        Assert.True(repeated.AlreadySeeded);
        Assert.Equal(original, await db.MediaItems.AsNoTracking().OrderBy(x => x.Id).Select(x => new { x.Id, x.Title, x.CreatedAt }).ToListAsync(Ct));
        Assert.Equal("My visitor review", (await db.Reviews.SingleAsync(x => x.Id == ownReview.Id, Ct)).Body);
        Assert.Equal(8, await db.Users.CountAsync(Ct));
        Assert.Equal(30, await Count(db, "demo_fixture_media"));
    }

    [Fact]
    public async Task Concurrent_seed_commands_create_one_fixture_set()
    {
        await using var a = Db(); await using var b = Db();
        await Provisioning(a).InitializeAsync(DatabaseName, Ct);
        var results = await Task.WhenAll(Provisioning(a).SeedAsync(DatabaseName, Ct), Provisioning(b).SeedAsync(DatabaseName, Ct));
        Assert.Single(results, r => r.AlreadySeeded);
        Assert.Single(results, r => !r.AlreadySeeded);
        Assert.Equal(30, await a.MediaItems.CountAsync(Ct));
        Assert.Equal(7, await a.Users.CountAsync(Ct));
    }

    [Fact]
    public async Task Provisioning_failure_rolls_back_the_entire_seed_and_can_retry()
    {
        await using var db = Db();
        await Provisioning(db).InitializeAsync(DatabaseName, Ct);
        await db.Database.ExecuteSqlRawAsync("CREATE FUNCTION reject_demo_review() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic failure'; END $$; CREATE TRIGGER reject_demo_review BEFORE INSERT ON reviews FOR EACH ROW EXECUTE FUNCTION reject_demo_review()", Ct);
        await Assert.ThrowsAnyAsync<Exception>(() => Provisioning(db).SeedAsync(DatabaseName, Ct));
        await using var check = Db();
        Assert.Empty(await check.Users.ToListAsync(Ct)); Assert.Empty(await check.MediaItems.ToListAsync(Ct));
        Assert.Equal(0, await Count(check, "demo_accounts"));
        Assert.Equal(0, await check.Database.SqlQueryRaw<int>("SELECT fixture_version AS \"Value\" FROM demo_instances").SingleAsync(Ct));
        await check.Database.ExecuteSqlRawAsync("DROP TRIGGER reject_demo_review ON reviews; DROP FUNCTION reject_demo_review()", Ct);
        await Provisioning(check).SeedAsync(DatabaseName, Ct);
        Assert.Equal(30, await check.MediaItems.CountAsync(Ct));
    }

    [Fact]
    public async Task Seed_rejects_collisions_and_unknown_versions_without_repairing_data()
    {
        await using var db = Db(); await Provisioning(db).InitializeAsync(DatabaseName, Ct);
        var ordinary = User("collision"); db.Users.Add(ordinary); await db.SaveChangesAsync(Ct);
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db).SeedAsync(DatabaseName, Ct));
        Assert.Single(await db.Users.ToListAsync(Ct));
        db.Users.Remove(ordinary); await db.SaveChangesAsync(Ct);
        await db.Database.ExecuteSqlRawAsync("UPDATE demo_instances SET fixture_version = 99", Ct);
        await Assert.ThrowsAsync<InvalidOperationException>(() => Provisioning(db).SeedAsync(DatabaseName, Ct));
        Assert.Empty(await db.MediaItems.ToListAsync(Ct));
    }

    [Fact]
    public async Task Fixtures_have_no_signin_credentials_and_cannot_be_edited_or_deleted()
    {
        await Seed(); await using var db = Db();
        Assert.All(await db.Users.ToListAsync(Ct), user => Assert.Null(user.PasswordHash));
        Assert.Equal(0, await Count(db, "user_logins")); Assert.Equal(0, await Count(db, "user_roles"));
        Assert.Equal(0, await Count(db, "account_recovery_states"));
        foreach (var sql in new[]
        {
            "UPDATE users SET bio = 'tampered'", "DELETE FROM users", "UPDATE media_items SET title = 'tampered'",
            "UPDATE reviews SET body = 'tampered'", "DELETE FROM ratings", "DELETE FROM user_media",
            "UPDATE collections SET name = 'tampered'", "DELETE FROM collection_items", "DELETE FROM demo_accounts",
            "DELETE FROM demo_fixture_media", "UPDATE catalog_categories SET name = 'tampered'"
        })
        {
            var failure = await Assert.ThrowsAsync<PostgresException>(() => db.Database.ExecuteSqlRawAsync(sql, Ct));
            Assert.Equal(PostgresErrorCodes.CheckViolation, failure.SqlState);
        }
        var visitor = User("writable"); db.Users.Add(visitor); await db.SaveChangesAsync(Ct);
        await db.Database.ExecuteSqlInterpolatedAsync($"UPDATE users SET bio = 'Visitor edit' WHERE id = {visitor.Id}", Ct);
        await db.Database.ExecuteSqlInterpolatedAsync($"DELETE FROM users WHERE id = {visitor.Id}", Ct);
        Assert.Equal(7, await db.Users.CountAsync(Ct));
        await using var factory = new ApiFactory(connectionString: pg.GetConnectionString());
        using var client = factory.CreateClient(new WebApplicationFactoryClientOptions { BaseAddress = new Uri("https://localhost") });
        var token = await client.GetFromJsonAsync<JsonElement>("/api/v1/auth/csrf", Ct);
        client.DefaultRequestHeaders.Add("X-CSRF-TOKEN", token.GetProperty("requestToken").GetString());
        var fixture = await db.Users.FirstAsync(Ct);
        await using (var scope = factory.Services.CreateAsyncScope())
        {
            // Characterize the Identity path used by the HTTP login: fixture
            // denial must happen before Identity tries to record failed attempts.
            var signin = scope.ServiceProvider.GetRequiredService<SignInManager<AccountUser>>();
            var managedFixture = await scope.ServiceProvider.GetRequiredService<UserManager<AccountUser>>().FindByIdAsync(fixture.Id.ToString());
            var check = await signin.CheckPasswordSignInAsync(managedFixture!, "No-shared-password-72", lockoutOnFailure: true);
            Assert.True(check.IsLockedOut);
        }
        using var login = await client.PostAsJsonAsync("/api/v1/auth/login", new { email = fixture.Email, password = "No-shared-password-72" }, Ct);
        Assert.Equal(HttpStatusCode.Unauthorized, login.StatusCode);
    }

    private sealed class WorkerProbe : IHostedService
    {
        public bool Started { get; private set; }
        public Task StartAsync(CancellationToken ct) { Started = true; return Task.CompletedTask; }
        public Task StopAsync(CancellationToken ct) => Task.CompletedTask;
    }

    [Theory]
    [InlineData("unmarked")]
    [InlineData("unseeded")]
    [InlineData("wrong_instance")]
    public async Task Demo_host_requires_a_matching_seeded_instance_before_background_workers_start(string state)
    {
        await using var db = Db();
        if (state != "unmarked") await Provisioning(db).InitializeAsync(DatabaseName, Ct);
        if (state == "wrong_instance") await Provisioning(db).SeedAsync(DatabaseName, Ct);
        var probe = new WorkerProbe();
        await using var factory = new ApiFactory(connectionString: pg.GetConnectionString(),
            configureServices: services => services.AddSingleton<IHostedService>(probe),
            configurationOverrides: new Dictionary<string, string?>
            {
                ["Demo:Enabled"] = "true", ["Demo:InstanceId"] = (state == "wrong_instance" ? Guid.NewGuid() : InstanceId).ToString()
            });
        Assert.Throws<InvalidOperationException>(() => factory.CreateClient());
        Assert.False(probe.Started);
    }

    [Fact]
    public async Task Seeded_demo_host_exposes_read_only_catalog_without_sessions()
    {
        await Seed();
        await using var factory = new ApiFactory(connectionString: pg.GetConnectionString(), configurationOverrides:
            new Dictionary<string, string?> { ["Demo:Enabled"] = "true", ["Demo:InstanceId"] = InstanceId.ToString() });
        using var client = factory.CreateClient(new WebApplicationFactoryClientOptions { BaseAddress = new Uri("https://localhost") });
        var capabilities = await client.GetFromJsonAsync<JsonElement>("/api/v1/demo/capabilities", Ct);
        Assert.True(capabilities.GetProperty("demoMode").GetBoolean());
        Assert.True(capabilities.GetProperty("applicationAccess").GetBoolean());
        using var denied = await client.GetAsync("/api/v1/media", Ct);
        Assert.Equal(HttpStatusCode.OK, denied.StatusCode);
        var status = await client.GetFromJsonAsync<JsonElement>("/api/v1/setup/status", Ct);
        Assert.False(status.GetProperty("required").GetBoolean());
    }

    [Fact]
    public async Task Demo_reads_exclude_unclassified_catalog_accounts_reviews_ratings_comments_and_collections()
    {
        await Seed(); await using var db = Db();
        var outsider = User("outside_seed"); outsider.SecurityStamp = Guid.NewGuid().ToString("N"); db.Users.Add(outsider);
        var media = new MediaItem("movie", "Not a sample title"); db.MediaItems.Add(media);
        await db.SaveChangesAsync(Ct);
        var fixtureMedia = await db.MediaItems.FirstAsync(x => x.Id != media.Id, Ct);
        var review = new RateFreak.Domain.PersonalMedia.Review(outsider.Id, fixtureMedia.Id, "Unclassified review", false);
        db.Reviews.Add(review); db.Ratings.Add(new(outsider.Id, fixtureMedia.Id, 5m));
        var collection = new RateFreak.Domain.Collections.Collection(outsider.Id, "Unclassified collection", null, "public");
        db.Collections.Add(collection); await db.SaveChangesAsync(Ct);
        var fixtureReview = await db.Reviews.FirstAsync(x => x.UserId != outsider.Id, Ct);
        var comment = new RateFreak.Domain.Social.ReviewComment(outsider.Id, fixtureReview.Id, "Unclassified comment", false);
        db.ReviewComments.Add(comment); await db.SaveChangesAsync(Ct);
        await using var factory = new ApiFactory(connectionString: pg.GetConnectionString(), configurationOverrides:
            new Dictionary<string,string?> { ["Demo:Enabled"] = "true", ["Demo:InstanceId"] = InstanceId.ToString() });
        using var client = factory.CreateClient(new WebApplicationFactoryClientOptions { BaseAddress = new Uri("https://localhost") });
        foreach (var path in new[] { $"media/{media.Id}", $"users/{outsider.Id}", "users/by-handle/outside_seed", $"reviews/{review.Id}", $"comments/{comment.Id}", $"collections/{collection.Id}" })
        {
            using var response = await client.GetAsync("/api/v1/" + path, Ct);
            Assert.Equal(HttpStatusCode.NotFound, response.StatusCode);
        }
        // Supply a genuinely protected Identity ticket. Demo authentication must
        // ignore it before querying/updating security stamps or renewing cookies.
        var cookieOptions = factory.Services.GetRequiredService<IOptionsMonitor<CookieAuthenticationOptions>>().Get(IdentityConstants.ApplicationScheme);
        var principal = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim(ClaimTypes.NameIdentifier, outsider.Id.ToString()), new Claim("AspNet.Identity.SecurityStamp", outsider.SecurityStamp!) }, IdentityConstants.ApplicationScheme));
        var ticket = cookieOptions.TicketDataFormat.Protect(new AuthenticationTicket(principal,
            new AuthenticationProperties { ExpiresUtc = DateTimeOffset.UtcNow.AddHours(1) }, IdentityConstants.ApplicationScheme));
        client.DefaultRequestHeaders.Add("Cookie", "__Host-ratefreak.session=" + ticket);
        using var me = await client.GetAsync("/api/v1/users/me", Ct);
        Assert.Equal(HttpStatusCode.Unauthorized, me.StatusCode); Assert.False(me.Headers.Contains("Set-Cookie"));
        foreach (var path in new[] { "auth/login", "auth/register", "auth/logout", "demo/session", "setup" })
        {
            using var forbidden = await client.PostAsJsonAsync("/api/v1/" + path, new {}, Ct);
            Assert.Equal(HttpStatusCode.Forbidden, forbidden.StatusCode); Assert.False(forbidden.Headers.Contains("Set-Cookie"));
        }
        using var own = await client.GetAsync("/api/v1/media?ownOnly=true", Ct);
        Assert.Equal(HttpStatusCode.Unauthorized, own.StatusCode);
        using var cookieRead = await client.GetAsync("/api/v1/media", Ct);
        Assert.Equal(HttpStatusCode.OK, cookieRead.StatusCode); Assert.False(cookieRead.Headers.Contains("Set-Cookie"));
        var catalog = await client.GetFromJsonAsync<JsonElement>("/api/v1/media?pageSize=100", Ct);
        Assert.Equal(30, catalog.GetProperty("totalCount").GetInt32());
        var ratings = await client.GetFromJsonAsync<JsonElement>($"/api/v1/media/{fixtureMedia.Id}/ratings", Ct);
        Assert.Equal(7, ratings.GetProperty("count").GetInt32());
        foreach (var path in new[] { $"media/{fixtureMedia.Id}/reviews", $"reviews/{fixtureReview.Id}/comments", "collections", $"collections/{DemoFixturesCollectionId}/items", "categories" })
        {
            using var response = await client.GetAsync("/api/v1/" + path, Ct);
            Assert.Equal(HttpStatusCode.OK, response.StatusCode);
            var body = await response.Content.ReadAsStringAsync(Ct);
            Assert.DoesNotContain("Unclassified", body); Assert.DoesNotContain("outside_seed", body);
        }
        using var normalFactory = new ApiFactory(connectionString: pg.GetConnectionString());
        using var normal = normalFactory.CreateClient(new WebApplicationFactoryClientOptions { BaseAddress = new Uri("https://localhost") });
        using var normalRead = await normal.GetAsync($"/api/v1/media/{media.Id}", Ct);
        Assert.Equal(HttpStatusCode.OK, normalRead.StatusCode);
    }
    private const string DemoFixturesCollectionId = "de000000-0006-0000-0000-000000000001";

    [Fact]
    public async Task Session_metadata_rejects_missing_nonfinite_or_reversed_lifetimes_and_fixture_sessions()
    {
        await Seed(); await using var db = Db();
        var visitor = User("metadata"); db.Users.Add(visitor); await db.SaveChangesAsync(Ct);
        foreach (var values in new[]
        {
            "false,NULL,now(),now()+interval '2 hours',NULL",
            "false,gen_random_uuid(),now(),now()-interval '1 hour',NULL",
            "false,gen_random_uuid(),now(),'infinity'::timestamptz,NULL",
            "false,gen_random_uuid(),now(),now()+interval '2 hours',now()-interval '1 hour'",
            "true,gen_random_uuid(),now(),NULL,NULL"
        })
        {
            // All value fragments above are closed, literal test cases.
            var query = $"INSERT INTO demo_accounts (user_id,instance_id,is_fixture,session_id,created_at,expires_at,revoked_at) VALUES ('{visitor.Id}','{InstanceId}',{values})";
            var error = await Assert.ThrowsAsync<PostgresException>(() => db.Database.ExecuteSqlRawAsync(query, Ct));
            Assert.Equal(PostgresErrorCodes.CheckViolation, error.SqlState);
        }
        var sessionId = Guid.NewGuid();
        await db.Database.ExecuteSqlInterpolatedAsync($"INSERT INTO demo_accounts (user_id,instance_id,is_fixture,session_id,created_at,expires_at) VALUES ({visitor.Id},{InstanceId},false,{sessionId},now(),now()+interval '2 hours')", Ct);
        var second = User("duplicate_session"); db.Users.Add(second); await db.SaveChangesAsync(Ct);
        var duplicate = await Assert.ThrowsAsync<PostgresException>(() => db.Database.ExecuteSqlInterpolatedAsync($"INSERT INTO demo_accounts (user_id,instance_id,is_fixture,session_id,created_at,expires_at) VALUES ({second.Id},{InstanceId},false,{sessionId},now(),now()+interval '2 hours')", Ct));
        Assert.Equal(PostgresErrorCodes.UniqueViolation, duplicate.SqlState);
        var extension = await Assert.ThrowsAsync<PostgresException>(() => db.Database.ExecuteSqlInterpolatedAsync($"UPDATE demo_accounts SET expires_at = expires_at + interval '1 hour' WHERE user_id = {visitor.Id}", Ct));
        Assert.Equal(PostgresErrorCodes.CheckViolation, extension.SqlState);
        await db.Database.ExecuteSqlInterpolatedAsync($"UPDATE demo_accounts SET revoked_at = now() WHERE user_id = {visitor.Id}", Ct);
        var unrevocation = await Assert.ThrowsAsync<PostgresException>(() => db.Database.ExecuteSqlInterpolatedAsync($"UPDATE demo_accounts SET revoked_at = NULL WHERE user_id = {visitor.Id}", Ct));
        Assert.Equal(PostgresErrorCodes.CheckViolation, unrevocation.SqlState);
        await db.Database.ExecuteSqlInterpolatedAsync($"DELETE FROM users WHERE id = {visitor.Id}", Ct);
        Assert.Equal(7, await Count(db, "demo_accounts"));
    }

    [Fact]
    public async Task Downgrade_refuses_to_strip_classification_from_a_marked_demo_database()
    {
        await Seed(); await using var db = Db();
        await Assert.ThrowsAsync<PostgresException>(() => db.GetService<IMigrator>().MigrateAsync("20261127222703_AddSongs", Ct));
        Assert.Equal(7, await Count(db, "demo_accounts"));
        Assert.Equal(30, await db.MediaItems.CountAsync(Ct));
    }
}
