"""Compact recorded results without raw request receipts or per-second logs."""
import argparse
import csv
import json
import re
from collections import defaultdict
from pathlib import Path

STAGE = re.compile(r"http_reqs\{scenario:(s\d+_r(\d+))\}")
RUNTIME = {
    "CPU Usage (%)": "api_cpu_peak_pct",
    "GC Heap Size (MB)": "gc_heap_peak_mb",
    "Time paused by GC (ms / 1 sec)": "gc_pause_peak_ms_per_s",
    "ThreadPool Thread Count": "threadpool_threads_peak",
    "ThreadPool Queue Length": "threadpool_queue_peak",
    "Request Rate (Count / 1 sec)": "api_request_rate_peak",
    "Working Set (MB)": "api_working_set_peak_mb",
}


def read_json(path):
    return json.loads(path.read_text())


def k6_row(source, summary):
    metrics = summary["metrics"]
    def val(name, key, default=0):
        return metrics.get(name, {}).get("values", {}).get(key, default)

    row = {
        "run": source.name, "generator": "k6",
        "requests_completed": val("http_reqs", "count"),
        "completed_rps": val("http_reqs", "rate"),
        "p95_ms": val("http_req_duration", "p(95)"),
        "median_ms": val("http_req_duration", "med"),
        "correct_pct": 100 * val("business_success", "rate"),
        "http_error_pct": 100 * val("http_req_failed", "rate"),
        "dropped": val("dropped_iterations", "count"),
        "seconds": summary["state"]["testRunDurationMs"] / 1000,
        "gate_passed": (source / "runner.exit").read_text().strip() == "0",
    }
    for name in ("submit", "return", "refund"):
        row[f"{name}_p95_ms"] = val(f"http_req_duration{{operation:{name}}}", "p(95)")
    stages = []
    offer = summary.get("workload", {}).get("stages")
    if offer is None:
        legacy_seconds = {"delete-stress": 18, "delete-smoke": 8,
                          "delete-probe-480": 25, "delete-probe-960": 25}
        offer = [(int(match[2]), legacy_seconds[source.name])
                 for key in sorted(metrics) if (match := STAGE.fullmatch(key))]
    for index, (rate, seconds) in enumerate(offer, 1):
        scenario = f"{{scenario:s{index}_r{rate}}}"
        completed = val(f"http_reqs{scenario}", "count")
        dropped = val(f"dropped_iterations{scenario}", "count")
        correct = val(f"business_success{scenario}", "rate")
        p95 = val(f"http_req_duration{scenario}", "p(95)")
        stages.append({
            "run": source.name, "stage": index, "offered_rps": rate, "seconds": seconds,
            "requests_completed": completed, "completed_per_scheduled_second": completed / seconds,
            "p95_ms": p95, "correct_pct": 100 * correct, "dropped": dropped,
            "stage_passed": (completed >= 0.99 * rate * seconds and correct >= 0.99
                             and dropped == 0 and p95 <= 250),
        })
    return row, stages


def jmeter_row(source):
    with (source / "load.jtl").open() as stream:
        samples = list(csv.DictReader(stream))
    dashboard = read_json(source / "dashboard/statistics.json")
    total = dashboard["Total"]
    with (source / "workload.csv").open() as stream:
        workload = next(csv.DictReader(stream))
        seconds = int(workload["seconds"])
        offered = int(workload["offered_rps"])
    ok = sum(row["success"] == "true" for row in samples)
    http_errors = sum(not row["responseCode"].startswith(("2", "3")) for row in samples)
    row = {
        "run": source.name, "generator": "JMeter", "requests_completed": len(samples),
        "completed_rps": total["throughput"], "p95_ms": total["pct2ResTime"],
        "median_ms": total["medianResTime"], "correct_pct": 100 * ok / len(samples),
        "http_error_pct": 100 * http_errors / len(samples),
        "gate_passed": (ok / len(samples) >= .99 and total["pct2ResTime"] <= 250
                        and len(samples) >= seconds * offered * .99),
    }
    for name in ("submit", "return", "refund"):
        row[f"{name}_p95_ms"] = dashboard[name]["pct2ResTime"]
    return row, []


def capture_metrics(source):
    with (source / "runtime.csv").open() as stream:
        runtime = defaultdict(list)
        for row in csv.DictReader(stream):
            name = RUNTIME.get(row["Counter Name"])
            if name:
                runtime[name].append(float(row["Mean/Increment"]))
    with (source / "host.csv").open() as stream:
        host = list(csv.DictReader(stream))
    result = {name: max(samples) for name, samples in runtime.items()}
    result.update({
        "host_samples": len(host), "host_cpu_peak_pct": max(float(x["cpu_percent"]) for x in host),
        "host_available_ram_min_mb": min(int(x["available_ram_bytes"]) for x in host) / 1_000_000,
        "host_free_disk_min_mb": min(int(x["free_disk_bytes"]) for x in host) / 1_000_000,
    })
    for direction in ("read", "write"):
        key = f"disk_{direction}_bytes_total"
        if host[0][key] and host[-1][key]:
            result[f"host_disk_{direction}_mb"] = (int(host[-1][key]) - int(host[0][key])) / 1_000_000
    return result


def write_csv(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="") as output:
        writer = csv.DictWriter(output, keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: round(v, 5) if isinstance(v, float) else v for k, v in row.items()})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("runs", nargs="+", type=Path)
    args = parser.parse_args()
    runs, stages = [], []
    args.output.mkdir(parents=True, exist_ok=True)
    for source in args.runs:
        if (source / "summary.json").is_file():
            row, parts = k6_row(source, read_json(source / "summary.json"))
        else:
            row, parts = jmeter_row(source)
        verification = read_json(source / "verification.json")
        row.update({key: value for key, value in verification.items() if isinstance(value, int)})
        row["sqlite_lock_timeouts"] = (source / "server.log").read_text().count("SQLite lock timeout")
        row.update(capture_metrics(source))
        runs.append(row)
        stages.extend(parts)
    write_csv(args.output / "runs.csv", runs)
    write_csv(args.output / "stages.csv", stages)


if __name__ == "__main__":
    main()
