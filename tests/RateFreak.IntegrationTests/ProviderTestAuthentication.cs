using System.Security.Claims;
using System.Text.Encodings.Web;
using Microsoft.AspNetCore.Authentication;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace RateFreak.IntegrationTests;

// Database-free endpoint contracts exercise the authenticated branch; account
// cookie issuance and validation remain covered by account/import integration tests.
internal static class ProviderTestAuthentication
{
    public static void Configure(IServiceCollection services) => services.AddAuthentication("provider-test")
        .AddScheme<AuthenticationSchemeOptions, Handler>("provider-test", _ => { });

    private sealed class Handler(IOptionsMonitor<AuthenticationSchemeOptions> options, ILoggerFactory logger, UrlEncoder encoder)
        : AuthenticationHandler<AuthenticationSchemeOptions>(options, logger, encoder)
    {
        protected override Task<AuthenticateResult> HandleAuthenticateAsync() => Task.FromResult(
            AuthenticateResult.Success(new AuthenticationTicket(new ClaimsPrincipal(new ClaimsIdentity(
                [new Claim(ClaimTypes.NameIdentifier, "a1111111-1111-1111-1111-111111111111")], Scheme.Name)), Scheme.Name)));
    }
}
