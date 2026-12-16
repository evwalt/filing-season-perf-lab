# Performance test plan

## Objectives and scope

Validate the April filing workload against the [requirements](requirements.md). Measure intake, return and refund status, SQLite persistence, and the refund status page. The [test inventory](test-inventory.md) maps each requirement to evidence. The test boundary is one service instance and its local database over loopback.

## Environments

| Profile | Service | Database | Use |
| --- | --- | --- | --- |
| Dev | Debug on port 5086 | `.local/dev/filing.db` | Interactive checks and debugging |
| Perf | Release on port 5087 | `.local/perf/filing.db` | Repeatable load, controlled probes, monitoring |
| CI | Release on a Linux hosted runner | Fresh database per baseline and candidate | Functional and performance regression gates |

### Readiness checklist

- Verify pinned tool archives and confirm the .NET SDK, Java, Python environment, and browser versions.
- Record OS, CPU, memory, disk availability, journal mode, workload settings, and tool versions. Keep background work and process startup consistent for comparison runs.
- Confirm loopback port ownership, a ready health response, and synthetic read fixtures. Use a fresh database for paired experiments.
- Confirm that the client can collect a receipt and resolve its stored fields. Confirm sufficient disk space for raw timing, counters, and dashboard output.

## Execution

| Profile | Offered rate and duration | Question |
| --- | --- | --- |
| Functional | One deterministic pass before load | Is the API ready and correct? |
| Smoke | 8 requests/s for 8 seconds | Can the generator, API, and receipt verifier complete together? |
| Load | 120 requests/s for 45 seconds | Does the modeled peak meet the budget? |
| Stress | Successive 18-second plateaus from 240 to 2,400 requests/s | Where does the system or generator first fail to sustain demand? |
| Spike | 120, 600, and 120 requests/s for 15, 15, and 25 seconds | What fails during the burst, and when does service recover? |
| Short soak | 120 requests/s for three minutes | Does the service hold the target, and do memory and latency drift? |
| Scalability | 60, 120, 240, 480, and 960 requests/s for 20 seconds each | How do completion rate and latency change as demand rises? |
| Mobile | Repeated browser navigations at idle and during the load plateau | What does the status page timing look like at the modeled peak? |

k6 checks aggregate and per-stage correct-response rate, latency, completion, and scheduling drops. Each operation has an aggregate p95 threshold. JMeter runs the same target and mix and records per-request results and an HTML dashboard. Record k6's server response duration and JMeter's elapsed sample time as different timing definitions. Compare the latest valid 120 requests/s runs.

## Test data and verification

The CSV holds synthetic filing IDs, tax years, and refund amounts in integer cents. The API seeds these as processed records. Runs produce distinct ID prefixes and verify acknowledgments against SQLite independently of the API. An accepted response includes a stable filing ID that can be reused if a client times out. Report writes without an observed receipt separately.

## Entry and exit criteria

Entry requires a Release build, passing unit tests, a healthy database, and a passing functional gate. Exit requires the peak load and recovery stages to meet their budgets, receipt reconciliation to pass, observed overload to be documented and reproducible, and recommendations to identify owners and criteria for the next test. Stress or burst failures become evidence. A failure at target load prevents the peak from being signed off.

## Roles and handoff

The performance tester owns scenario execution, test data, and results. The application developer owns reproduction and database changes. Environment support owns provisioning and monitoring. The business analyst validates the filing mix and service targets. Review the peak decision, defect evidence, and action plan together before expanding the traffic model.
