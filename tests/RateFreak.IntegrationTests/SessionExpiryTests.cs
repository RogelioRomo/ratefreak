using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.AspNetCore.Authentication.Cookies;
using Microsoft.AspNetCore.Identity;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Options;

namespace RateFreak.IntegrationTests;

[Trait("Category", "Database")]
public sealed class SessionExpiryTests(AccountDatabase database) : IClassFixture<AccountDatabase>
{
    private static CancellationToken Cancellation => TestContext.Current.CancellationToken;

    private sealed class Clock : TimeProvider
    {
        private DateTimeOffset now = DateTimeOffset.UtcNow;
        public override DateTimeOffset GetUtcNow() => now;
        public void Advance(TimeSpan elapsed) => now += elapsed;
    }

    private ApiFactory Factory(Clock clock) => new(connectionString: database.ConnectionString,
        configureServices: services =>
        {
            services.PostConfigure<CookieAuthenticationOptions>(IdentityConstants.ApplicationScheme,
                options => options.TimeProvider = clock);
            services.PostConfigure<SecurityStampValidatorOptions>(options => options.TimeProvider = clock);
        });

    private static HttpClient Client(ApiFactory factory, string? cookie = null)
    {
        var client = factory.CreateClient(new WebApplicationFactoryClientOptions
        {
            BaseAddress = new Uri("https://localhost"), AllowAutoRedirect = false,
            HandleCookies = cookie is null
        });
        if (cookie is not null) client.DefaultRequestHeaders.Add("Cookie", cookie);
        return client;
    }

    private static async Task<string> Login(ApiFactory factory, bool keepSignedIn = false)
    {
        using var client = Client(factory);
        using var csrf = await client.GetAsync("/api/v1/auth/csrf", Cancellation);
        csrf.EnsureSuccessStatusCode();
        var token = await csrf.Content.ReadFromJsonAsync<JsonElement>(Cancellation);
        client.DefaultRequestHeaders.Add("X-CSRF-TOKEN", token.GetProperty("requestToken").GetString());
        var handle = "expiry_" + Guid.NewGuid().ToString("N")[..12];
        var email = handle + "@example.test";
        const string password = "Disposable-expiry-password-72";
        using var registration = await client.PostAsJsonAsync("/api/v1/auth/register",
            new { handle, email, password, displayName = "Expiry Reader" }, Cancellation);
        Assert.Equal(HttpStatusCode.Created, registration.StatusCode);
        using var login = await client.PostAsJsonAsync("/api/v1/auth/login", new { email, password, keepSignedIn }, Cancellation);
        Assert.Equal(HttpStatusCode.OK, login.StatusCode);
        var header = Assert.Single(login.Headers.GetValues("Set-Cookie"), value => value.StartsWith("__Host-ratefreak.session=", StringComparison.Ordinal));
        Assert.Equal(keepSignedIn, header.Contains("expires=", StringComparison.OrdinalIgnoreCase));
        return SessionCookie(login);
    }

    private static string SessionCookie(HttpResponseMessage response) =>
        Assert.Single(response.Headers.GetValues("Set-Cookie"),
            value => value.StartsWith("__Host-ratefreak.session=", StringComparison.Ordinal)).Split(';')[0];

    [Fact]
    public async Task Remembered_session_persists_renews_and_expires_after_thirty_idle_days()
    {
        var clock = new Clock();
        await using var factory = Factory(clock);
        var original = await Login(factory, keepSignedIn: true);
        var options = factory.Services.GetRequiredService<IOptionsMonitor<CookieAuthenticationOptions>>().Get(IdentityConstants.ApplicationScheme);
        var ticket = options.TicketDataFormat.Unprotect(original[(original.IndexOf('=') + 1)..]);
        Assert.NotNull(ticket);
        Assert.True(ticket.Properties.IsPersistent);
        Assert.Equal(TimeSpan.FromDays(30), ticket.Properties.ExpiresUtc - ticket.Properties.IssuedUtc);
        // A fresh client has no browser session state; replaying the stored persistent cookie still authenticates.
        clock.Advance(TimeSpan.FromDays(20));
        using var restarted = Client(factory, original);
        using var renewal = await restarted.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.OK, renewal.StatusCode);
        var renewed = SessionCookie(renewal);
        Assert.Contains("expires=", string.Join(";", renewal.Headers.GetValues("Set-Cookie")), StringComparison.OrdinalIgnoreCase);
        clock.Advance(TimeSpan.FromDays(11));
        using var stale = Client(factory, original);
        using var denied = await stale.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.Unauthorized, denied.StatusCode);
        using var current = Client(factory, renewed);
        using var accepted = await current.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.OK, accepted.StatusCode);
        clock.Advance(TimeSpan.FromDays(20));
        using var expired = Client(factory, renewed);
        using var rejected = await expired.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.Unauthorized, rejected.StatusCode);
    }

    [Fact]
    public async Task Idle_session_expires_after_twelve_hours_and_cannot_read_or_write()
    {
        var clock = new Clock();
        await using var factory = Factory(clock);
        var cookie = await Login(factory);
        var options = factory.Services.GetRequiredService<IOptionsMonitor<CookieAuthenticationOptions>>()
            .Get(IdentityConstants.ApplicationScheme);
        var ticket = options.TicketDataFormat.Unprotect(cookie[(cookie.IndexOf('=') + 1)..]);
        Assert.NotNull(ticket);
        Assert.Equal(TimeSpan.FromHours(12), ticket.Properties.ExpiresUtc - ticket.Properties.IssuedUtc);
        // Replay the original bytes so rejection is by the server, not a browser cookie jar.
        clock.Advance(TimeSpan.FromHours(12) + TimeSpan.FromSeconds(1));
        using var expired = Client(factory, cookie);
        using var read = await expired.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.Unauthorized, read.StatusCode);
        Assert.Null(read.Headers.Location);
        using var write = await expired.PostAsync("/api/v1/auth/logout", null, Cancellation);
        Assert.Equal(HttpStatusCode.Unauthorized, write.StatusCode);
    }

    [Fact]
    public async Task Active_session_renews_but_original_cookie_still_expires()
    {
        var clock = new Clock();
        await using var factory = Factory(clock);
        var original = await Login(factory);
        clock.Advance(TimeSpan.FromHours(7));
        using var active = Client(factory, original);
        using var renewal = await active.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.OK, renewal.StatusCode);
        var renewed = SessionCookie(renewal);
        Assert.NotEqual(original, renewed);

        clock.Advance(TimeSpan.FromHours(6));
        using var stale = Client(factory, original);
        using var denied = await stale.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.Unauthorized, denied.StatusCode);
        using var current = Client(factory, renewed);
        using var accepted = await current.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.OK, accepted.StatusCode);

        // Do not retain another renewal; inactivity must also expire the renewed ticket.
        clock.Advance(TimeSpan.FromHours(6) + TimeSpan.FromSeconds(1));
        using var expiredRenewal = Client(factory, renewed);
        using var rejected = await expiredRenewal.GetAsync("/api/v1/users/me", Cancellation);
        Assert.Equal(HttpStatusCode.Unauthorized, rejected.StatusCode);
    }
}
