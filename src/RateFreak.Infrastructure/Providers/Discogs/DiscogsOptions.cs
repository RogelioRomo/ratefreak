using System.Net.Http.Headers;
namespace RateFreak.Infrastructure.Providers.Discogs;

public sealed class DiscogsOptions
{
    public bool Enabled { get; set; }
    public string? PersonalAccessToken { get; set; }
    public string? Contact { get; set; }
    public int TimeoutMilliseconds { get; set; } = 6000;
    public string UserAgent => $"RateFreak/0.1 ({Contact})";
    public bool IsValid() => TimeoutMilliseconds is >= 2000 and <= 10000 && (!Enabled ||
        PersonalAccessToken is { Length: >= 1 and <= 256 } && PersonalAccessToken.All(c => char.IsAsciiLetterOrDigit(c) || c is '_' or '-') &&
        Contact is { Length: >= 3 and <= 256 } && Contact.All(c => char.IsAscii(c) && !char.IsControl(c) && c is not '(' and not ')' and not ' ') &&
        (Uri.TryCreate(Contact, UriKind.Absolute, out var uri) && uri.Scheme == "https" && string.IsNullOrEmpty(uri.UserInfo) ||
         System.Net.Mail.MailAddress.TryCreate(Contact, out var mail) && mail.Address == Contact && Contact.Contains('@')) &&
        ProductInfoHeaderValue.TryParse("(" + Contact + ")", out _));
}
