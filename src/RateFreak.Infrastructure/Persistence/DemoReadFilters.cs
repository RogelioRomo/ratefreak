using Microsoft.EntityFrameworkCore;
using RateFreak.Domain.Catalog;
using RateFreak.Domain.Collections;
using RateFreak.Domain.PersonalMedia;
using RateFreak.Domain.Social;
using RateFreak.Infrastructure.Authentication;
using RateFreak.Infrastructure.Demo;

namespace RateFreak.Infrastructure.Persistence;

public sealed partial class RateFreakDbContext
{
    // Enabled only by the demo HTTP guard, for this request's scoped context.
    // Maintenance/seed commands inspect the entire database. The model cache key
    // includes this flag; set it before any query or model access.
    public bool DemoFixtureReads { get; set; }

    private void ConfigureDemoReads(ModelBuilder model)
    {
        if (!DemoFixtureReads) return;
        model.Entity<AccountUser>().HasQueryFilter(x => Set<DemoAccount>().Any(f => f.UserId == x.Id && f.IsFixture));
        model.Entity<MediaItem>().HasQueryFilter(x => Set<DemoFixtureMedia>().Any(f => f.MediaItemId == x.Id));
        model.Entity<MediaExternalId>().HasQueryFilter(x => false);
        model.Entity<CategoryAlias>().HasQueryFilter(x => false);
        model.Entity<Category>().HasQueryFilter(x => x.IsSeeded);
        model.Entity<Rating>().HasQueryFilter(x =>
            Set<DemoAccount>().Any(f => f.UserId == x.UserId && f.IsFixture) && Set<DemoFixtureMedia>().Any(f => f.MediaItemId == x.MediaItemId));
        model.Entity<Review>().HasQueryFilter(x =>
            Set<DemoAccount>().Any(f => f.UserId == x.UserId && f.IsFixture) && Set<DemoFixtureMedia>().Any(f => f.MediaItemId == x.MediaItemId));
        model.Entity<Collection>().HasQueryFilter(x => Set<DemoAccount>().Any(f => f.UserId == x.OwnerUserId && f.IsFixture));
        model.Entity<CollectionItem>().HasQueryFilter(x =>
            Collections.Any(c => c.Id == x.CollectionId) && Set<DemoFixtureMedia>().Any(f => f.MediaItemId == x.MediaItemId));
        model.Entity<ReviewComment>().HasQueryFilter(x =>
            Set<DemoAccount>().Any(f => f.UserId == x.UserId && f.IsFixture) && Reviews.Any(r => r.Id == x.ReviewId));
    }
}
