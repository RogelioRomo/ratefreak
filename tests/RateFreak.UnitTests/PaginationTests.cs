using RateFreak.Application.Catalog;
namespace RateFreak.UnitTests;
public sealed class PaginationTests
{
    [Theory]
    [InlineData(0, 20, 1)]
    [InlineData(20, 20, 1)]
    [InlineData(21, 20, 2)]
    [InlineData(201, 100, 3)]
    [InlineData(200001, 20, 10000)]
    public void Api_returns_bounded_page_counts(int count, int size, int expected)
        => Assert.Equal(expected, new CatalogPage([], 1, size, count).TotalPages);
}
