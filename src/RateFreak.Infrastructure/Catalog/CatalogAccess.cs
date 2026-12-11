using System.Linq.Expressions;
using Microsoft.EntityFrameworkCore;
using RateFreak.Infrastructure.Persistence;
using RateFreak.Domain.Catalog;

namespace RateFreak.Infrastructure.Catalog;

internal static class CatalogAccess
{
    public static Expression<Func<MediaItem, bool>> Readable(Guid? viewerId) => item =>
        !item.IsArchived && (item.CreatorUserId == viewerId && viewerId != null ||
        item.Visibility == "public" && item.Category.Scope == "public" && !item.IsHidden && !item.Category.IsHidden);
    public static Task<bool> IsStaffAsync(RateFreakDbContext db, Guid actor, CancellationToken ct) =>
        (from membership in db.UserRoles join role in db.Roles on membership.RoleId equals role.Id
         where membership.UserId == actor && (role.NormalizedName == "ADMIN" || role.NormalizedName == "MODERATOR") select membership).AnyAsync(ct);
    public static Expression<Func<MediaItem, bool>> Editable(Guid actor, bool staff) => item =>
        item.Provenance == "user" && item.CreatorUserId == actor || staff && item.Provenance == "system";
    public static Expression<Func<MediaItem, bool>> Manageable(Guid ownerId) => item => item.CreatorUserId == ownerId;
}
