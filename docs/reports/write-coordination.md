# Shared SQLite write coordination

November 30, 2026. Targeted follow-up to the [audit correction evaluation](audit-corrections.md). No provider calls, voice activation or VPS changes.

## Result

**128 sessions: 0 failed workflows, previously 5. 256 sessions: 0 failed workflows, previously 9.** The full repeated workload completed 654 three-turn workflows / 1962 turns with zero workflow failures. The original measurements remain unchanged in the earlier report.

**176 backend tests passed in 40.08 seconds.** The deployment image built successfully. Four added regressions verify shared admission for tool and async writes, reads during a held writer, bounded admission/recovery, rollback release, and retrieval outside the write guard. No frontend code changed; browser tests were not repeated for this backend transaction-boundary correction.

## Surgical change

The previous async limiter covered ordinary store calls but not transactions made directly by tool workers. Both paths now enter the same thread-safe writer guard in Store.db before starting a write transaction. The guard is released after commit, rollback or connection failure.

Admission waits at most five seconds per transaction; the existing 250 ms SQLite busy timeout still handles external writers. These are per-operation limits, not an end-to-end response deadline. A timeout remains a controlled retryable storage error. No blind transaction replay was added.

Read-only store methods bypass the writer guard. HTTP/SSE reads still share the one-slot async limiter and can queue behind a waiting writer; the regression proves direct worker read availability, not unlimited endpoint responsiveness. Retrieval and provider work remain outside the guard.

The scope remains one application Store in the existing single-worker process. This is not cross-process coordination. SQLite, APIs, UI, policy checks, explicit refund approval, transaction atomicity and same-session duplicate protection are unchanged.

## Repeat measurements

Same harness and resource boundary: fresh Linux Docker volume, non-root app user, deployment Dockerfile image, one CPU, 2 GiB RAM/swap ceiling, 256 PIDs, no network, actual local BGE/Qdrant retrieval and owned SSE connections. Reasoning is fixture-based. The generator and server share CPU; the sustained run requests 30 seconds plus in-flight completion. These results do not measure paid model or audio latency.

| Concurrent sessions | Completed turns | Turns/s | Median ms | p95 ms | p99 ms | Failed workflows |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 2.976 | 191.826 | 288.602 | 288.602 | 0 |
| 8 | 24 | 13.98 | 362.143 | 769.54 | 772.59 | 0 |
| 32 | 96 | 18.218 | 1219.932 | 2521.864 | 2583.358 | 0 |
| 64 | 192 | 18.286 | 2724.779 | 4692.672 | 4704.914 | 0 |
| 16 sustained | 495 | 15.737 | 801.131 | 1451.102 | 1501.166 | 0 |
| 128 | 384 | 17.37 | 5754.859 | 9896.668 | 9929.486 | 0 |
| 256 | 768 | 16.257 | 12829.36 | 21004.604 | 21069.902 | 0 |

Queueing replaces write-contention failures with waiting. At 256 sessions, p99 complete-turn latency was **21.07 seconds**. Zero failures in this sample does not establish fast responses at that load, a production capacity guarantee or unlimited scalability.

## Safeguards and persistence

- Held external SQLite writer: HTTP 503 in 254.94 ms; HTTP 200 after release.
- Concurrent authorization check: zero unauthorized refunds; one receipt under authorized/replayed requests. Final duplicate receipt groups: zero.
- Concurrent spending: 40 attempts at $0.10 admit five, reserving exactly $0.50. No provider charges incurred.
- Cross-owner snapshot/chat/voice-token access returns 404. Missing request header returns 403; oversized text returns 422.
- Rate limit returns three 200s then three 429s; subsequent request succeeds after the window.
- Process and container restarts preserve identity, history, pending approval and receipt.
- Four SSE connections admitted for one owner; fifth rejected with 429; disconnect cleanup leaves zero active streams. Final retained session locks: 0.
- SQLite integrity: ok. Container peak memory including generator: 878.55 MiB; no OOM kill recorded.

## Evidence and reproduction

Evaluated image: sha256:32af7c819fcc21f3dcf24b19460332a03dcc1995a2c422a910137d986ceb28f2. Matching application source hashes, package versions, raw turn samples, regressions and all measured checks are saved in [execution evidence](../evidence/write-coordination-20261130.json). Private restart cookies are excluded.

Use the unchanged [reliability harness](../../scripts/evaluate_reliability.py) and [isolated reproduction procedure](audit-corrections.md#reproduction-and-review), including the container restart and extended 128/256-session phase. Do not run against production data or the public VPS.

Independent final source and evidence review passed. The reviewer checked source hashes, regression counts, workload arithmetic, latency samples and exported evidence. Documentation encoding defects found during review were corrected before commit. No source blocker remains; approval covers the measured scope, not production-scale certification.
