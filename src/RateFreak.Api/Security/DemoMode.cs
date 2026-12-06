using Microsoft.Extensions.Options;
using RateFreak.Infrastructure.Persistence;
using RateFreak.Infrastructure.Demo;

namespace RateFreak.Api.Security;

// These flags describe mode restrictions, not configured provider availability or
// the current user's authorization. Existing checks still apply in normal mode.
internal sealed record DemoCapabilities(bool DemoMode, bool TemporarySessions,
    bool ApplicationAccess, bool AccountManagement, bool Uploads, bool ExternalProviders);

internal static class DemoMode
{
    public const string CapabilitiesPath = "/api/v1/demo/capabilities";

    // Explicitly reviewed GET operations. New endpoints and every mutation stay
    // denied until deliberately included here and covered by fixture-read tests.
    private static readonly HashSet<string> ReadRoutes = new(StringComparer.OrdinalIgnoreCase)
    {
        "/api/v1/media", "/api/v1/media/{id:guid}", "/api/v1/categories",
        "/api/v1/media/{mediaId:guid}/ratings", "/api/v1/media/{mediaId:guid}/reviews",
        "/api/v1/reviews/{id:guid}", "/api/v1/reviews/{reviewId:guid}/comments", "/api/v1/comments/{id:guid}",
        "/api/v1/users/{userId:guid}", "/api/v1/users/by-handle/{handle}",
        "/api/v1/collections", "/api/v1/collections/{id:guid}",
        "/api/v1/collections/{id:guid}/items", "/api/v1/collections/{id:guid}/items/{itemId:guid}"
    };

    public static void AddDemoMode(this WebApplicationBuilder builder)
    {
        builder.Services.AddScoped<IDemoInstanceGuard, DemoInstanceGuard>();
        builder.Services.AddHostedService<DemoStartupGuard>();
    }

    public static void MapDemoEndpoints(this WebApplication app) =>
        app.MapGet(CapabilitiesPath, (HttpContext context, IOptions<DemoOptions> options) =>
        {
            context.Response.Headers.CacheControl = "no-store";
            var enabled = options.Value.Enabled;
            return Results.Ok(new DemoCapabilities(enabled, false, true, !enabled, !enabled, !enabled));
        }).WithTags("Demo").WithSummary("Get server-controlled demo restrictions");

    public static void UseDemoGuard(this WebApplication app) => app.Use(async (context, next) =>
    {
        var enabled = context.RequestServices.GetRequiredService<IOptions<DemoOptions>>().Value.Enabled;
        if (!enabled || !context.Request.Path.StartsWithSegments("/api"))
        {
            await next(context);
            return;
        }

        context.Response.Headers.CacheControl = "no-store";
        var path = context.Request.Path.Value?.TrimEnd('/');
        if (HttpMethods.IsGet(context.Request.Method) &&
            (string.Equals(path, CapabilitiesPath, StringComparison.OrdinalIgnoreCase) ||
             string.Equals(path, "/api/v1/auth/csrf", StringComparison.OrdinalIgnoreCase) ||
             string.Equals(path, "/api/v1/setup/status", StringComparison.OrdinalIgnoreCase)))
        {
            await next(context);
            return;
        }

        if (HttpMethods.IsGet(context.Request.Method) && string.Equals(path, "/api/v1/users/me", StringComparison.OrdinalIgnoreCase))
        {
            context.Response.StatusCode = StatusCodes.Status401Unauthorized;
            return;
        }
        if (HttpMethods.IsGet(context.Request.Method) && context.GetEndpoint() is RouteEndpoint endpoint &&
            ReadRoutes.Contains(endpoint.RoutePattern.RawText?.TrimEnd('/') ?? ""))
        {
            context.RequestServices.GetRequiredService<RateFreakDbContext>().DemoFixtureReads = true;
            await next(context);
            return;
        }

        // OAuth callbacks must be denied before reaching authentication handlers.
        await Results.Problem(statusCode: StatusCodes.Status403Forbidden,
            title: "This action is unavailable in the demo.",
            detail: "This read-only demo shows seeded sample content. Host your own instance to explore the full app.",
            extensions: new Dictionary<string, object?> { ["code"] = "demo_unavailable" }).ExecuteAsync(context);
    });
}
