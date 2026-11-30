# Current status and active TODO

Updated November 30, 2026.

**The user confirmed live voice testing and supplied a successful deployed authorized-refund transcript.** The application is deployed at [swtchbrd.moop.fyi](https://swtchbrd.moop.fyi/). These deployment results are user-reported; local automated verification is listed separately.

## Completed and recorded

- [x] Implement chat and ElevenLabs Speech Engine integration with shared session state.
- [x] Implement policy document chunking and vector retrieval, confidence guardrails, escalation and simulated support tools.
- [x] Enforce identity verification, policy eligibility, explicit refund approval, cancellation and idempotency in the backend.
- [x] Run the complete local backend suite: **176 passed in 40.08 seconds** after shared write coordination.
- [x] Pass TypeScript and production build. Existing large-bundle warning remains; no lint script is configured.
- [x] Repeat offline browser regressions: 19 passed in the batch; one stale test-navigation failure corrected and passed on focused rerun. Total: 20 distinct offline cases passed; one optional model case skipped.
- [x] Complete guided onboarding, readable Sessions/Knowledge panels, contextual diagnostics and compact chat/voice controls.
- [x] Commit and push application corrections as `33152a4`; user reports updating the VPS and a healthy container.
- [x] User supplied VPS configuration output confirming OpenRouter and ElevenLabs credentials, engine ID, $0.50 run/day/session application caps and a 120-second voice limit, then reported a healthy container after activation.
- [x] User confirmed successful live voice testing on November 30. No independent recording or per-feature timing was supplied with that confirmation.
- [x] Record deployed refund flow from user-supplied transcript, session `73cc97f6`: identity verified, policy retrieved, eligibility checked, customer explicitly entered `confirm refund`, and simulated **$29.00 refund completed**, receipt `REF-1274551033`.
- [x] Update README and technical overview with deployment evidence and its source.
- [x] Add the Antiparty proprietary license, README notice, dependency inventory and third-party notices. Ownership-verification limits remain in the license audit.

See [technical evidence](architecture.md#user-supplied-deployed-refund-evidence) for the displayed tool durations and receipt. Recorded backend steps are not attributed to autonomous model reasoning.

## Remaining submission actions

- [ ] User records the required 3–5 minute Loom screen + webcam walkthrough showing chat, voice including interruption, multi-step tools, RAG and guardrails.
- [ ] User provides the Loom link and submits it with the repository and deployed demo through the recruiter's requested channel.

## Evidence and operating limits

- Live voice success is user-confirmed. No separate audio capture, feature-by-feature test record or audio latency result was supplied to the assistant.
- The deployed refund transcript demonstrates one completed flow; it does not establish every adverse-case outcome or identify the exact provider for that turn.
- Actual provider usage after the user test has not been reconciled. Reservations are not reported as billed cost. Preserve the approved $0.50 application cap; no further live calls are authorized by this documentation task.
- Exact running backend revision was not independently inspected over SSH; deployment completion and container health are supported by user-provided terminal output.
- Production readiness in the supplied rubric concerns rate limiting, graceful error recovery, deployment stability and clear walkthrough communication. Production-scale load certification is not an additional submission requirement.
- Historical test artifacts are retained unchanged for traceability. This checklist describes current delivery and submission work.

The earlier status correction was documentation-only. The subsequently approved engineering corrections are recorded below; no VPS changes or paid calls were made.

## Requested local reliability evaluation

- [x] Completed isolated Linux-volume evaluation with network disabled and simulated provider responses; 806 measured workflows / 2,418 turns, up to 256 concurrent sessions, no load-workflow errors.
- [x] Verified scoped ownership, concurrent refund authorization/idempotency, $0.50 concurrent budget enforcement, rate limiting, and process/container restart persistence.
- [x] Reran local regressions: 160 passed in 28.91 seconds. No paid API calls.
- [x] Recorded confirmed SQLite lock-timeout HTTP 500, latency growth and source-backed retention/query-index findings. See [report, evidence and reproduction](reports/production-reliability-evaluation.md).
- [x] User accepted the evaluation findings and authorized targeted fixes. Original baseline evidence is preserved; final repeat results are below. No production-scale certification.

The user-confirmed deployed voice and refund results above remain current. This evaluation measures a separate offline synthetic workload; it does not replace or fabricate live-provider results.

## Independent engineering audit

- [x] Independent read-only review completed; evidence arithmetic and core source hashes checked.
- [x] Confirmed contention HTTP 500 and uncaught conflicting request-ID error; documented credential-correction, SSE coverage, resource-lifecycle, reproducibility and documentation gaps.
- [x] User accepted the [two-column engineering audit](reports/end-to-end-engineering-audit.md). Implemented and verified scoped corrections in the [correction report](reports/audit-corrections.md). Passing functional tests alone does not establish production readiness.

No deployment, paid calls or application changes were performed for the audit.


## Accepted audit corrections: current delivery status

- [x] Correct SQLite busy handling and off-loop short DB calls; held-writer response measured at 503 in 255 ms, followed by successful recovery.
- [x] Return 409 for conflicting request IDs before response streaming; preserve same-payload replay.
- [x] Recover from wrong/malformed credentials through explicit complete corrections without bypassing ownership or refund approval.
- [x] Bound active SSE streams, verify disconnect cleanup, reclaim idle session locks and add history/event/spend indexes.
- [x] Pin Docker base digests and Linux runtime dependency versions; evaluate the fresh deployment image as the non-root app user with real offline retrieval, SSE and Linux-volume storage.
- [x] Run full backend regressions, frontend build/type check and offline browser regressions. No model/audio calls.
- [x] Preserve the earlier stress failures (5/128 and 9/256). The subsequent shared-write correction passed both levels with zero failures; see [latest measurements](reports/write-coordination.md). No safe production-capacity claim.
- [x] Correct public README positioning and operations links; preserve local development and safe test infrastructure.
- [x] Independent final source/evidence review completed with no blocking findings; approved for the user-authorized commit and push.
- [x] User reported applying the preceding pinned update and a healthy container. The new write-coordination update remains pending below.

No additional infrastructure or UI redesign was added. The existing $0.50 provider configuration was not changed. See [corrections, measurements and remaining limits](reports/audit-corrections.md).

## Repository organization

- [x] Group current guides, reports, historical records, licensing and frozen evaluation scenarios; add navigation indexes and repair relative links.
- [x] Verify moved JSON contents are unchanged and application/build/license files are untouched. No provider calls, application tests or VPS changes were needed for this file-layout change.

## Targeted write-coordination correction

- [x] Add one bounded write-transaction guard shared by async store calls and tool workers; keep reads, retrieval and provider calls outside it.
- [x] Complete 176 backend regressions and repeat the existing isolated Linux-volume workload: 654 workflows / 1,962 turns, zero failures, including 128/256 concurrent sessions. At 256 sessions p99 was 21.07 seconds.
- [x] Independent final source/evidence review passed; no blocking source findings. Documentation encoding corrected before the authorized commit/push.
- [ ] User updates VPS after receiving the pinned command. No paid calls or VPS changes in this task.
