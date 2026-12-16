using System.Globalization;
using System.Net;
using FilingSeason;
using Microsoft.Data.Sqlite;

var builder = WebApplication.CreateBuilder(args);
var app = builder.Build();
var store = new ReturnStore(
    builder.Configuration["FILING_DB"] ?? "filing.db",
    builder.Configuration["FILING_JOURNAL"] ?? "wal");
store.Initialize(Path.Combine(AppContext.BaseDirectory, "filers.csv"));

app.Use(async (context, next) =>
{
    try
    {
        await next(context);
    }
    catch (SqliteException exception) when (exception.SqliteErrorCode is 5 or 6)
    {
        app.Logger.LogWarning("SQLite lock timeout ({Code}) on {Method}", exception.SqliteErrorCode, context.Request.Method);
        context.Response.Headers.RetryAfter = "1";
        await Results.Problem("Retry the request using the same filing ID.", statusCode: 503).ExecuteAsync(context);
    }
});

app.MapGet("/health", (HttpContext context) =>
{
    if (builder.Configuration["FILING_INSTANCE"] is { } instance)
        context.Response.Headers["X-Lab-Instance"] = instance;
    store.Check();
    return Results.Ok(new { status = "ready" });
});

app.MapPost("/returns", (ReturnInput input) =>
{
    var errors = input.Validate();
    if (errors.Count > 0)
        return Results.ValidationProblem(errors);
    var entry = new StoredReturn(input.Id!, input.TaxYear, input.RefundCents, "Received");
    return store.Submit(input) switch
    {
        WriteResult.Created => Results.Created($"/returns/{entry.Id}", entry),
        WriteResult.Replay => Results.Ok(entry),
        _ => Results.Conflict(new { error = "Filing ID already has a different submission." })
    };
});

app.MapGet("/returns/{id}", (string id) => store.Find(id) is { } entry
    ? Results.Ok(entry) : Results.NotFound());

app.MapGet("/refunds/{id}", (string id) => store.Find(id) is { } entry
    ? Results.Ok(new { entry.Id, Status = entry.RefundStatus, entry.RefundCents }) : Results.NotFound());

app.MapGet("/refund-status/{id}", (string id) =>
{
    if (store.Find(id) is not { } entry)
        return Results.NotFound();
    var amount = (entry.RefundCents / 100m).ToString("C", CultureInfo.GetCultureInfo("en-US"));
    return Results.Content($$"""
        <!doctype html>
        <html lang="en">
        <head>
            <meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>Refund status</title>
            <style>
                body { font: 1rem/1.5 system-ui; margin: 0; background: #f1f5f8; color: #183044; }
                main { max-width: 32rem; margin: 8vh auto; padding: 1.5rem 2rem; background: white; }
                dt { font-weight: 600; } dd { margin: 0 0 1rem; }
            </style>
        </head>
        <body><main>
            <h1>Refund status</h1>
            <dl><dt>Filing reference</dt><dd>{{WebUtility.HtmlEncode(entry.Id)}}</dd>
                <dt>Status</dt><dd id="refund-state">{{entry.RefundStatus}}</dd>
                <dt>Refund amount</dt><dd>{{amount}}</dd></dl>
        </main></body>
        </html>
        """, "text/html; charset=utf-8");
});

app.Run();
