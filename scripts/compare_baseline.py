import argparse
import json
from pathlib import Path


def metrics(path):
    data = json.loads(path.read_text())["metrics"]
    return (
        data["http_req_duration"]["values"]["p(95)"],
        data["http_reqs"]["values"]["rate"],
        data["business_success"]["values"]["rate"],
    )


def main():
    parser = argparse.ArgumentParser(description="Compare two k6 CI summaries from the same runner.")
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    old_p95, old_rps, old_success = metrics(args.baseline)
    new_p95, new_rps, new_success = metrics(args.candidate)
    limit = max(old_p95 * 1.30, old_p95 + 10)
    print(f"p95: {old_p95:.2f} → {new_p95:.2f} ms, with a {limit:.2f} ms regression ceiling.")
    print(f"Throughput: {old_rps:.2f} → {new_rps:.2f} requests/s (95% minimum retention).")
    print(f"Valid responses: {old_success:.2%} → {new_success:.2%} (99% minimum).")
    return new_p95 > limit or new_rps < old_rps * 0.95 or min(old_success, new_success) < 0.99


if __name__ == "__main__":
    raise SystemExit(main())
