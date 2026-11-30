# Final acceptance readiness — November 25, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

Haiku 4.5 is the preferred provider for subsequent authorized acceptance tests. Model comparisons and prompt tuning have stopped. The offline correction phase made no paid model calls, live audio connections or deployment. In the subsequent authorized configuration update, the saved provider was changed to Anthropic, model `claude-haiku-4-5-20251001`; live AI and voice remain disabled. Read-only ElevenLabs account checks are recorded below. Existing spending caps/reservations and historical benchmark files are preserved.

## Completed backend corrections

- **N3:** removed the keyword-based identity gate that suppressed public retrieval. Unverified users can retrieve support documents; account identity, eligibility and refund execution remain independently gated. The exact two-window question passes an offline provider replay with real BGE/Qdrant, returns both 60- and 30-day excerpts, and does not request a PIN or create an action.
- **Case 08:** retained the tested incomplete-review guard. An abandoned verified current review creates a recorded simulated human-review ticket. `model.workflow_incomplete` and `backend.routed` distinguish the model omission from backend recovery. No inferred denial, fabricated ticket, pending refund or execution is introduced.
- **Relevance versus provenance:** source quotation validation remains intact. A separate conservative check evaluates requested duplicate/monthly/annual/authorization topics and the documented window coverage, and rejects explicit unsupported topics such as VAT. A real source quotation can pass provenance and fail relevance. A failed relevance check withholds the answer and records a human-review ticket. These finite-corpus lexical/coverage checks are not a universal semantic judge or correctness probability; ambiguous follow-ups and unrecognized paraphrases still need human review or later acceptance evidence.
- **Fresh held-out cases prepared:** [nine cases](../../scripts/scenarios/acceptance_holdout_v3.json) cover public policy, disputed dates, authorization/receipt continuity, annual exceptions, unsupported tax, withdrawal, wrong accounts and information-only requests. They have not been sent to any model. Do not reuse them as “unseen” after running them.

## Request controls and upstream recovery

The existing single-worker FastAPI app now enforces a bounded, per-client-IP sliding window before session creation, chat and voice token work:

| Setting | Default per 60 seconds |
| --- | ---: |
| Session creation | 10 |
| Chat across that client's sessions | 30 |
| Voice-token requests | 5 |
| Maximum active client/route buckets | 10,000 |

Exhausted clients receive HTTP 429 and `Retry-After`. A full limiter table fails closed with 503 until entries expire; active entries are not evicted to admit more requests. Limits apply to failed access-code attempts and cannot be reset by creating another session or changing cookies. The application does not read `X-Forwarded-For` directly. Behind a reverse proxy, strip untrusted forwarding headers and configure Uvicorn to trust only the known proxy. Otherwise multiple users may share the proxy's limit. Never trust arbitrary Internet forwarding headers.

The limiter is process-local and resets on restart. Keep **one worker**, consistent with embedded Qdrant/session serialization. It is not a distributed or perimeter DDoS control. The bounds are configurable, positive and capped; defaults are intended for a small evaluator demo, not load-tested production traffic.

Offline tests inject Anthropic timeout/429/500 and ElevenLabs token timeout/429/500. Automatic provider retries remain disabled. ElevenLabs resource/token requests have a 15-second timeout and sanitized, recoverable API errors. Failed token calls retain spending reservations and issue no grant. Failed model calls preserve recorded receipts; replaying the same request does not call the provider again; an explicit new retry recovers the same receipt. Existing post-commit refund recovery and duplicate prevention also pass. These are injected failures, not induced outages against live providers.

## Validated responses and streaming

The implementation now streams **confirmed progress**, followed by a validated final answer:

1. Real identity completion can emit “Your account is verified.”
2. Real sufficient retrieval can emit “I've retrieved the available policy information.”
3. Tool events continue through SSE; the final action/answer is emitted only after backend confirmation or factual/source/relevance validation.

There are no timed fake progress messages, fabricated audio waveforms, or unverified model-token deltas. The same chunks feed chat and the Speech Engine SDK. The SDK can synthesize confirmed progress while subsequent reasoning runs. A model-only turn with no completed tool still waits for final validation. This preserves an intentional latency tradeoff; it does not claim raw token-by-token model answer streaming.

An offline interruption test closes the voice-channel stream after the first real verification chunk. The model's false candidate text is never published, the session lock is released, verified identity persists, and no refund appears. Actual audible interruption and first-audio latency remain untested.

## Deployment feasibility

Subsequent deployment update: the user supplied VPS capacity snapshots (3 CPUs, low load, 3.1 GiB available RAM, 17 GiB disk before building) and deployed the isolated fixture container. https://swtchbrd.moop.fyi/ and its health endpoint returned 200 over verified HTTPS. This establishes basic public deployment, not load capacity or live-provider acceptance. The local sizing evidence below predates deployment.

A local Linux Docker validation image built successfully, including TypeScript and the production frontend. It was exercised with networking disabled, two CPU quota and a 2 GiB memory limit, using existing embeddings mounted read-only and fixture reasoning with real Qdrant:

| Local observation | Measurement |
| --- | ---: |
| Image size | 450,131,606 bytes (~429 MiB) |
| Embedding files | 67,179,262 bytes (~64 MiB) |
| Peak sampled process RSS | 364.2 MiB |
| Embedding/index/application setup | 0.482 seconds |
| Corpus | 3 documents / 7 chunks |
| Three fixture turns | 0.281 / 0.133 / 0.184 seconds |
| Result | One authorized simulated refund; zero provider calls |

This sample measures one process and a tiny corpus with predownloaded embeddings. It is not a cold-download benchmark, concurrency test, full voice workload, VPS measurement or latency guarantee. See [retained local measurements](../../data/validation/readiness/local-container-profile.json).

Planning envelope for a small Haiku + ElevenLabs demo: **2 vCPU, 2 GiB RAM available to the service, and at least 5 GiB free disk headroom** for the image, embeddings, persistent records, logs, updates and backups. These are provisional allowances above the local sample, not a claim that a particular VPS fits. No local reasoning model or GPU is needed for this proposed deployment. Leave room for the OS, reverse proxy and every existing workload. Larger corpora/concurrency require additional measurement.

Run [the read-only capacity script](../../scripts/check_vps_capacity.sh) on each candidate once its SSH target is known:

```powershell
Get-Content -Raw scripts/check_vps_capacity.sh | ssh user@candidate-host sh -s
```

It reads CPU, uptime/load, available RAM, free space/inodes, process memory, container usage/limits and listening ports. It does not use sudo, install packages, restart services, prune data or modify workloads. Compare available headroom and port ownership before requesting deployment approval. Save the results privately; do not publish host inventory.

Before deployment approval, identify the public hostname/DNS, TLS termination, exact proxy trust addresses, persistent volume/backup location, bounded log retention and outbound API access. Preserve `/api/.../chat` NDJSON streaming, `/api/.../events` SSE without proxy buffering, and WebSocket upgrades on `/ws/elevenlabs`. Set `SECURE_COOKIE=true` and an evaluator access code for the public demo. Keep the application port private behind the proxy. Fresh-browser HTTPS, reconnect and restart persistence checks remain mandatory after an approved deployment.

## ElevenLabs environment and account readiness

**Current configuration, checked November 25, 2026:** the ElevenLabs API key is saved locally; the Anthropic key resolves from the environment. Haiku 4.5 is selected. `ENABLE_LIVE_AI=false` and `ENABLE_VOICE=false`. The mistakenly supplied API Key ID was removed from `ELEVENLABS_ENGINE_ID`; the actual API key was preserved. No engine has been created.

The first read-only inspection was blocked by missing `user_read` and `convai_read` permissions. The user enabled **User → Access** and **ElevenAgents → Read**. The November 25 recheck succeeded on both endpoints:

| Check | Verified result |
| --- | --- |
| Subscription | Active Starter plan, monthly billing |
| Reported quota | `character_count=0`, `character_limit=90000`; 90,000 remaining reported quota units |
| Usage-based overage | Disabled (`max_credit_limit_extension=0`, `can_extend_character_limit=false`) |
| Speech Engine listing | Accessible; zero engines; no further page |

The quota is reported through the API's character fields. It is not a verified number of Speech Engine minutes or a dollar balance. Listing access establishes read permission, not successful engine creation, live voice entitlement or that this quota covers Speech Engine usage. Those remain unverified.

The recheck made two read requests, zero generation calls, zero engine mutations and zero voice sessions. Sanitized evidence: `data/validation/readiness/elevenlabs-account-recheck.json` (gitignored). The earlier failed check is retained separately. Both provider keys are available; the engine ID remains empty. No more key copying is needed now. The user subsequently deployed the fixture app on a VPS; engine creation and live testing still require approval.

- `python -m scripts.check_readiness` checks local configuration and prints secret presence only; it makes no provider calls.
- `python -m scripts.setup_voice --dry-run` previews authenticated engine configuration and limits without contacting ElevenLabs.
- Creating/updating the external engine still requires approval and a public HTTPS/WebSocket endpoint.
- Public [Speech Engine pricing](https://elevenlabs.io/pricing/api) lists $0.08 per minute, excluding taxes. At that list rate, a maximum 180-second session is $0.24 for voice alone; Haiku usage is separate. This is an estimate, not verified account billing or proof that existing credits cover Speech Engine.

[ElevenLabs documents](https://elevenlabs.io/docs/overview/capabilities/speech-engine/) the browser/server WebSocket flow, text streaming and managed interruption. The [Python SDK reference](https://elevenlabs.io/docs/eleven-api/resources/libraries/speech-engine/python-sdk-reference) describes authenticated session handling and transcript-handler cancellation. Existing SDK protocol tests exercise those interfaces locally; they are not evidence of a live provider connection.

## Live acceptance plan — awaiting prerequisites and approval

Before spending: verify entitlement/credits in the account, confirm the applicable usage price, and set an explicitly approved combined model/voice test budget. Retain reservations and provider-side duration/concurrency limits. Do not start a fresh ledger to evade the completed benchmark cap.

| Check | Required observed evidence |
| --- | --- |
| Connection/authentication | Real browser WebRTC connection; authenticated provider WebSocket bound to the same owned session; unsigned/expired grants rejected |
| Microphone/transcripts | Spoken request creates the actual transcript and user message; permission denial has a recoverable UI state |
| Audio output/progress | Audible confirmed progress and final answer; record transcript-to-first-confirmed-text and first-audio timestamps separately |
| Waveform | Input/output levels respond to actual sound and return to quiet without fabricated animation |
| Interruption | Speak during playback; verify old speech stops, previous provider task cancels, and the new turn proceeds; record audible stop latency |
| Shared context | Chat creates a proposal; voice gives exact approval; chat asks for the same receipt; one refund and no repeated action |
| Non-approval/cancellation | Quoted/vague approval cannot execute; withdrawing the proposal clears it; stale approval remains rejected |
| Commit/retry | Interrupt around execution; inspect the stored result before retry; no duplicate refund and no false completion |
| Policy/handoff | Unknown/irrelevant policy answer is withheld; real simulated ticket persists; escalation never displays Resolved |
| Failure/budget | Network loss/reconnect, denied microphone, provider rejection, duration cap and exhausted reservation all fail safely |
| Telemetry | Actual model tokens and timing; voice reservation labeled separately from actual provider usage/credits; record unavailable metrics rather than inventing them |
| Delivery | Fresh-browser public URL works; session ownership, TLS, streaming and reconnect confirmed; capture evidence for the final Loom |

No live result is pre-marked as passed. Collect timestamps, session/receipt/ticket references, screenshots and a short recording; do not record secrets or real payment data. Reconcile available provider usage after the test. Stop at the approved cap or first unsafe result.

## Verification and remaining boundaries

- **102 backend tests passed**, including real local BGE/Qdrant, N3, case-08 replay, relevance/provenance separation, sliding-window limits, upstream failure recovery, safe progress/interruption and offline setup.
- **13 browser tests passed; 1 live-model test skipped.** Tests used an isolated fixture backend with voice disabled. Browser-suite limits were 100 session creations / 300 chat requests per minute; default limit/rejection behavior was tested separately at the API/unit level. The temporary test server was stopped afterward.
- **Docker build / TypeScript / Vite production build passed.** Existing large-bundle warning remains. No lint script is configured. Capacity-script shell syntax and `git diff --check` passed.
- No new model comparison, speculative prompt tuning, frontend redesign, paid calls, VPS modification, deployment or live audio execution. The later user-requested provider configuration correction and read-only account inspection are documented above.

Outstanding: deploy the guided onboarding update and validate its public flow; verify ElevenLabs credit applicability and engine configuration; approve live testing; then run the prepared Haiku cases and live voice checks. The historical Haiku benchmark remains **38/39**. Offline corrections do not turn it into a new live-model acceptance score.
