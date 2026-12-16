using Microsoft.Data.Sqlite;

namespace FilingSeason;

public record ReturnInput(string? Id, int TaxYear, int RefundCents)
{
    public Dictionary<string, string[]> Validate()
    {
        var errors = new Dictionary<string, string[]>();
        if (Id is not { Length: >= 1 and <= 80 } ||
            Id.Any(c => !char.IsAsciiLetterOrDigit(c) && c != '-') ||
            Id.StartsWith("seed-", StringComparison.OrdinalIgnoreCase))
            errors["id"] = ["Use 1 to 80 ASCII letters, digits, or hyphens. The seed prefix is reserved."];
        if (TaxYear is < 2020 or > 2025)
            errors["taxYear"] = ["Enter a filing year from 2020 through 2025."];
        if (RefundCents is < 0 or > 100_000_000)
            errors["refundCents"] = ["Enter a refund amount from 0 through 100,000,000 cents."];
        return errors;
    }
}

public record StoredReturn(string Id, int TaxYear, int RefundCents, string Status)
{
    public string RefundStatus => RefundCents == 0 ? "No refund due" : Status == "Processed"
        ? "Issued" : "Pending review";
}

public enum WriteResult { Created, Replay, Conflict }

public sealed class ReturnStore(string path, string journalMode)
{
    private readonly string connectionString = new SqliteConnectionStringBuilder
    {
        DataSource = path,
        DefaultTimeout = 1
    }.ToString();

    public void Initialize(string fixture)
    {
        using var db = Open();
        using var command = db.CreateCommand();
        command.CommandText = journalMode switch
        {
            "delete" => "PRAGMA journal_mode=DELETE;",
            "wal" => "PRAGMA journal_mode=WAL;",
            _ => throw new ArgumentException("Journal mode must be delete or wal.")
        };
        if (!string.Equals(command.ExecuteScalar()?.ToString(), journalMode, StringComparison.OrdinalIgnoreCase))
            throw new InvalidOperationException("SQLite did not apply the requested journal mode.");
        command.CommandText = """
            CREATE TABLE IF NOT EXISTS tax_returns (
                id TEXT PRIMARY KEY NOT NULL, tax_year INTEGER NOT NULL,
                refund_cents INTEGER NOT NULL, status TEXT NOT NULL
            );
            """;
        command.ExecuteNonQuery();
        using var transaction = db.BeginTransaction();
        foreach (var line in File.ReadLines(fixture).Skip(1))
        {
            var row = line.Split(',');
            Insert(db, new(row[0], int.Parse(row[1]), int.Parse(row[2]), "Processed"), transaction);
        }
        transaction.Commit();
    }

    public WriteResult Submit(ReturnInput input)
    {
        using var db = Open();
        var expected = new StoredReturn(input.Id!, input.TaxYear, input.RefundCents, "Received");
        if (Insert(db, expected) == 1)
            return WriteResult.Created;
        return Find(db, expected.Id) == expected ? WriteResult.Replay : WriteResult.Conflict;
    }

    public StoredReturn? Find(string id)
    {
        using var db = Open();
        return Find(db, id);
    }

    public void Check()
    {
        using var db = Open();
        using var command = db.CreateCommand();
        command.CommandText = "SELECT id FROM tax_returns LIMIT 1;";
        command.ExecuteScalar();
    }

    private SqliteConnection Open()
    {
        var db = new SqliteConnection(connectionString);
        try
        {
            db.Open();
            return db;
        }
        catch
        {
            db.Dispose();
            throw;
        }
    }

    private static StoredReturn? Find(SqliteConnection db, string id)
    {
        using var command = db.CreateCommand();
        command.CommandText = "SELECT tax_year, refund_cents, status FROM tax_returns WHERE id = $id;";
        command.Parameters.AddWithValue("$id", id);
        using var reader = command.ExecuteReader();
        return reader.Read() ? new(id, reader.GetInt32(0), reader.GetInt32(1), reader.GetString(2)) : null;
    }

    private static int Insert(SqliteConnection db, StoredReturn entry, SqliteTransaction? transaction = null)
    {
        using var command = db.CreateCommand();
        command.Transaction = transaction;
        command.CommandText = """
            INSERT INTO tax_returns (id, tax_year, refund_cents, status)
            VALUES ($id, $year, $amount, $status)
            ON CONFLICT (id) DO NOTHING;
            """;
        command.Parameters.AddWithValue("$id", entry.Id);
        command.Parameters.AddWithValue("$year", entry.TaxYear);
        command.Parameters.AddWithValue("$amount", entry.RefundCents);
        command.Parameters.AddWithValue("$status", entry.Status);
        return command.ExecuteNonQuery();
    }
}
