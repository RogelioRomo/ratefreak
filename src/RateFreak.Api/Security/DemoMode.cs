using Microsoft.Extensions.Options;

namespace RateFreak.Api.Security;

internal sealed class DemoOptions
{
    public bool Enabled { get; set; }
}

// These flags describe mode restrictions, not configured provider availability or
// the current user's authorization. Existing checks still apply in normal mode.
internal sealed record DemoCapabilities(bool DemoMode, bool TemporarySessions,
    bool ApplicationAccess, bool AccountManagement, bool Uploads, bool ExternalProviders);

internal static class DemoMode
{
    public const string CapabilitiesPath = "/api/v1/demo/capabilities";

    public static void AddDemoMode(this WebApplicationBuilder builder) =>
        builder.Services.AddOptions<DemoOptions>().Bind(builder.Configuration.GetSection("Demo"))
            // Provider workers run independently of HTTP authorization. Reject an
            // incompatible configuration before hosted services can make requests.
            .Validate(options => !options.Enabled || !builder.Configuration.GetSection("Providers")
                .GetChildren().Any(provider => provider.GetValue<bool>("Enabled")),
                "Demo mode requires all metadata providers to be disabled.")
            .ValidateOnStart();

    public static void MapDemoEndpoints(this WebApplication app) =>
        app.MapGet(CapabilitiesPath, (HttpContext context, IOptions<DemoOptions> options) =>
        {
            context.Response.Headers.CacheControl = "no-store";
            var enabled = options.Value.Enabled;
            return Results.Ok(new DemoCapabilities(enabled, false, !enabled, !enabled, !enabled, !enabled));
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

        // Fail closed until persisted visitor sessions and audience filtering are
        // implemented. In particular, OAuth callbacks must not reach auth handlers.
        // New API routes inherit this denial rather than becoming public by default.
        await Results.Problem(statusCode: StatusCodes.Status403Forbidden,
            title: "This action is unavailable in the demo.",
            detail: "Temporary visitor sessions and isolated browsing are not available yet.",
            extensions: new Dictionary<string, object?> { ["code"] = "demo_unavailable" }).ExecuteAsync(context);
    });
}
