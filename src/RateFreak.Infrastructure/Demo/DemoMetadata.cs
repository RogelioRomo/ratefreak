namespace RateFreak.Infrastructure.Demo;

public sealed class DemoOptions
{
    public bool Enabled { get; set; }
    public Guid InstanceId { get; set; }
}

internal sealed class DemoInstance
{
    public int Id { get; set; } = 1;
    public Guid InstanceId { get; set; }
    public int FixtureVersion { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
}

// A fixture has no session. Each disposable visitor account has exactly one
// original session ID/absolute expiry, independent of cookie renewal or cleanup.
internal sealed class DemoAccount
{
    public Guid UserId { get; set; }
    public Guid InstanceId { get; set; }
    public bool IsFixture { get; set; }
    public Guid? SessionId { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset? ExpiresAt { get; set; }
    public DateTimeOffset? RevokedAt { get; set; }
}

internal sealed class DemoFixtureMedia
{
    public Guid MediaItemId { get; set; }
    public Guid InstanceId { get; set; }
}
