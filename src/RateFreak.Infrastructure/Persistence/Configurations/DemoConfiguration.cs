using Microsoft.EntityFrameworkCore;
using RateFreak.Domain.Catalog;
using RateFreak.Infrastructure.Authentication;
using RateFreak.Infrastructure.Demo;

namespace RateFreak.Infrastructure.Persistence.Configurations;

internal static class DemoConfiguration
{
    public static void ConfigureDemo(this ModelBuilder model)
    {
        model.Entity<DemoInstance>(instance =>
        {
            instance.ToTable("demo_instances", table =>
            {
                table.HasCheckConstraint("ck_demo_instances_singleton", "id = 1");
                table.HasCheckConstraint("ck_demo_instances_identity", "instance_id <> '00000000-0000-0000-0000-000000000000'::uuid");
                table.HasCheckConstraint("ck_demo_instances_version", "fixture_version >= 0");
            });
            instance.HasKey(x => x.Id);
            instance.Property(x => x.Id).ValueGeneratedNever();
            instance.HasAlternateKey(x => x.InstanceId);
        });
        model.Entity<DemoAccount>(account =>
        {
            account.ToTable("demo_accounts", table =>
            {
                table.HasCheckConstraint("ck_demo_accounts_finite", "isfinite(created_at) AND (expires_at IS NULL OR isfinite(expires_at)) AND (revoked_at IS NULL OR isfinite(revoked_at))");
                table.HasCheckConstraint("ck_demo_accounts_lifecycle", """
                (is_fixture AND session_id IS NULL AND expires_at IS NULL AND revoked_at IS NULL)
                OR (NOT is_fixture AND session_id IS NOT NULL
                    AND session_id <> '00000000-0000-0000-0000-000000000000'::uuid
                    AND expires_at IS NOT NULL AND expires_at > created_at
                    AND (revoked_at IS NULL OR revoked_at >= created_at))
                """);
            });
            account.HasKey(x => x.UserId);
            account.HasOne<AccountUser>().WithOne().HasForeignKey<DemoAccount>(x => x.UserId).OnDelete(DeleteBehavior.Cascade);
            account.HasOne<DemoInstance>().WithMany().HasForeignKey(x => x.InstanceId).HasPrincipalKey(x => x.InstanceId).OnDelete(DeleteBehavior.Restrict);
            account.HasIndex(x => x.SessionId).IsUnique().HasFilter("session_id IS NOT NULL");
            account.HasIndex(x => new { x.ExpiresAt, x.UserId }).HasFilter("NOT is_fixture");
        });
        model.Entity<DemoFixtureMedia>(media =>
        {
            media.ToTable("demo_fixture_media");
            media.HasKey(x => x.MediaItemId);
            media.HasOne<MediaItem>().WithOne().HasForeignKey<DemoFixtureMedia>(x => x.MediaItemId).OnDelete(DeleteBehavior.Restrict);
            media.HasOne<DemoInstance>().WithMany().HasForeignKey(x => x.InstanceId).HasPrincipalKey(x => x.InstanceId).OnDelete(DeleteBehavior.Restrict);
        });
    }
}
