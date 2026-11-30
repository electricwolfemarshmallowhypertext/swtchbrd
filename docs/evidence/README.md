# Execution evidence

These files support the engineering reports. Original measurements are preserved, including failed and intermediate runs.

| File | Contents |
| --- | --- |
| [Write-coordination evidence](write-coordination-20261130.json) | Repeated workload after shared write admission, image hashes and 176-test regression result |
| [Audit correction evidence](audit-corrections-20261130.json) | Final image manifest, source hashes, regressions, load samples and intermediate diagnostics |
| [Initial reliability evidence](production-reliability-20261130.json) | Baseline measurements before the targeted fixes |
| [SSE connection check](check-event-connections.py) | Reproducer for admission limits and disconnect cleanup inside the isolated evaluation container |

See the [correction report](../reports/audit-corrections.md) for execution boundaries. The connection check targets the local evaluation harness, not the public application. Private runtime state and credentials remain outside Git.
