# Filing peak performance results

The intake service met its modeled April peak on the test host. It completed 120.0 requests per second at 8.24 ms p95, with zero HTTP errors or dropped arrivals. Every acknowledged peak filing matched the record in SQLite. The short soak met its latency and correctness budgets and missed the zero-drop gate by three arrivals. Write-ahead logging improved performance in the overload retest. The overload evidence supports a journal-mode change and a follow-up capacity test on separate hosts.

## Test environment

The runs took place on December 16, 2026, on a MacBookPro14,1 running macOS 13.7.8 with a 2.3 GHz dual-core Intel Core i5 and 8 GB of memory. The Release API, SQLite database, and generators shared the host over loopback. The synthetic workload offered 35% submissions, 20% return-status queries, and 45% refund-status queries. The target was 120 requests/s, 250 ms p95, at least 99% correct responses, at most 1% HTTP errors, and zero k6 scheduling drops.

## Peak results

The 45-second k6 run met the contract on every operation. Submission p95 was 8.88 ms. All 1,890 filing acknowledgments reconciled to the exact ID, tax year, amount, and state. The spike rose to 600 offered requests/s for 15 seconds, and the service completed that plateau at 1.13 ms p95 with no errors or drops. The recovery plateau returned to 120 requests/s at 1.71 ms p95.

The three-minute soak completed 119.98 requests/s at 1.69 ms p95, with zero HTTP errors and three dropped arrivals. All 7,560 acknowledgments matched SQLite. The API working set peaked at 106.70 MB. The sampled thread-pool queue peaked at one item.

## Tool comparison

With the same nominal mix and 45-second schedule, k6 recorded 5,400 completions, 120.00 requests/s, and 8.24 ms p95. The JMeter Java sampler recorded 5,509 completions, zero errors, and 152 ms p95. Its dashboard reported 124.81 requests/s over its active sample window. Dividing the count by the scheduled 45 seconds gives 122.42 requests/s. Every JMeter filing acknowledgment matched SQLite.

JMeter used a shared throughput timer across 24 threads. k6 scheduled individual arrivals, and its request duration excludes connection setup and time blocked waiting for a connection. JMeter's elapsed sample time has a different boundary. The tail came from submissions: submit p95 was 155 ms (p99 305 ms, maximum 609 ms), while return-status and refund-status p95 stayed at 2 ms.

## Mobile refund status

Playwright loaded the server-rendered refund page in a 390 × 844 touch viewport (Chromium 140), first with the API idle and then during the 120 requests/s k6 load profile. The page's load event took a median of 9.9 ms idle (p95 10.8 ms) and 10.4 ms under load (p95 11.0 ms), so filers checking a refund on a phone would see no meaningful slowdown at the modeled peak. Samples are in `mobile-baseline.json` and `mobile-loaded.json`.

## Contention and capacity

The rollback-journal stress run first missed the gate at 960 offered requests/s, with 18 dropped arrivals in that plateau. It later exceeded both latency and correctness budgets. The 25-second matched probes at 960 arrivals/s reproduced SQLite write lock timeouts. WAL lowered aggregate p95 from 519.56 ms to 242.21 ms, cut SQLite timeouts from 29 to one, and raised completed throughput from 774.81 to 915.80 requests/s. The WAL probe still dropped 1,029 arrivals and its submission p95 was 295.34 ms. The sampled peak thread-pool queue fell from 218 pending work items to 15. Host CPU reached at least 98% during both observation windows, which includes the colocated generator.

The step-load run with WAL passed through 240 offered requests/s. The 480 and 960 arrivals/s plateaus dropped 27 and 28 arrivals respectively, while their responses remained below 2 ms p95 and all completed responses were correct. The separate WAL stress ramp also recorded its first drops at 480 offered requests/s. In that ramp the final 2,400 arrivals/s plateau reached 14.03 ms p95 with zero drops, and the run recorded two lock timeouts. The ramps and the matched probe place the first failures at different rates, so the action plan repeats them on a separate generator host.

## Action plan

- Application development should keep WAL as the default and retain the duplicate and conflict checks in the functional gate.
- Performance testing should repeat the step and stress profiles with the load generator on a separate host, using matched databases, a comparable connection policy for k6 and JMeter, and more repetitions around the first failed plateau.
- Environment support should extend the soak and monitor write checkpoints, working-set changes, GC pauses, and queue depth.
- Business analysis should validate request rate, traffic mix, and recovery targets with filing-season traffic data before the next capacity decision.

## Evidence

See the [run data workbook](run-data.xlsx), [run totals](runs.csv), and [stage results](stages.csv) for request, acknowledgment, and monitoring evidence. The [JMeter statistics](jmeter-statistics.json) come from the dashboard generated for the non-GUI run. Stage throughput divides completed requests by the scheduled plateau length. Run throughput uses the generator's elapsed window. Device-level timings and internal measurements use their own clocks and sample boundaries.
