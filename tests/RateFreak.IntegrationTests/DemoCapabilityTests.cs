using System.Net;
using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.Routing;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Options;

namespace RateFreak.IntegrationTests;

// These tests exercise the real HTTP pipeline without a database: denied requests
// must never reach account services, provider adapters or installation queries.
public sealed class DemoCapabilityTests
{
    private static CancellationToken Ct => TestContext.Current.CancellationToken;
    private static ApiFactory Factory(bool? enabled = null) => new(configurationOverrides:
        enabled.HasValue ? new Dictionary<string, string?> { ["Demo:Enabled"] = enabled.Value.ToString() } : null);

    private static HttpClient Client(WebApplicationFactory<Program> factory) => factory.CreateClient(
        new WebApplicationFactoryClientOptions { BaseAddress = new Uri("https://localhost"), AllowAutoRedirect = false });

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task Capabilities_are_public_uncached_and_honest_about_read_only_demo_access(bool enabled)
    {
        await using var factory = Factory(enabled);
        using var client = Client(factory);
        using var response = await client.GetAsync("/api/v1/demo/capabilities", Ct);
        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.True(response.Headers.CacheControl?.NoStore);
        var body = await response.Content.ReadFromJsonAsync<JsonElement>(Ct);
        Assert.Equal(enabled, body.GetProperty("demoMode").GetBoolean());
        Assert.False(body.GetProperty("temporarySessions").GetBoolean());
        Assert.True(body.GetProperty("applicationAccess").GetBoolean());
        Assert.Equal(!enabled, body.GetProperty("accountManagement").GetBoolean());
        Assert.Equal(!enabled, body.GetProperty("uploads").GetBoolean());
        Assert.Equal(!enabled, body.GetProperty("externalProviders").GetBoolean());
        Assert.False(response.Headers.Contains("Set-Cookie"));
    }

    [Fact]
    public async Task Demo_off_preserves_ordinary_authentication_and_csrf_behavior()
    {
        await using var factory = Factory();
        using var client = Client(factory);
        using var me = await client.GetAsync("/api/v1/users/me", Ct);
        Assert.Equal(HttpStatusCode.Unauthorized, me.StatusCode);
        using var providers = await client.GetAsync("/api/v1/auth/providers", Ct);
        Assert.Equal(HttpStatusCode.OK, providers.StatusCode);
        using var register = await client.PostAsJsonAsync("/api/v1/auth/register", new
        { handle = "visitor", email = "visitor@example.test", displayName = "Visitor", password = "Sample-password-72" }, Ct);
        Assert.Equal(HttpStatusCode.BadRequest, register.StatusCode);
    }

    [Fact]
    public async Task Demo_denies_every_unisolated_mapped_api_before_binding_or_side_effects()
    {
        await using var factory = Factory(true);
        using var client = Client(factory);
        var endpoints = factory.Services.GetRequiredService<EndpointDataSource>().Endpoints.OfType<RouteEndpoint>();
        var checkedRequests = 0;
        foreach (var endpoint in endpoints)
        {
            var route = endpoint.RoutePattern.RawText!;
            if (!route.StartsWith("/api/", StringComparison.OrdinalIgnoreCase)) continue;
            var readable = route.TrimEnd('/') is "/api/v1/auth/csrf" or "/api/v1/setup/status" or "/api/v1/demo/capabilities" or "/api/v1/users/me" or
                    "/api/v1/media" or "/api/v1/media/{id:guid}" or "/api/v1/categories" or
                    "/api/v1/media/{mediaId:guid}/ratings" or "/api/v1/media/{mediaId:guid}/reviews" or
                    "/api/v1/reviews/{id:guid}" or "/api/v1/reviews/{reviewId:guid}/comments" or "/api/v1/comments/{id:guid}" or
                    "/api/v1/users/{userId:guid}" or "/api/v1/users/by-handle/{handle}" or
                    "/api/v1/collections" or "/api/v1/collections/{id:guid}" or "/api/v1/collections/{id:guid}/items" or "/api/v1/collections/{id:guid}/items/{itemId:guid}";
            var path = Regex.Replace(route, @"\{[^}]+\}", "11111111-1111-1111-1111-111111111111");
            foreach (var method in endpoint.Metadata.GetMetadata<HttpMethodMetadata>()!.HttpMethods)
            {
                if (method == "GET" && readable) continue;
                using var request = new HttpRequestMessage(new HttpMethod(method), path);
                using var response = await client.SendAsync(request, Ct);
                Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
                Assert.True(response.Headers.CacheControl?.NoStore);
                var body = await response.Content.ReadFromJsonAsync<JsonElement>(Ct);
                Assert.Equal("demo_unavailable", body.GetProperty("code").GetString());
                Assert.False(response.Headers.Contains("Set-Cookie"));
                checkedRequests++;
            }
        }
        Assert.True(checkedRequests > 80, $"Only checked {checkedRequests} API operations.");
    }

    [Theory]
    [InlineData("/api/v1/auth/external/google/callback?code=forged&state=forged")]
    [InlineData("/API/v1/AUTH/external/GITHUB/CALLBACK?code=forged")]
    [InlineData("/api/v1/auth/external/complete/")]
    [InlineData("/api/v1/media/external/search?type=movie&q=test")]
    [InlineData("/api/v1/future-feature")]
    public async Task Demo_closes_callbacks_path_variants_and_future_routes(string path)
    {
        await using var factory = Factory(true);
        using var client = Client(factory);
        using var response = await client.GetAsync(path, Ct);
        Assert.Equal(HttpStatusCode.Forbidden, response.StatusCode);
        Assert.True(response.Headers.CacheControl?.NoStore);
        Assert.Null(response.Headers.Location);
    }

    [Fact]
    public async Task Demo_preserves_csrf_setup_status_and_liveness_without_allowing_setup_mutation()
    {
        await using var factory = Factory(true);
        using var client = Client(factory);
        foreach (var path in new[] { "/api/v1/auth/csrf", "/api/v1/setup/status", "/health/live" })
        {
            using var response = await client.GetAsync(path, Ct);
            Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        }
        using var setup = await client.PostAsJsonAsync("/api/v1/setup", new { }, Ct);
        Assert.Equal(HttpStatusCode.Forbidden, setup.StatusCode);
    }

    private sealed class StartupProbe : IHostedService
    {
        public bool Started { get; private set; }
        public Task StartAsync(CancellationToken ct) { Started = true; return Task.CompletedTask; }
        public Task StopAsync(CancellationToken ct) => Task.CompletedTask;
    }

    [Theory]
    [InlineData("Tmdb")]
    [InlineData("Igdb")]
    [InlineData("MusicBrainz")]
    [InlineData("OpenLibrary")]
    public async Task Demo_rejects_enabled_metadata_providers_before_workers_start(string provider)
    {
        var probe = new StartupProbe();
        await using var factory = new ApiFactory(configureServices: services => services.AddSingleton<IHostedService>(probe),
            configurationOverrides: new Dictionary<string, string?>
            {
                ["Demo:Enabled"] = "true",
                [$"Providers:{provider}:Enabled"] = "true",
                [$"Providers:{provider}:AccessToken"] = "synthetic-token",
                [$"Providers:{provider}:ClientId"] = "syntheticclient",
                [$"Providers:{provider}:ClientSecret"] = "syntheticsecret",
                [$"Providers:{provider}:Contact"] = "demo@example.test"
            });
        var exception = Assert.Throws<OptionsValidationException>(() => Client(factory));
        Assert.Contains("Demo mode requires all metadata providers to be disabled.", exception.Message);
        Assert.False(probe.Started);
    }
}
