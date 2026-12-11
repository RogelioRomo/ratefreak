namespace RateFreak.Application.PersonalMedia;

public sealed record LibraryHistoryQuery(int? Year, int? Month, int Page, int PageSize);
public sealed record LibraryMonthTotal(int Month, int Count);
public sealed record LibraryHistoryPage(int Year, int? Month, IReadOnlyList<int> AvailableYears,
    IReadOnlyList<LibraryMonthTotal> Months, int AnnualTotal, int TotalCount, int MissingDateCount,
    IReadOnlyList<LibraryItem> Items, int Page, int PageSize)
{
    public int TotalPages => Math.Clamp((int)Math.Ceiling(TotalCount / (double)Math.Max(1, PageSize)), 1, 10000);
}
public interface ILibraryHistoryService
{
    Task<LibraryHistoryPage> GetAsync(Guid userId, LibraryHistoryQuery query, CancellationToken ct);
}
