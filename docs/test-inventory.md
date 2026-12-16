# Test inventory

The manual procedure for each scenario describes what a tester would do and what to check. Automation covers repeatable decisions. Human review covers visual judgment, release readiness, and interpretation of measurement evidence.

| Case | Requirement | Procedure and expected result | Decision and evidence |
| --- | --- | --- | --- |
| T01 | F1, F3 | Submit a valid filing and follow its receipt. Compare ID, year, amount, and return status. | Automate as the k6 functional entry gate. |
| T02 | F2 | Try malformed JSON and values outside the accepted ranges. Retry an accepted ID with the same payload and with a different amount. Expect 400, 200, and 409 respectively. Retrieve the original record again. | Automate at the API. Cover validation boundaries in xUnit. |
| T03 | F3 | Look up issued and pending refunds and request an unknown return, refund, and page. Confirm status and 404 behavior. | Automate in k6. Cover zero-refund state in xUnit. |
| T04 | F4 | Start against the profile database and request health. Expect a ready response from that API process. | Automate in startup scripts, Ansible, and k6. |
| T05 | P1, P2 | Run 120 requests/s with the 35/20/45 mix and review latency, errors, and drops. | Automate the k6 gate and full load profile. Use JMeter as an independent generator. |
| T06 | P4 | Increase rate in stages, apply a sudden burst, and maintain peak traffic for three minutes. Review saturation, recovery, and drift. | Automate load schedules and thresholds. Inspect counters and interpret failed stages manually. |
| T07 | P3 | Compare client-observed 201 receipts with SQLite records after each measured run. Investigate rows committed without an observed receipt. | Automate comparisons and report discrepancies. |
| T08 | P5, F3 | Visit the refund page at a mobile width before and during peak traffic. Check the state and capture response and document timing. | Automate timing, viewport, and state with Playwright. Keep hierarchy, copy, and real-device review manual. |
| T09 | P1, P2, P4 | Compare stage metrics and verify software and host counters cover the measurement window. | Keep release interpretation manual. Automate capture so the reviewer has primary evidence. |
