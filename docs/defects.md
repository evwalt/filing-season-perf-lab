# Defect log

## Rollback journal contention under concurrent filing traffic

**Status:** Verified mitigation with write-ahead logging. At overload, missed arrivals and slow submissions still require capacity investigation.

### Reproduction

Use a fresh database per case and the same Release build. Run the two probes sequentially from the repository root. The functional gate runs before each probe. The probe exits nonzero if any threshold is exceeded.

```sh
mkdir -p .local
pair=$(mktemp -d "$PWD/.local/journal-probe.XXXXXXXX")
FILING_DB="$pair/delete.db" FILING_JOURNAL=delete scripts/dev_up.sh perf
FILING_DB="$pair/delete.db" RATE=960 scripts/measure.sh probe
scripts/dev_down.sh perf

FILING_DB="$pair/wal.db" FILING_JOURNAL=wal scripts/dev_up.sh perf
FILING_DB="$pair/wal.db" RATE=960 scripts/measure.sh probe
scripts/dev_down.sh perf
```

The initial rollback-journal stress ramp first missed its gate at 960 offered requests/s. An isolated 25-second probe at that rate recorded 31 SQLite write lock timeouts and 193 missed arrivals. A second rollback-journal probe reproduced the same timeout path on a fresh database.

### Expected and actual behavior

The stress test looks for the first stage that misses the normal latency, correctness, or arrival budget. Successful submissions must always reconcile, including beyond the expected peak. Under rollback journaling, the isolated probe produced SQLite error code 5 on POST. The service returned 503 with a retry hint. Under rollback journaling, readers and committing writers contend for database-file locks. WAL allows readers and a writer to proceed concurrently, while writes still serialize.

| Matched probe at 960 offered requests/s | Rollback journal | Write-ahead logging |
| --- | ---: | ---: |
| All-operation p95 | 519.56 ms | 242.21 ms |
| Submission p95 | 579.26 ms | 295.34 ms |
| Completed requests/s | 774.81 | 915.80 |
| SQLite lock timeouts | 29 | 1 |
| Dropped arrivals | 4,227 | 1,029 |
| Acknowledged filings matched in SQLite | 6,894 of 6,894 | 8,042 of 8,042 |

### Fix and retest

The service verifies that SQLite applied the configured journal mode before loading the fixtures. WAL is now the default. The bundled SQLite build uses full synchronous commits in both modes. The paired retest lowered p95 by 53%, reduced observed lock timeouts by 28, and increased completed throughput by 18%. The retest still failed the strict zero-drop and submission latency thresholds at this offered rate.

The limiter is visible in different ways across runs. SQLite code 5 identifies database contention. A k6 drop means an arrival could not start within the configured generator capacity. Use server counters and the [run data](results/runs.csv) to review both signals.

### Evidence

- Recorded rows and stage summaries are in [runs.csv](results/runs.csv) and [stages.csv](results/stages.csv).
