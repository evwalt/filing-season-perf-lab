using FilingSeason;
using Xunit;

public class ReturnTests
{
    [Theory]
    [InlineData(null, 2025, 0)]
    [InlineData("bad id", 2025, 0)]
    [InlineData("SEED-001", 2025, 0)]
    [InlineData("intake-1", 2026, 0)]
    [InlineData("intake-1", 2025, -1)]
    [InlineData("intake-1", 2025, 100000001)]
    public void RejectsInvalidInput(string? id, int year, int cents) =>
        Assert.Single(new ReturnInput(id, year, cents).Validate());

    [Theory]
    [InlineData("Received", 0, "No refund due")]
    [InlineData("Received", 1, "Pending review")]
    [InlineData("Processed", 1, "Issued")]
    public void MapsRefundState(string status, int cents, string expected) =>
        Assert.Equal(expected, new StoredReturn("intake-1", 2025, cents, status).RefundStatus);

    [Theory]
    [InlineData(2020, 0)]
    [InlineData(2025, 100000000)]
    public void AcceptsBoundaryValues(int year, int cents) =>
        Assert.Empty(new ReturnInput("intake-1", year, cents).Validate());
}
