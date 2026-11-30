# Technical architecture

[README](../README.md) · [Setup and operations](operations.md)

This document describes the checked-in implementation as of November 30, 2026. It distinguishes source behavior, recorded offline verification, and live acceptance. It does not certify the deployed version or production readiness.

## Components and responsibilities

| Component | Implementation | Responsibility |
| --- | --- | --- |
| Frontend | [App.tsx](../frontend/src/App.tsx), [components](../frontend/src/components), [liveSignal.ts](../frontend/src/liveSignal.ts) | Conversation UI, approval controls, event-derived status, observability, microphone controls. |
| HTTP and WebSocket API | [main.py](../backend/main.py) | Session ownership, endpoints, NDJSON chat delivery, SSE events, voice connection entry point. |
| Orchestrator | [orchestrator.py](../backend/orchestrator.py), [routing.py](../backend/routing.py) | Per-session turn serialization, bounded model loop, tool gating, cancellation, direct handoff routing, persisted progress. |
| Model adapter | [anthropic_adapter.py](../backend/anthropic_adapter.py) | OpenRouter/Anthropic message conversion, tool-result correlation, request reservations, usage accounting. |
| Action layer | [actions.py](../backend/actions.py), [fixtures.py](../backend/fixtures.py) | Typed tool arguments, sample account records, authoritative refund rules and simulated actions. |
| Response validation | [responses.py](../backend/responses.py), [policy_relevance.py](../backend/policy_relevance.py) | Validate state, receipts, amounts, quotation provenance, and synthetic-policy coverage. |
| Retrieval | [documents.py](../backend/documents.py), [rag.py](../backend/rag.py) | Source validation, custom chunking, local embeddings, Qdrant indexing and similarity retrieval. |
| Persistence | [store.py](../backend/store.py) | SQLite sessions, messages, events, refunds, tickets, request tracking, voice grants and spending ledger. |
| Voice | [voice.py](../backend/voice.py), [LiveSignal.tsx](../frontend/src/components/LiveSignal.tsx) | Speech Engine protocol, session binding, interruption handling, measured audio visualization. |
| Configuration | [config.py](../backend/config.py), [.env.example](../.env.example) | Provider selection, feature flags, limits, paths and deployment settings. |

```mermaid
flowchart LR
  UI[React interface] -->|HTTP chat / SSE events| API[FastAPI]
  UI <-->|WebRTC audio| Voice[ElevenLabs Speech Engine]
  Voice <-->|Authenticated WebSocket| API
  API --> Agent[Shared orchestrator]
  Agent <-->|Tool selection and structured replies| Model[Haiku 4.5 via OpenRouter]
  Agent --> Actions[Python action and validation layer]
  Actions <--> RAG[Qdrant and local BGE embeddings]
  Agent <--> DB[SQLite]
  Actions <--> DB
```

Voice and paid inference are opt-in. The diagram describes integration paths, not evidence that live audio acceptance has passed. Ollama and direct Anthropic adapters remain for historical evaluation; OpenRouter is the configured default provider.

## Request lifecycle and streaming

1. The browser creates an owned session with a selected synthetic customer. An HttpOnly, SameSite-strict cookie identifies the owner; the session ID alone is insufficient for access.
2. Chat submits a message and request ID. The orchestrator serializes turns for that session and persists messages and events.
3. In guided mode, a deterministic fixture driver selects the workflow. In live mode, the bounded reasoning loop offers tools permitted by the current backend state, for up to six iterations.
4. Python validates tool names and arguments and enforces action prerequisites. Tool start/completion/failure events include recorded results and measured duration.
5. Backend-confirmed progress can stream while work continues. Candidate model answers remain buffered; a separate schema-constrained reply step checks them against records before publication.
6. The browser updates conversation content and derives both Live Signal displays from session state and recorded events.

The chat POST returns `application/x-ndjson`; the event endpoint returns `text/event-stream` and replays persisted events. This is live progress/event delivery, **not raw token-by-token publication of unvalidated model prose**. The additional validation call trades latency for controlled output. Source: [main.py](../backend/main.py), [orchestrator.py](../backend/orchestrator.py), [responses.py](../backend/responses.py).

## Actual tool contracts

These are the implemented tools, not the example names in the design reference. There is no separate `get_subscription` tool: `verify_identity` returns the tier and contract information.

| Tool | Input | Backend behavior |
| --- | --- | --- |
| `verify_identity` | Email and four-digit demo PIN | Matches the selected account; returns tier, contract and transaction facts. Repeated failed attempts escalate. |
| `retrieve_policy` | Question | Performs vector retrieval and stores evidence. Below-threshold evidence creates an escalation. |
| `check_eligibility` | Transaction ID | Requires identity and applicable evidence; uses code-owned rules to deny, escalate, or create a pending proposal. |
| `execute_refund` | Transaction ID | Requires the pending proposal and explicit customer confirmation. Amount comes from account records. Returns a simulated receipt. |
| `create_escalation` | Reason | Records a structured simulated ticket with relevant state and evidence. It does not contact a real support team. |
| `cancel_refund` | No additional arguments | Clears a pending proposal; does not reverse a committed refund. |

Tool schemas reject extra fields. Unknown tools and invalid arguments are rejected. Refund approval recognizes the explicit `confirm refund` phrase, with limited punctuation handling; added amounts or instructions are not blanket authorization. Refunds are idempotent per session and transaction. Losing an acknowledgement after commit can recover the existing receipt without a second refund. Sources: [actions.py](../backend/actions.py), [routing.py](../backend/routing.py), [store.py](../backend/store.py).

## Model decisions versus backend controls

The backend now performs mandatory verification before model inference for personal requests with one explicit, unambiguous credential pair. General policy questions bypass this step. The model selects among the remaining permitted tools and proposes a structured reply. A redundant credentials reply after verification is rejected and replaced with authoritative account/status output, with explicit backend attribution. See [identity correction and evidence](archive/identity-orchestration-correction.md). The backend owns identity, policy eligibility, approval, amounts, receipts, cancellation and persistence. Direct human requests, withdrawal handling and some completion recovery are state-driven backend interventions. They must not be counted as independent model reasoning success.

For credential placeholders, the backend can bind a single explicitly supplied email/PIN under constrained rules; it does not guess account credentials. Unsupported state claims and fabricated refund details are rejected. Historical credential substitution remains unexplained because the original raw HTTP response was not captured. The correction and exact evidence limits are in [acceptance-correction-review.md](archive/acceptance-correction-review.md).

## Document ingestion and grounding

The [policy corpus](../knowledge/policies) contains three labeled synthetic Markdown documents derived from the code-owned refund rules. The recorded corpus produces seven chunks. Documents cannot introduce new action permissions.

[documents.py](../backend/documents.py) requires TOML metadata: document ID, known policy ID, title, string version, and `synthetic = true`. It rejects invalid or duplicate IDs, empty content and paths escaping the source directory.

- Markdown sections retain heading context.
- Body chunks are bounded at **900 characters**, split on whitespace.
- Long sections overlap by up to **120 characters**; separate sections do not overlap.
- Chunk IDs include source identity, content hash, offsets and chunker settings.
- Payloads retain exact text, document/policy/version IDs, heading, source path and line positions.

These character limits are simple and source-addressable; they are not tokenizer-aware limits. Local `BAAI/bge-small-en-v1.5` embeddings index title, heading and passage in Qdrant's `swtchbrd_policy_chunks_v1` collection. Unchanged vectors are retained. Replacements are embedded before mutation; stale entries are removed after upsert. Upsert and deletion are separate operations, so indexing is not an atomic collection swap. Source: [rag.py](../backend/rag.py).

Retrieval requests three results normally and up to eight for recognized comparison queries. The default threshold is **0.65 cosine similarity**, not a probability of correctness. Retrieved quotations must pass provenance checks separately from source-clause coverage checks. The comparison/query classifier and coverage rules are bounded to this synthetic corpus; they are not universal semantic verification. Sources: [rag.py](../backend/rag.py), [policy_relevance.py](../backend/policy_relevance.py), [responses.py](../backend/responses.py).

## Voice and session continuity

The browser uses the ElevenLabs React SDK and WebRTC. Speech Engine connects to `/ws/elevenlabs`; the backend verifies its JWT and a short-lived grant binding it to an owned session. Voice transcripts use the same orchestrator and SQLite records as chat. Provider conversation history is not authoritative application state.

Interruption cancels active generation while preserving committed actions. The UI samples SDK audio volume for the waveform; non-audio animation represents processing state. Startup rejection is caught and returns control to chat. Generated text does not prove the customer heard the audio.

Engine checks enforce authenticated access, session-grant headers, bounded duration/concurrency/daily conversations, and disabled bursting. Offline SDK/protocol tests verify portions of this integration. The user confirmed live voice testing on November 30 after VPS activation. This is user-reported acceptance; no separate audio recording, per-feature results or latency measurements were supplied with that confirmation. Sources: [voice.py](../backend/voice.py), [setup_voice.py](../scripts/setup_voice.py), [test_api_voice.py](../backend/tests/test_api_voice.py).

## Observability and spending

The drawer shows recorded events, tool durations, turn/model latency, available tokens and estimated costs. Request traces redact emails, four-digit values, credential fields and configured keys in a copy; provider payloads are unchanged. Correlated returned text/tool arguments are labeled unverified. These traces are application/SDK boundaries, not raw HTTP captures; thinking blocks are excluded. Sources: [tracing.py](../backend/tracing.py), [Observability.tsx](../frontend/src/components/Observability.tsx).

OpenRouter uses explicit bearer authentication, no direct-Anthropic fallback, zero SDK retries, a 30-second request timeout, a 600-output-token ceiling and configured provider price ceilings. A conservative reservation precedes each request. Successful usage settles the ledger; incomplete calls retain reservations. Daily, session and optional lifetime-run budgets are enforced transactionally. Voice reserves the capped session amount; it does not report actual ElevenLabs credits or invoices. Configured rates are estimates, not verified current provider pricing. Sources: [anthropic_adapter.py](../backend/anthropic_adapter.py), [orchestrator.py](../backend/orchestrator.py), [store.py](../backend/store.py), [config.py](../backend/config.py).

## Resilience and deployment boundaries

Per-IP sliding-window defaults are 10 session creations, 30 chat requests and 5 voice-token requests per 60 seconds. Tracking is bounded to 10,000 keys; rate exhaustion returns 429 and a full tracking table fails closed with 503. Active SSE connections are capped at 256 per process and 4 per owner by default; disconnect cleanup releases slots. Session locks use weak references so idle locks are reclaimed. Limits and session locks are process-local. Use one backend worker; horizontal scaling requires shared coordination. Sources: [rate_limit.py](../backend/rate_limit.py), [main.py](../backend/main.py).

SQLite BUSY/LOCKED returns a retryable 503 before streaming or a terminal error after streaming starts. Short async DB calls run off-loop through a one-slot limiter. Both those calls and action workers now share a write-transaction guard on the application Store, with a five-second admission timeout. Read-only transactions bypass that guard; HTTP/SSE reads can still queue in the async limiter. Retrieval and provider work never hold the writer guard. The busy wait is 250 ms per DB operation, not a total request guarantee. Conflicting request IDs return 409; identical requests retain replay behavior. Additive indexes support session history, events and spending queries.

[Dockerfile](../Dockerfile) pins base-image digests and [Linux Python versions](../requirements-linux.lock.txt), builds the frontend with Node 24 and runs FastAPI on Python 3.12 as a non-root user. [compose.yaml](../compose.yaml) defines one application service, localhost port `8017:8000`, persistent `app-data`, a health check, one CPU, a 2 GiB memory limit, 256 PIDs and rotated logs. Embedded Qdrant and SQLite share the persistent application volume. An external HTTPS reverse proxy is required for public access and incoming voice WebSockets.

This is a bounded single-host prototype, not a demonstrated highly available service. A healthy container or public page does not establish live functional acceptance. See [operations](operations.md).

## Verification and known limitations

Recorded November 30 results, including the approved offline audit-correction verification:

| Evidence | Result and boundary |
| --- | --- |
| Backend regression suite | 176 passed in 40.08 seconds after the shared write-coordination correction. Covers actions, retrieval, session ownership, response validation, spending and offline voice protocol. |
| Frontend refinement | Production build and TypeScript passed. The latest offline browser batch passed 19 cases; one stale navigation test was corrected and passed on focused rerun, for 20 distinct passing cases. One optional model case skipped. |
| Backend corrections | Deterministic identity verification, policy relevance/coverage, refund authorization and recovery are covered by offline tests. The user subsequently supplied a successful deployed refund transcript. |
| Live audio | User confirmed successful live voice testing on November 30 after VPS activation. Independent audio capture and per-feature timing were not supplied. |

Sources: [current TODO](requirements.md), [backend tests](../backend/tests), [browser tests](../frontend/tests), and the user-supplied deployment evidence below.

The [write-coordination evaluation](reports/write-coordination.md) repeats deployment-image Linux-volume tests with real local retrieval and SSE: 654 workflows completed with zero failures, including 128/256 sessions. The earlier overload failures are preserved in the audit report. At 256 sessions p99 complete-turn latency was 21.07 seconds. This is not production-scale certification.

Recorded engineering limits: audio latency has not been supplied, the frontend build retains a large-bundle warning, and no lint script is configured. Production-scale load testing is not part of the supplied assessment requirements and is not a submission gate.

## User-supplied deployed refund evidence

On November 30, 2026, the user supplied a transcript from `https://swtchbrd.moop.fyi/`, session `73cc97f6`, with displayed timestamps of 12:50 PM. No provider calls, database inspection or independent replay were performed for this documentation update.

The transcript shows this sequence:

| Step | Displayed result | Displayed tool duration |
| --- | --- | --- |
| Customer inquiry | Duplicate charge; assistant requests demo credentials | Not applicable |
| `verify_identity` | Maya Chen verified; Pro, monthly | 53 ms |
| `retrieve_policy` | Policy evidence retrieved; similarity 0.849 | 482 ms |
| `check_eligibility` | $29.00 eligible under `duplicate-v1`; customer approval required | 97 ms |
| Customer authorization | Explicit `confirm refund` after the proposal | Not applicable |
| `execute_refund` | Simulated $29.00 refund, receipt `REF-1274551033` | 57 ms |
| Confirmation card | Completed; payment method displayed as `Not provided` | Not applicable |

The first three tools show 632 ms combined tool time. These are transcript-reported tool durations, not independently measured end-to-end latency. Similarity 0.849 is a retrieval score, not an answer-correctness probability.

This supports one successful deployed verification-to-authorized-refund flow. The transcript does not identify the provider serving that turn or independently prove persistent state after reload. Backend-mandated verification remains a backend intervention. Separately, the user explicitly confirmed live voice testing on November 30; the transcript itself is not an audio recording. No additional model or voice calls were made to update this documentation.
