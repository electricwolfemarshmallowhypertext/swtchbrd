# Engineering reports

| Report | Status |
| --- | --- |
| [Shared SQLite write coordination](write-coordination.md) | Latest targeted correction; zero workflow failures in repeated 128/256-session samples, with latency limits disclosed |
| [Audit corrections and repeat evaluation](audit-corrections.md) | Preceding correction report; preserves the overload failures addressed by shared write coordination |
| [Independent end-to-end audit](end-to-end-engineering-audit.md) | Accepted baseline findings; read alongside the corrections |
| [Initial reliability evaluation](production-reliability-evaluation.md) | Historical measurements that exposed the contention defect |

Raw results live in [execution evidence](../evidence/README.md). These reports distinguish offline simulated providers from user-confirmed deployment results.
