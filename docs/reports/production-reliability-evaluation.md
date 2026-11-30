# Local production reliability evaluation

**Historical baseline.** The findings and original measurements below are preserved. For implemented corrections and the final repeat evaluation, see [audit corrections](audit-corrections.md).

November 30, 2026. Evaluation only; application code and production data were not changed. No paid API calls and no public VPS tests. User-confirmed live voice and the deployed authorized refund remain separate evidence in the [technical overview](../architecture.md#user-supplied-deployed-refund-evidence).

## Result

**806 synthetic three-turn workflows / 2,418 completed turns recorded zero load-workflow errors.** Concurrency reached 256 sessions. The measured throughput plateau was approximately 28–31 turns/second in this harness, with p99 latency reaching 15.47 seconds at 256 concurrent sessions. This is the largest tested concurrency, not a certified safe maximum or an independently established server saturation limit.

Authorization, same-session refund idempotency, ownership checks, concurrent budget reservation, rate-limit recovery, and process/container restart persistence passed the scoped checks. **SQLite write-lock exhaustion caused an unhandled HTTP 500 after 10.02 seconds.** A fresh connection recovered once the lock was released. This is a confirmed application recovery defect; the evaluation is not an all-pass certification.

## Environment and boundaries

- Docker Desktop Linux engine on the local Windows host; one Uvicorn worker, 1 CPU quota, 2 GiB memory and swap ceiling, 256 PID ceiling, network disabled, no published ports.
- SQLite on a dedicated named **Linux Docker volume**, separate from all production and normal local app data. Backend/scripts mounted read-only; repository root and `.env` were not mounted.
- Cached image `swtchbrd:readiness`, exact image ID and application file hashes in the [execution evidence](../evidence/production-reliability-20261130.json). Current backend source was mounted over the cached image. This was not a fresh production image build.
- Fixture reasoning (scripted provider stand-in), synthetic policy retrieval with a disclosed 25 ms delay, actual HTTP/NDJSON, application tools, SQLite transactions, owner cookies and streaming. No external model/audio calls. Fixture token pacing remains in place.
- Load generator and server shared the 1 CPU/2 GiB container. Client setup, transport, SQLite storage and fixture pacing influence results; throughput is not a pure model or server capacity measurement.
- Evaluation ran as root for the dedicated-volume access; the production Dockerfile uses the `app` user. Container-permission hardening was not validated here.
- Stress configuration used 1,000 session/chat requests per second to avoid masking capacity with the normal rate limits. A separate limiter check used 3 requests per 2 seconds. These are test overrides, not saved production settings.
- Short sustained sample: 30 seconds plus in-flight completion. No hours-long soak, real-provider capacity, live audio latency or multi-worker capacity claim.

## Load and latency measurements

Latency is complete HTTP chat-turn response time, including the full streamed response; it is not time to first token. Throughput counts completed chat turns across the whole workload interval, which also includes session creation and receipt snapshots. Percentiles use nearest rank; the single-session sample has only three turns.

| Concurrent sessions | Completed turns | Turns/s | Median ms | p95 ms | p99 ms | Failed workflows |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 3 | 4.233 | 209.565 | 291.024 | 291.024 | 0 |
| 8 | 24 | 18.301 | 287.564 | 684.728 | 694.426 | 0 |
| 32 | 96 | 23.815 | 614.205 | 2446.014 | 3092.355 | 0 |
| 64 | 192 | 28.276 | 1493.007 | 3950.88 | 4741.445 | 0 |
| 128 | 384 | 29.086 | 2796.332 | 5938.582 | 9536.611 | 0 |
| 256 | 768 | 28.008 | 6791.021 | 11025.8 | 15468.991 | 0 |
| 16 (30 s sustained) | 951 | 30.521 | 452.06 | 807.901 | 1161.75 | 0 |

All measured load workflows ended with exactly one simulated receipt and no pending proposal. Error rate was 0/806 workflows for these samples. Deliberately injected contention/rate-limit responses are reported separately rather than hidden in that rate. Refunds are intentionally scoped to each synthetic session; this does not test global financial idempotency across independent customer accounts or payment systems.

## Resource and database measurements

- Server sampled RSS rose from 226.55 MiB at one session to 259.40 MiB at 256. Sampling interval: 100 ms; this is not an exact peak.
- Container memory peak including the load generator: 610.39 MiB during extended stress. No OOM or OOM-kill events recorded.
- Server CPU averaged 5.64% of one core at one session, 27.13% at 256, and 25.39% in the sustained sample. These figures exclude the controller process. Container cgroup counters recorded CPU throttling; the controller shares that quota, so the plateau cannot be attributed solely to server CPU saturation.
- Cumulative isolated data grew from an empty Linux volume to 10,133,504 bytes (9.66 MiB), including 1,128 sessions, 6,810 messages, 15,826 events and 1,119 synthetic receipts. These totals include the interrupted/repeated harness attempt; they are not just the 806 reported load workflows.
- SQLite integrity check: `ok`. At 6,810 messages, 100 sequential history queries on one connection measured median 0.140 ms, p95 0.199 ms, p99 0.287 ms. Query plan: `SCAN messages`. This is a warm, uncontended read sample, not a write-throughput measurement.
- Separate real BGE/Qdrant single-session control, no network, 1 CPU/2 GiB: 3 documents, 7 chunks; startup 1.521 s; three turns 0.254/0.140/0.178 s; one mock refund; peak process RSS 364.2 MiB. This validates the real retrieval path for one fixture session, not concurrent vector-search capacity.

## Integrity, isolation, security and recovery

| Check | Observed result |
| --- | --- |
| 16 concurrent confirmations without pending approval | Zero refunds |
| 16 concurrent authorized/replayed confirmations, including timeout after commit | Exactly one receipt |
| Other owner's snapshot/chat/voice-token requests | HTTP 404 for all three; unrelated session history unchanged |
| Missing application request header / oversized message | HTTP 403 / 422 |
| 40 simultaneous model/voice-labelled $0.10 reservations across sessions | Five accepted; $0.50 total; remaining reservations rejected |
| Limiter with 64-bucket bound and 5,000 synthetic client keys | 64 retained, 4,936 rejected; expired-capacity recovery passed |
| HTTP limiter: six requests against 3/2-second bound | 200, 200, 200, 429, 429, 429; 200 after window expired |
| Application process restart | Receipt, history, pending proposal and verified identity preserved |
| Docker container restart with same dedicated volume | Receipt, history, pending proposal and verified identity preserved |
| SQLite write lock held beyond 10-second busy timeout | HTTP 500 at 10,022.361 ms; generic response body; fresh connection returned 200 after release |
| Simulated model/voice timeout, 429 and 500 | Existing offline regression cases passed, including retained reservations, sanitized errors, no automatic paid fallback, and recovery |
| Secret redaction and SDK transport | Existing offline trace and OpenRouter transport regressions passed; no real credentials supplied to load containers |

The full local regression suite passed **160 tests in 28.91 seconds**, including 18 action tests, 15 identity-routing tests, 11 OpenRouter transport tests, 7 API/voice protocol tests, 6 upstream-failure tests, 3 rate-limit tests and 3 trace tests. These are included subsets, not extra tests to add to 160. SDK/provider responses in these tests are mocked. This is a passing offline regression result, not new live-model or microphone execution.

Security review boundary: owner hashing/cookie checks, request-header enforcement, input validation, spending and secret-redaction code/tests were reviewed. Public synthetic scenario credentials are intentional demo data. This is not a penetration test, dependency vulnerability scan or proof that no security defects exist. Production TLS, cookie settings and the live VPS filesystem were not inspected.

## Prioritized confirmed findings

1. **P1 — SQLite lock-timeout recovery:** an exclusive writer held beyond the busy timeout produces HTTP 500 and can close a reused HTTP connection. The controller initially stopped on that closure; logs and the subsequent fresh-connection recovery are retained. Application code was not fixed during this evaluation.
2. **P2 — Latency growth under concurrency:** throughput flattened near 28–31 turns/s while p99 rose to 15.47 s at 256 sessions. This is measured queueing/throughput behavior for this harness, not proof of which component is the sole bottleneck. Do not advertise 256 low-latency sessions based on these results.
3. **P2 — Retained per-session state and table scans:** source keeps an in-memory lock for every chatted session with no eviction path. A separate diagnostic check retained three locks after three completed sessions. SQLite history queries scan messages; there is no session index on that table. These are confirmed growth risks, not measured memory exhaustion or a quantified large-database slowdown. The 2 GiB memory limit was not reached.

No speculative scaling changes were implemented. Review these findings before deciding whether any change is needed for the prototype.

## Test-setup corrections and retained evidence

The first attempt used a Windows bind mount for SQLite despite the known Linux-volume deployment. That was a preventable setup error. It was stopped and excluded from primary results. The corrected evaluation used a dedicated Linux volume.

The first Linux-volume run stopped when a post-error recovery request reused the closed HTTP connection. The harness was corrected to checkpoint results, preserve the contention error and reconnect. Its unsaved sustained phase was repeated; cumulative storage counts include the first attempt. Existing completed concurrency samples were reused rather than rerun.

An extended diagnostic endpoint initially returned 404 because the application's catch-all static mount preceded it. No lock count is inferred from that response. The harness-only route ordering was corrected and separately checked with three sessions. The performance measurements were not rerun for that diagnostic-only fix. No application route was changed.

Public [JSON evidence](../evidence/production-reliability-20261130.json) includes raw per-turn timings, result counters, image/source provenance, hashes and these limits. Original logs, excluded samples, the synthetic restart cookie and JUnit XML remain under ignored `data/validation/`; the cookie is not included in the public evidence. All evaluation containers are stopped; the dedicated test volume is retained for review. No production container or volume was touched.

## Reproduction

Use [scripts/evaluate_reliability.py](../../scripts/evaluate_reliability.py). Build a dedicated image from this repository with its normal Dockerfile; dependency resolution may differ from the recorded cached image, so record the resulting image ID. Never pass `.env` or production volumes. Use a new empty output directory and volume per evaluation; existing checkpoints intentionally resume a previous run.

Example in local PowerShell after building an evaluation image (not on the VPS):

```powershell
New-Item -ItemType Directory -Force data/validation/reliability-new | Out-Null
docker volume create swtchbrd-eval-new-data
docker run -d --name swtchbrd-eval-new --network none --cpus 1 --memory 2g --memory-swap 2g --pids-limit 256 --user 0 --mount "type=bind,source=$((Get-Location).Path)/data/validation/reliability-new,target=/evaluation" --mount type=volume,source=swtchbrd-eval-new-data,target=/evaluation/app-data --entrypoint python swtchbrd:reliability -m scripts.evaluate_reliability
```

Wait for `READY_FOR_CONTAINER_RESTART` in that container's logs, then restart only `swtchbrd-eval-new` with `docker restart -t 2 swtchbrd-eval-new`. It exits after recording container persistence. Run a second isolated container with the same output/volume and `--extended` to measure 128 and 256 sessions. The load script only contacts loopback; network isolation enforces the no-provider boundary. Run `python -m pytest backend/tests -q` with paid/voice flags disabled for the separate regressions. The existing `scripts/profile_local_runtime.py` produces the single-session real-vector control when the already-downloaded model is mounted read-only at `/models`.

## Review boundary

Stop after evaluation. No deployment command is needed for these measurements. The user runs any future VPS update after separately reviewed changes; no public load/stress command is proposed.
