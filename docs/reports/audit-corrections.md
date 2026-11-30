# Audit corrections and repeat reliability evaluation

**Follow-up:** [Shared SQLite write coordination](write-coordination.md) resolved the remaining sampled 128/256-session failures. The measurements below are preserved as the preceding baseline.

November 30, 2026. Targeted corrections to the [accepted audit](end-to-end-engineering-audit.md). No paid calls, live voice activation, public VPS tests or deployment occurred.

## Result

Both P1 defects and the scoped P2 implementation defects are corrected and covered by offline regressions. Documentation defects are corrected. **This is not production-scale certification.** The final workload recorded 634 attempted workflows, 1861 successful chat turns and 14 failed workflows at the two highest concurrency levels. Failed turns are excluded from successful-turn latency and throughput figures.

The held-writer case changed from HTTP 500 after 10,022 ms to controlled HTTP 503 in **255 ms**, with a subsequent HTTP 200 after unlock. Concurrent health responsiveness and midstream/disconnect cleanup are covered by focused tests. The 250 ms SQLite busy timeout is per operation, not a total request-latency guarantee: queueing and cleanup can add time.

## Corrections and evidence

| A: Problem / issue / gap / overstatement | B: Verified, real engineering solution |
| --- | --- |
| P1: Unhandled SQLite contention and event-loop blocking | Short async store calls run through a single-slot worker limiter. BUSY/LOCKED becomes a retryable response; midstream failure produces terminal error events without requiring a successful DB write. Atomic action workers remain separate. Held-lock, recovery, concurrent health, cancellation and receipt-preservation tests pass. |
| P1: Conflicting request ID escaped after streaming began | Atomic request claim and initial stream preflight return HTTP 409 for changed payloads. Identical payloads retain replay behavior. Permanent session limits remain terminal errors, not retryable storage errors. |
| P2: Credential corrections remained ambiguous forever | Explicit complete credential corrections replace previous candidates. Malformed replacements invalidate old candidates but permit a later complete correction. Unrelated non-credential messages are ignored. Helper and mocked-provider workflow regressions cover wrong, ambiguous and corrected inputs; ownership and approval gates remain enforced. |
| P2: Missing SSE load coverage and connection bounds | Each workload opens an owned SSE stream. Defaults cap active streams at 4 per owner and 256 per process. Real HTTP check admitted four, rejected the fifth with 429/Retry-After, and returned to zero after disconnect. Global-limit behavior has a unit test. |
| P2: Retained session locks and table scans | Weak lock references preserve holders/waiters while allowing idle cleanup. History/event/spend indexes are additive. Final state: zero retained session locks, zero active streams; history query uses messages_session_created. |
| P2: Unrepresentative cached image and floating runtime versions | Fresh deployment Dockerfile build, digest-pinned Node/Python bases, exact Linux runtime package versions, non-root app user, real offline retrieval and named Linux storage. Image ID, package versions and matching source hashes are saved. Wheel artifact hashes are not pinned. |
| P2: Largest concurrency overstated as capacity | Measured results below include failures and long tails. Shared generator CPU, short duration and fixture reasoning prevent a production capacity claim. No architecture replacement or speculative scaling was added. |
| P3: Guided demo description and stale operations anchor | README now identifies the normal backend flow and distinguishes fixture/live configuration. Public demo is primary; local development/testing remains available. Operations anchor corrected. |

During correction review, the independent agent caught malformed-correction recovery and permanent-session-limit classification defects; both received regressions. Load testing then exposed temporary storage errors being described as invalid identity credentials. Those now produce retryable storage errors, never a fabricated mismatch or successful action. Intermediate measurements remain in the evidence.

## Exact evaluated image and workload

- Image: `sha256:d10c30848984d17518e15b823b25b275314284ee2c3881ecf60b4980dd85050e`.
- Dockerfile deployment runtime, app UID 1000, one Uvicorn worker, 1 CPU, 2 GiB RAM/swap ceiling, 256 PID ceiling.
- Fresh dedicated Linux Docker volume for SQLite/Qdrant. Model mounted read-only. Only test output uses a host bind mount. No application source overlay and no .env mount.
- Fixture reasoning, actual local BGE embeddings/Qdrant, real HTTP chat and SSE, actual tools, transactions and session state. No model/audio provider calls.
- Generator shares the container CPU budget. Host contention and client overhead are included; these numbers are not an independently isolated server saturation measurement.
- Load-test request limits are increased only in the harness. Separate checks verify production limiter logic. The sustained sample requested 30 seconds and finished in 38.67 seconds including in-flight work.

## Measurements

Latency is the complete successful streamed chat response, not first token. Throughput includes session setup and SSE receipt delivery. Percentiles use nearest rank. Small samples and failures limit interpretation.

| Concurrent sessions | Successful turns | Turns/s | Median ms | p95 ms | p99 ms | Failed workflows |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 2.978 | 187.994 | 335.941 | 335.941 | 0 |
| 8 | 24 | 13.206 | 389.98 | 594.837 | 605.625 | 0 |
| 32 | 96 | 17.605 | 1098.033 | 2056.625 | 2126.493 | 0 |
| 64 | 192 | 19.212 | 2481.864 | 4279.22 | 4338.189 | 0 |
| 16 sustained | 435 | 11.249 | 798.795 | 1688.677 | 12097.292 | 0 |
| 128 | 369 | 11.212 | 10658.416 | 12030.736 | 12467.899 | 5 |
| 256 | 742 | 18.083 | 10734.879 | 17849.526 | 18012.418 | 9 |

Bursts through 64 sessions and the 16-session sustained sample had zero workflow failures. The sustained p99 of 12097.292 ms is a real long-tail result; it is not omitted. At 128 and 256 sessions, controlled application storage errors stopped 5/128 and 9/256 workflows respectively. This establishes an observed failure boundary in this harness, not a safe production limit.

SSE p99 delivery lag reached 2200.412 ms. Final sampled server RSS peaked at 469.18 MiB. Container memory peak, including the generator, was 879.74 MiB; no OOM kill was recorded. Final data footprint was 9,179,747 bytes, including corpus/storage and synthetic budget databases. History query median/p95/p99 were 0.007/0.007/0.009 ms over 100 warm queries. This is not a long-term storage-growth forecast.

## Integrity, recovery and regressions

- **172 backend tests passed in 41.97 seconds.** Includes captured-response identity replays, simulated provider timeout/429 recovery, authorization, cancellation and budget tests.
- Browser batch: 19 passed, one stale test-navigation failure, one optional model case skipped. Corrected test navigation then passed individually: **20 distinct offline cases passed**. No UI code changed.
- TypeScript and production build passed. Existing large-bundle warning remains; no lint script exists.
- Ownership isolation: snapshot/chat/voice-token requests from another owner return 404; other-owner message count stays zero. Missing request header returns 403; oversized input returns 422.
- Sixteen unauthorized approval attempts create zero refunds. Sixteen concurrent authorized/replayed requests, including timeout-after-commit simulation, preserve one receipt. Final database duplicate receipt groups: zero. Guarantees are scoped to a simulated session, not a real global payment ledger.
- Forty concurrent $0.10 reservations admit five and stop at $0.50. These are local ledger entries, not incurred provider charges.
- HTTP limiter sequence: 200, 200, 200, 429, 429, 429; then 200 after the window. Bounded key tracker rejects 4,936 of 5,000 new-key attempts and recovers after expiration.
- Process and container restarts preserve verified identity, messages, pending approval and receipt. SQLite integrity check: ok.
- User-confirmed deployed voice and the $29 refund transcript remain separate deployment evidence. No new live reasoning/audio acceptance is claimed.

## Reproduction and review

Use [scripts/evaluate_reliability.py](../../scripts/evaluate_reliability.py) in a dedicated container built from the deployment Dockerfile, with `--network none --cpus 1 --memory 2g --memory-swap 2g --pids-limit 256`. Mount a fresh named Linux volume at `/evaluation/app-data`, writable by UID 1000, a separate output directory at `/evaluation`, and the downloaded BGE model read-only at `/models`. Set `EVAL_REAL_RETRIEVAL=1` and `EVAL_WITH_SSE=1`. Run `python -m scripts.evaluate_reliability --directory /evaluation`; restart only that isolated container when it prints `READY_FOR_CONTAINER_RESTART`. After it exits successfully, run the same image/mounts with `--extended`. Never point this harness at production data or the public VPS.

The [SSE admission/disconnect check](../evidence/check-event-connections.py) runs via Python stdin inside the isolated evaluation container while its harness server is running.

The [machine-readable evidence](../evidence/audit-corrections-20261130.json) includes raw successful-turn samples, failures, earlier diagnostic runs, source hashes, package inventory and regression results. Synthetic ownership cookies in private restart-state files are excluded. The original [baseline report](production-reliability-evaluation.md) is preserved.

Independent final source and evidence review completed with no blocking findings. The reviewer checked source hashes, test totals, workload arithmetic, failures, SSE cleanup and exported evidence for credentials/cookies. Review approval covers this bounded evidence, not production-scale certification. Any VPS update is performed by the user; a source rebuild uses the pinned inputs but need not reproduce identical OCI image bytes.
