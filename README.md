# Filing season performance lab

This lab tests whether a tax-return intake and refund-status service can accept filings and keep status checks responsive during the April deadline rush. It connects each performance requirement to a repeatable workload and verifies that every acknowledged filing was persisted.

## Overview

The modeled peak is 120 requests per second: 35% new returns, 20% return-status checks, and 45% refund-status checks. The suite measures normal load, overload, spike recovery, and short-duration stability. Playwright times the server-rendered refund page in a mobile viewport.

## Architecture

```mermaid
flowchart LR
    Clients[k6, JMeter, Playwright] --> API[ASP.NET Core API]
    API --> DB[(SQLite)]
    API --> Runtime[Runtime counters]
    Host[Host counters] --> Report[Results and Office exports]
    Runtime --> Report
    Clients --> Report
    DB --> Reconcile[Receipt reconciliation]
    Reconcile --> Report
```

| Route | Purpose |
| --- | --- |
| `POST /returns` | Validate and persist a filing, and return a receipt. |
| `GET /returns/{id}` | Retrieve intake state and filing fields. |
| `GET /refunds/{id}` | Retrieve refund state and amount. |
| `GET /refund-status/{id}` | View the refund state and amount in a browser. |
| `GET /health` | Confirm the service can query its database. |

## Design decisions

- A caller supplies a filing ID. An identical retry receives the current receipt. A conflicting retry returns 409 without changing the stored filing.
- SQLite uses write-ahead logging so that reads can continue while a filing is committed.
- Both load tools use the same synthetic data and transaction mix. The receipt verifier compares HTTP acknowledgments to SQLite rows directly.
- The performance harness records client timing alongside runtime and host samples. A separate stress schedule isolates the first failing traffic plateau.

## Getting started

### Prerequisites

Install .NET SDK 10, Java 21, Python 3.12 or later, and Node.js 24. Run these commands from the repository root.

```sh
scripts/install_tools.sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
dotnet tool install dotnet-counters --tool-path tools/dotnet-tools --version 10.0.750501
npm ci
PLAYWRIGHT_BROWSERS_PATH="$PWD/tools/playwright" npx playwright install chromium
```

Set `DOTNET` and `DOTNET_ROOT` when using a user-local SDK. `scripts/install_tools.sh --k6-only` prepares the CI generator.

### Run

```sh
scripts/dev_up.sh perf
curl -f http://127.0.0.1:5087/health
curl -f http://127.0.0.1:5087/refund-status/seed-001
scripts/dev_down.sh perf
```

Pass `dev` for the Debug profile on port 5086. To build, start, health-check, and smoke-test the performance profile with Ansible, run `.venv/bin/ansible-playbook -i localhost, ansible/perf.yml`.

### Test

```sh
dotnet test tests/Intake.Tests -c Release
scripts/dev_up.sh perf
scripts/gate.sh
scripts/measure.sh load
scripts/dev_down.sh perf
```

Measurement modes are `smoke`, `ci`, `load`, `stress`, `spike`, `soak`, `step`, `probe`, `jmeter`, and `mobile`. Run `PLAYWRIGHT_BROWSERS_PATH="$PWD/tools/playwright" npm run mobile -- .local/mobile-baseline.json` while the API is idle to collect the browser baseline. Raw samples and the JMeter dashboard are generated under `docs/results/raw/`. Each measurement begins with the functional gate. Stress thresholds can exit nonzero when a plateau exceeds the budget.

## Results

The 120 requests/s peak run completed at 8.24 ms p95 with zero HTTP errors or dropped arrivals. Each of the 1,890 acknowledged filings matched its stored row. Read the [results report](docs/results/report.md) for the peak-load decision and the [defect log](docs/defects.md) for overload diagnosis and retest evidence.

## Roadmap

Repeat the workload with generators on separate hosts. Extend the soak through a longer filing window and add a production-shaped data set before setting capacity targets for a deployed service.

## Repository structure

| Path | Contents |
| --- | --- |
| `src/Intake/`, `tests/Intake.Tests/` | Service and xUnit coverage |
| `perf/` | Functional gate, load profiles, JMeter plan, synthetic CSV, and mobile check |
| `scripts/`, `ansible/` | Setup, measurement, reconciliation, reporting, and regression gates |
| `.github/workflows/ci.yml`, `azure-pipelines.yml` | CI definitions |
| `docs/` | Requirements, test analysis, execution plan, defect log, and evidence |
