# Performance requirements

The April filing deadline brings new returns and repeat status checks into the same service. A delayed submission can lead to a retry, and a changed retry must never overwrite a return the service has already accepted. Refund checks must keep working while new returns are being written.

## Workload model

The performance profile models 120 arriving requests per second during the filing peak. Each group of 20 arrivals includes seven submissions, four return-status reads, and nine refund-status reads. That is 42 submissions and 78 reads per second at the target. The peak and the mix are lab assumptions. Both load generators use the same synthetic CSV, cycle through the same read keys, and use unique submission IDs. The k6 functional gate covers invalid requests and retries separately from the peak mix.

An arrival generates one API request. k6 schedules arrivals independently of response time, with capacity to add virtual users. JMeter paces a finite thread group toward the same arrival rate. The load model includes no per-user dwell time because the input already represents the aggregate arrivals. The mobile timing check runs as a separate browser client.

| ID | Requirement | Acceptance |
| --- | --- | --- |
| F1 | Accept a valid return and issue a receipt | POST returns 201 with a location and the submitted fields. The receipt can be used to retrieve the stored return. |
| F2 | Reject invalid or conflicting submissions without overwriting a return | Malformed and invalid input returns 400. An identical retry returns 200. A different payload with the same ID returns 409. |
| F3 | Display the correct return and refund status | Existing IDs return the expected state and amount. Unknown IDs return 404. |
| F4 | Verify operational readiness | Health returns 200 after SQLite can be queried. |
| P1 | Sustain the modeled peak | At least 99% of the offered requests complete, at least 99% of responses are correct, at most 1% HTTP errors, and zero scheduler drops in k6. |
| P2 | Keep responses timely | p95 at or below 250 ms for the mix and each API operation. |
| P3 | Preserve accepted returns under load | Every observed HTTP 201 maps to one SQLite row with the expected ID, year, cents, and state. Record any committed rows for which the client did not observe a receipt. |
| P4 | Quantify overload, recovery, and stability | Identify the first failing stress plateau and its failure mode. Recheck P1 and P2 after the spike and through the short soak. |
| P5 | Check mobile presentation and timing | A touch viewport can read the status without horizontal overflow. Capture navigation timing with and without peak API traffic. |
