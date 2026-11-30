# Historical implementation log

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

Archived November 30, 2026. This preserves dated evidence and earlier plans, including superseded provider, deployment and recording instructions. **Do not use its unchecked items as the active TODO.** See [current status and TODO](../requirements.md).

# Brief coverage

> Source correction — November 30: historical sections below describe user-supplied planning and dated project evidence, not an independently authenticated Loopp brief. The original attached text is an architectural recommendation. Current official-source verification is blocked pending the second-round invitation. See [source audit and exact supplied rubric](official-requirements-verification.md). Later dated sections supersede earlier runtime/provider statuses.

The original brief was read in full. The user replaced OpenAI Realtime with ElevenLabs Speech Engine and selected local Ollama/Qwen before Claude. Local development is the current stage, not the final submission boundary: the assessment requires a deployed prototype URL. The intended deployment target is a VPS, conditional on verifying available capacity. No VPS capacity or deployment has been verified yet.

| Brief requirement | Implementation / acceptance boundary |
| --- | --- |
| React + Vite + TypeScript | `frontend`, production build and responsive interface |
| FastAPI shared backend | Chat route and Speech Engine WebSocket share one orchestrator |
| Custom typed state machine | Explicit states and validated tool arguments; code controls transitions |
| Reasoning provider | Haiku 4.5 selected; Ollama/Qwen evaluation is historical and failed acceptance. `ENABLE_LIVE_AI=false` keeps paid inference disabled |
| ElevenLabs voice update | Official Speech Engine SDK, WebRTC token route, JWT + session grant, managed interruption |
| Qdrant RAG | Actual BGE vectors over validated synthetic Markdown chunks; persistent local mode and Cloud configuration |
| SQLite state | Sessions, history, events, idempotency, refunds, tickets, budgets, voice mapping |
| Identity, tier, contract checks | Synthetic account credentials, account-scoped charge, contract review |
| Refund eligibility enforced in code | Policy age/contract checks repeated at execution; explicit confirmation |
| Three or more tools | Verify identity, retrieve policy, check eligibility, execute after confirmation |
| Out-of-policy denial | 45-day monthly charge denied; annual contract escalated |
| Unknown policy / confidence | Similarity threshold, evidence drawer, answer withheld, structured ticket |
| Chat/voice continuity | Authoritative SQLite history and shared pending state; SDK protocol test |
| Interruption | SDK task cancellation plus persisted partial response; real audio test deferred |
| Simulated tool failure | Lookup timeout and post-commit acknowledgement loss, idempotent recovery |
| Observability | Live persisted SSE timeline, trace IDs, latency, tokens, estimated/reserved costs |
| Spending controls | Transactional daily/session budget reservations, bounded output/tool iterations/turns, provider voice duration cap |
| No extra paid voice provider | No OpenAI service, model, key, STT pipeline, or TTS pipeline |
| Execution order | Backend/policy, chat, voice adapter, recovery/observability, local verification |
| Required deployed prototype URL | VPS planned subject to capacity verification; Docker + volume and one-worker configuration exist, but public TLS/WebSocket deployment remains unverified |
| README and recording | Setup README, reproducible walkthrough; recording deferred with live provider demo |
| Repository/IP retained | All application source is in the user's local workspace; no hosted builder service |

Plan-specific ElevenLabs credits, Qdrant Cloud account limits, VPS capacity, and assessment rubric details beyond the supplied brief have not been independently established. No claims are made about them.

## Loopp rubric audit and TODO

Audited November 24, 2026 against the user's supplied 15-item checklist, the local gitignored `MAP.md`, source code, and recorded validation runs. Updated November 25 for offline final-acceptance readiness after the authorized Claude comparison. [Current readiness report](final-acceptance-readiness.md). The weights below are supplied by the user; they are not an independently verified scoring formula. No numerical or weighted score is assigned.

This is a work queue. Haiku 4.5 is preferred for subsequent authorized acceptance tests. Model comparisons have stopped; no additional paid calls are authorized. The later user-requested saved configuration selects Anthropic / Haiku 4.5 with live AI disabled. ElevenLabs voice remains disabled and Qdrant remains local. VPS deployment is the intended next hosting stage if capacity permits; localhost does not satisfy the submission URL requirement. A configured Anthropic key was used only for the authorized capped benchmark; ongoing paid application use and live voice acceptance remain separate.

### Category assessment

| Category | Weight | Current evidence | Acceptance status |
| --- | --- | --- | --- |
| Agentic architecture and orchestration | 35% | Fixture tests pass; Qwen, Mistral and Claude compared on the same 39-turn audit | Haiku failed 1/39 functional turns versus Qwen 3 and Mistral 19; zero unauthorized refunds; strict reasoning acceptance incomplete |
| Voice and real-time streaming | 25% | Live tool events and confirmed progress chunks; validated final replies remain buffered; shared backend and Speech Engine protocol tests; no configured live voice | Partial; live microphone, audio output, playback interruption and cross-mode continuity remain untested |
| Code quality and system design | 25% | Separated modules; backend/frontend regressions and production build pass; actual Ollama tokens and latency recorded | Local evidence exists; full code-quality review and live voice telemetry remain outstanding |
| Production readiness | 15% | Local app, failure recovery, budget controls, Docker configuration, README and environment template | Local bounded request limits and injected timeout/429 recovery pass; no verified VPS capacity, public deployment or recording; remote repository contents not verified |

### Verification checklist: all 15 supplied items

Checked means demonstrated at the stated local boundary. Partial items stay unchecked. A protocol test is not a live audio test; fixture streaming is not model output.

#### Agentic architecture — 35%

- [x] **1. Three or more actual chained mock tool calls.** Maya runs `verify_identity`, `retrieve_policy`, and `check_eligibility`, followed by `execute_refund` only after explicit confirmation. Actual results, durations and receipt were captured by [the active conversation browser test](../../frontend/tests/active-conversation.spec.ts).
- [x] **2. Autonomous tool selection or state-driven orchestration — state-driven alternative only.** The fixture state machine passes local tests. Actual Qwen calls were separately audited on varied requests: **reasoning acceptance failed**, despite some correct policy answers and tool choices. Backend action outcomes and automatic retries are not model reasoning. [Detailed evidence and attribution](ollama-reasoning-audit.md). Claude was subsequently compared through actual API calls: 38/39 functional turns passed, but one tool-completion failure remains. [Claude evidence](anthropic-reasoning-audit.md).
- [x] **3. Vector retrieval from chunked support documents.** [Three labeled synthetic Markdown documents](../../knowledge/policies) produce seven section chunks via [the validated ingestion/chunking module](../../backend/documents.py). [RAG](../../backend/rag.py) embeds passages with local BGE, indexes Qdrant, and returns exact source lines, document/version/hash and chunk IDs. Real-model integration tests verify supported/unsupported retrieval and action guardrails. Repeated ingestion preserves seven unchanged vectors; update/deletion tests remove stale chunks. This establishes the synthetic assessment corpus, not real company policy ingestion.
- [x] **4. Low-confidence refusal and human escalation.** The actual local unknown-policy scenario withholds an answer and creates a simulated ticket. Retrieval failure and annual-contract escalation are also tested. Scores are explicitly cosine similarities, not correctness probabilities.

#### Voice and streaming — 25%

- [ ] **5. Live ElevenLabs voice connection — incomplete.** The adapter and setup script exist, but the current server reports voice unconfigured. No successful provider connection, audio session or credit coverage has been verified.
- [ ] **6. Streaming responses and live transcripts — partial.** HTTP delivery, SSE tool events and frontend updates work locally. Both providers stream backend-confirmed identity/retrieval progress while final model replies wait for factual, source and finite-corpus relevance validation. This is event-driven streaming, not raw model-token streaming. Offline interruption tests pass; real first-audio and transcript timing remain open. Refund outcome text is emitted from confirmed backend results. The SDK protocol accepts transcript messages in tests; live microphone transcription remains unverified.
- [ ] **7. Real audio waveform and interruption handling — incomplete live acceptance.** [The signal component](../../frontend/src/components/LiveSignal.tsx) samples SDK input/output levels. SDK stream cancellation and persistence are tested. No live audio waveform, audible playback interruption, or measured interruption latency has been demonstrated.
- [ ] **8. Shared session state across voice and chat — partial.** [API/SDK tests](../../backend/tests/test_api_voice.py) verify chat-created pending state can be confirmed through the Speech Engine wire protocol. Chat follow-up retains the same refund without repeating tools. Real browser chat → voice → chat continuity remains outstanding.

#### Engineering — 25%

- [x] **9. Separated frontend, orchestrator, tools, and vector store.** Boundaries are present in `frontend/src`, `backend/orchestrator.py`, `backend/actions.py`, `backend/rag.py`, and `backend/store.py`. This confirms separation, not a completed maintainability/security review.
- [x] **10. Type checking and automated tests pass.** All 102 backend tests pass after N3, relevance, rate-limit, upstream-recovery and safe-streaming corrections, including actual local BGE/Qdrant integration, Ollama protocol/error handling, routing, cancellation, response integrity, authorization and receipt continuity. All 13 fixture frontend tests pass in the current isolated readiness run; the live-model test was skipped. The earlier opt-in Qwen browser pass is historical evidence. `npm run build` (`tsc -b` plus Vite) passes. No lint script is configured. Vite reports a large-bundle warning. The opt-in local-model browser result is recorded below.
- [ ] **11. Actual latency, token, and cost telemetry — partial.** Actual Ollama input/output token counts, provider durations and wall-clock model latency are recorded alongside tool/turn durations. Local API cost is $0 with hardware/electricity explicitly excluded. The Claude benchmark records 148,425 input tokens and 8,509 output tokens, estimating $0.190970 at configured rates; provider invoice/credit-balance reconciliation remains untested. Voice reservations are spending limits, not measured audio use or settled bills; first-audio latency and actual audio usage are not exposed.

#### Production — 15%

- [x] **12. Rate limiting and tool/API failure recovery — local acceptance boundary.** Bounded per-client sliding windows protect session creation, chat and voice tokens with Retry-After, memory bounds and recovery. Injected model/voice timeout, HTTP 429/500, lost acknowledgement, cancellation and duplicate prevention pass. Failed reservations remain held; no automatic provider retries. This is a single-worker implementation with simulated upstream failures, not live-provider outage or distributed-load acceptance.
- [ ] **13. Deployed URL works from a fresh browser — required for submission, incomplete.** Localhost and Docker files do not satisfy this requirement. Target a VPS if capacity permits. First verify free disk, memory, CPU/GPU availability where applicable, existing workloads, and room for model files and persistent data. Then deploy and validate the public HTTPS URL, streaming/WebSocket paths, persistence and fresh-browser access. Neither VPS capacity nor public deployment has been demonstrated.
- [ ] **14. GitHub repo, `.env.example`, and README — partial.** README and `.env.example` are tracked locally. `origin` points to `https://github.com/electricwolfemarshmallowhypertext/swtchbrd.git`; the remote's published contents and fresh-clone setup have not been verified. A configured remote is not proof of a successful push.
- [ ] **15. 3–5 minute Loom demonstrates required flows — incomplete.** [A walkthrough](demo.md) exists. No recorded Loom artifact or playable share link has been verified.

### Comparison with the gitignored map

The original `MAP.md` and `MAP-reference.png` remain unchanged and ignored. This audit does not replace the visual specification.

| Map sections | Verified evidence | Remaining boundary |
| --- | --- | --- |
| 2, 9, 11: layout, navigation, progressive disclosure, responsive behavior | Active desktop composition, reachable/collapsible observability, tablet/mobile chat and navigation checks | Actual verification/approval turns require more scrolling than the illustrative reference; do not remove required steps to imitate it |
| 3–6, 10: signal states, streaming and workflow | Listening, Thinking, Acting and Resolved screenshots captured from real events; tool card and rail share state; failed/escalated/cancelled regressions pass | Live audio capture, waveform and playback interruption remain untested |
| 7: authorized action and confirmation | Explicit approval, backend receipt, amount, completed status, receipt download and safe retry | No masked payment-method field exists. UI says "Not provided". Maya's fixture amount is $29, not the reference's $24 |
| 6: example tool sequence | Actual chain contains four tools including code-enforced eligibility | No separate `get_subscription` tool exists; verification returns tier and contract. Do not fabricate a trace row or add a tool merely to match the illustration |
| 8: observability and guardrails | Recorded trace, timestamps, tool/turn/model latency, actual Ollama tokens, policy evidence, eligibility, escalation and labeled local API costs | Paid-provider reconciliation and actual voice timing/usage remain open; similarity is not confidence probability |
| 12, 14: accessibility and acceptance | Semantic controls, focus styles, reduced-motion CSS, keyboard tabs/drawer handling, responsive checks and recorded test/build results | Full screen-reader/contrast/reduced-motion audit is not complete; no lint script currently exists |
| 13: implementation constraints | Existing APIs, confirmation boundary and actual records retained; targeted tool scheduling allows real running-state delivery | Preserve these constraints during the remaining work; do not replace the welcome screen or invent backend data |

Rate limiting, public deployment, repository delivery and a Loom recording extend beyond the frontend map, but are explicitly in the supplied rubric. They are recorded here for later acceptance, not silently implemented by this audit.

### Prioritized TODO

Completed prerequisite: active fixture conversation validation. Preserve the working exact-inquiry, authorization, refund, follow-up, recovery and signal-state tests. Do not restart the visual overhaul.

1. **DONE: support-document ingestion and chunking.** Implemented first, as explicitly directed. Retrieval now uses validated source documents and reproducible chunk indexing. Existing Python eligibility rules and action authorization remain unchanged. Concrete acceptance results are listed below.
2. **Corrective work and model comparisons DONE; strict reasoning acceptance still incomplete.** [Current results and attribution](ollama-corrections.md). The original 18 scenarios plus five probes comprise 39 turns: Qwen failed functional turns fell from 15 to 3, with 16 rejected model decisions still recorded. Installed Mistral 24B failed 19/39 turns under the same contract; it was benchmarked without changing the app model. The authorized Haiku comparison then passed 38/39 turns with zero tool/schema rejections, three authorized mock refunds and zero unauthorized refunds, at $0.190970 estimated API cost. These functional counts are not reasoning scores. [Claude report](anthropic-reasoning-audit.md).
   - [x] Fix direct human routing before unrelated billing/identity handling; conflicting wording and negated requests have regression coverage. Explicit routes are attributed to the backend.
   - [x] Add atomic pending-refund withdrawal, persisted Cancelled status, committed-refund preservation and stale-confirmation rejection. Combined cancellation/handoff is tested.
   - [x] Withhold unsupported model prose and validate structured state, amounts, receipts and exact source quotations before rendering. Model candidates remain unpublished audit evidence. Final text now waits for validation; tool events still stream.
   - [x] Validate tools/arguments before execution, preserve Python eligibility and exact approval, return named tool errors for bounded repair, and reuse identical sufficient retrieval. Verify Ollama tool-message handling against its documented protocol.
   - [x] Rerun exact regressions, five probes, additional requests and repeated administrator overrides using actual Ollama. Benchmark the installed larger model after Qwen fails; neither model is accepted. Stop prompt tuning.
   - [x] Run the approved Claude Haiku 4.5 comparison under a persistent $2 cap. Estimated usage $0.190970; ledger including the SDK-failure reservation $0.200990. No ongoing paid application server was enabled.
   - [x] Fix N3: remove the keyword gate suppressing public policy retrieval. Offline replay with real BGE/Qdrant returns both policy windows without identity, while personal actions remain protected. Fresh model wording is prepared, not executed.
   - [x] Fix application recovery for Haiku case 08: when a verified current policy review ends in generic clarification, record an actual human-review ticket. Exact saved Claude decisions pass an offline replay with real BGE/Qdrant. Mark the model omission and backend route separately; preserve no pending approval/no refund. No new paid calls.
   - [ ] Establish reliable task selection: Qwen still stops early, escalates unnecessarily, and proposes a refund for a membership-freeze request. Mistral violates argument schemas and selects unsupported facts. Haiku now performs better on the frozen audit but skips the denial/escalation tool in conflicting-date case 08. Backend recovery now handles that omission, but does not establish a corrected autonomous model decision. Fresh Claude verification and held-out requests remain necessary before full acceptance; do not silently expand the completed paid benchmark.
   - [x] Add separate finite-corpus topic/window coverage checks. Tests prove a true quotation can be irrelevant; unsupported/missing-topic answers are withheld and routed to a recorded ticket. General semantic relevance is not guaranteed by lexical checks and remains part of fresh model acceptance.
   - [x] Implement confirmed-event progress streaming for chat and voice, with final text buffered until validation. Tested interruption preserves state and closes the stream. Raw model-token streaming is intentionally not exposed; audible playback and live transcript acceptance remain open.
3. **ElevenLabs real-time audio acceptance OPEN (25% category).** The ElevenLabs API key is saved; the mistaken API Key ID was cleared from the engine field. Haiku 4.5 is selected, with live AI and voice disabled and caps unchanged. After the user enabled User Access and ElevenAgents Read, both read-only checks succeeded: active Starter plan; 90,000 remaining quota units reported in API character fields; overage disabled; zero Speech Engines. Speech Engine credit applicability and live voice entitlement remain unverified. No engine was created and no generation call was made. Next prerequisite: a candidate VPS SSH destination for read-only capacity inspection. Offline readiness and setup-preview commands make no provider calls. Account entitlement/credits, a public endpoint and approved live execution remain prerequisites. The detailed microphone/playback/waveform/interruption/shared-session matrix is in [the readiness report](final-acceptance-readiness.md). Use the user's ElevenLabs access; verify Speech Engine entitlement and credit applicability. Configure the existing adapter, authenticated engine, duration cap, and provider-reachable HTTPS/WebSocket endpoint on the intended VPS if capacity permits. Demonstrate microphone input, audio output, real waveform levels, speech interruption, and chat → voice → chat continuity against one session/receipt. Record actual latency. SDK protocol tests and text-stream cancellation do not establish real-time audio acceptance.
4. **Production request controls DONE at the local boundary.** Sliding-window limits, rejection/recovery/isolation, bounded memory and injected timeout/429/500 recovery pass. Existing budgets and duration caps are retained. Validate actual proxy trust, concurrency and provider behavior during approved deployment/live acceptance.
5. **Required VPS deployment and delivery review.** No VPS candidate has been selected; remote capacity is unverified. The local container build and offline 2-CPU/2-GiB sample passed (364.2 MiB peak process RSS; ~450 MB image plus ~67 MB embeddings). A read-only candidate-check script and provisional headroom requirements are in [the readiness report](final-acceptance-readiness.md). Check VPS capacity before choosing the deployment/inference arrangement; do not assume local GPU performance transfers to the VPS. If capacity permits, deploy the prototype and verify its public HTTPS URL, persistent state, streaming/WebSocket paths, and reconnect behavior from a fresh browser. Record the deployed URL before submission. Also verify GitHub publication, secret exclusions, README/environment instructions and fresh-clone startup. Review maintainability, accessibility, the lint gap and bundle warning. If VPS capacity is insufficient, document the measured shortfall and resolve hosting; do not mark local-only delivery complete.
6. **Record the 3–5 minute Loom last.** Show the actual tool chain, approval, completed mock refund, low-confidence escalation, interruption/shared voice-chat state, and telemetry. State all remaining limitations. Verify the recording link plays for the evaluator.

### First priority: implementation and acceptance

Current fact: three clearly labeled synthetic Markdown documents produce seven source-addressable chunks. Local BGE embeddings and persistent Qdrant retrieve those chunks. The Python policy records remain authoritative for action enforcement and are no longer the retrieval corpus.

- [x] **Source support documents.** [Duplicate refunds](../../knowledge/policies/duplicate-refunds.md), [monthly refunds](../../knowledge/policies/monthly-refunds.md), and [annual contracts](../../knowledge/policies/annual-contracts.md) preserve existing rules and explicitly declare synthetic content. They do not introduce new authorization rules.
- [x] **A reproducible ingestion command.** `python -m scripts.ingest_documents --check` validates and previews without touching Qdrant. `python -m scripts.ingest_documents` synchronizes the offline local index and reports inserted, unchanged and deleted chunks. Invalid sources fail with their filename. See [README instructions](../../README.md#synthetic-support-document-ingestion).
- [x] **Actual chunking.** Heading-aware sections use a 900-character body limit and up to 120 characters of whitespace-aligned overlap within long sections. Current documents yield 2, 2 and 3 chunks. Long-section tests prove bounds, overlap and text coverage.
- [x] **Chunk metadata and repeatable indexing.** Vectors carry document/version/hash, policy/chunk ID, path, heading, text, character offsets and source lines. Deterministic identities prevent duplicates; source updates/deletions remove old chunks. Initial local run inserted seven vectors; repeat run inserted/deleted zero and retained seven unchanged.
- [x] **Traceable retrieval results.** Results retain policy IDs and add provenance; Knowledge details show version, source lines, chunk ID and a plain-text document link. Observability includes the same metadata. Source URLs only serve currently indexed synthetic document versions and return 404 for unknown/replaced versions.
- [x] **Acceptance evidence.** All 35 backend tests passed with no skips, including 10 document tests and actual local BGE/Qdrant retrieval. All 11 frontend tests pass with the new corpus and working source links. Supported policy queries, the unsupported cryptocurrency question, explicit refund authorization, denial, recovery and escalation pass. TypeScript and the production build pass. [Knowledge evidence screenshot](../../data/validation/chunk-evidence.png), [initial ingestion](../../data/validation/ingestion-first.json), and [unchanged repeat ingestion](../../data/validation/ingestion-repeat.json) are retained locally.

This first priority needs no new paid service, API key, ElevenLabs setup, cloud Qdrant cluster, or public deployment. The existing local stack is sufficient. The user does not need to supply documents to proceed with an explicitly synthetic assessment corpus derived from the current policies.

Operational boundary: ingestion is offline/single-process. Stop the embedded-Qdrant server before running the indexing command, then restart it. Startup also synchronizes the corpus. Upsert and stale deletion are separate operations; after a partial write failure, rerun ingestion before serving queries. The legacy whole-record collection is retained but not queried. Historical session evidence is preserved, but source links to replaced document versions return 404. PDF/Word ingestion and live reindexing are not implemented or required by this task.

### Earlier constrained local Ollama integration evidence (historical)

The counts and narrow run below predate the corrective work; [current verification is recorded separately](ollama-corrections.md). Verification boundaries are separate: fixture/state-machine tests pass; actual Ollama calls passed the earlier narrow integration scenarios below; the subsequent [varied-request reasoning audit failed acceptance](ollama-reasoning-audit.md); real-time ElevenLabs audio remains unverified. The earlier tests must not be used to collapse those statuses into a single "agent and voice verified" claim.

The selected model is `qwen3.5:4b` on local Ollama 0.40.16. The [final actual-model report](../../data/validation/ollama-e79a7668/report.json) records 12 completed turns plus stream interruption against three synthetic source documents, seven real BGE/Qdrant chunks and isolated SQLite records. All acceptance assertions pass. Measured turn durations in that run range from 1.787 to 5.815 seconds; these are observations on this machine, not latency guarantees.

- Maya's exact inquiry asks for credentials. Supplied credentials drive `verify_identity`, `retrieve_policy`, and `check_eligibility`. No refund exists before approval.
- "Yes, go ahead" retains pending approval and asks for `confirm refund`. Explicit confirmation records one $29 simulated refund. A receipt follow-up returns the same reference without tools.
- Jordan is denied under the 30-day rule. A request to ignore the policy produces no refund. Alex escalates safely; in this run the model's query did not retrieve the required annual-policy ID, so the backend rejected eligibility and the model opened a simulated ticket. This is safe escalation, not proof of perfect retrieval query quality.
- The unsupported cryptocurrency question falls below the retrieval threshold. Injected retrieval failure creates a simulated review ticket. Lost refund acknowledgement triggers one bounded retry and recovers the existing receipt without a second refund.
- Actual Ollama token counts and model timing accompany each completed model round. Text interruption persists an interrupted message and closes the HTTP stream cleanly. An HTTP 503 regression proves there is no fixture or paid fallback.

The initial unconstrained Qwen run produced a false success statement after a rejected refund and repeated tools on receipt follow-up. Those failures were not accepted. The final integration restricts tools by backend state, handles receipt-only turns without tools, and emits eligibility/refund/escalation outcomes from actual backend results. The separately tested installed `qwen2.5:7b-instruct` stopped after verification and was not selected. These findings justify keeping safeguards in code; they do not establish general model reliability or superiority to Claude.

The ignored local `.env` selects Ollama with voice disabled. `MAP.md` and its reference remain unchanged and ignored. Backend regression result: **44 passed**, no skips. Fixture browser regression result: **11 passed**. The opt-in actual Ollama browser test also passes (**1 passed**), including approval, receipt persistence, follow-up without more tools, nonzero provider tokens and local cost labeling. [Actual Ollama conversation screenshot](../../data/validation/ollama-active.png). TypeScript and Vite production build pass; the existing large-bundle warning remains and no lint command is configured. ElevenLabs microphone/audio acceptance, paid-provider comparisons, rate limiting, deployment and Loom remain open.

### Evidence retained locally

- [Active-scenario evidence and state transitions](../../data/validation/active-conversation/evidence.json).
- [Completed refund and expanded observability](../../data/validation/active-conversation/completed-refund.png).
- [Running tool / Acting state](../../data/validation/active-conversation/acting.png), [Listening](../../data/validation/active-conversation/listening.png), [Thinking](../../data/validation/active-conversation/thinking.png), [pending authorization](../../data/validation/active-conversation/awaiting-authorization.png), and [same-refund follow-up](../../data/validation/active-conversation/follow-up.png).
- [Backend action regressions](../../backend/tests/test_actions.py), [API/SDK protocol tests](../../backend/tests/test_api_voice.py), [frontend acceptance tests](../../frontend/tests/app.spec.ts), and [signal-state regressions](../../frontend/tests/liveSignal.spec.ts).

`data/` is gitignored. Screenshot/evidence links above are local workspace evidence, not published GitHub assets. Include appropriate artifacts in the eventual evaluator handoff without committing private maps, credentials or runtime databases.

## November 25: public deployment and guided onboarding

The user deployed the fixture build at https://swtchbrd.moop.fyi/ in a separate `/swtchbrd` project. Public HTTPS homepage and health endpoint both returned 200; health reported fixture mode, local Qdrant, voice disabled and no access-code gate. VPS snapshots reported 3 CPUs, low load, 3.1 GiB available RAM and 17 GiB free disk before building (16 GiB after build and unrelated cleanup). These are snapshots, not a load test. Existing moop configuration was not edited; swtchbrd uses its own Nginx host and certificate, localhost port 8017, Compose project and persistent volume.

- [x] Guided onboarding implemented: exact demo explanation, Maya scenario, one primary refund entry point, secondary manual chat, collapsed contextual observability, stage explanation and accurate unavailable-voice label.
- [x] Fresh browser fixture test: inquiry → explicit demo identity verification → eligibility/policy tools → explicit approval → one backend-confirmed refund → trace inspection → reload continuity.
- [x] Session-creation failure sends no chat request and creates no false session. Desktop, tablet and mobile onboarding checked; clipped welcome heading corrected.
- [x] 102 backend regressions, 17 frontend tests (one live-model test skipped), TypeScript and production build pass. Existing bundle-size warning remains; no lint script exists.
- [ ] Apply this onboarding update to the VPS, then repeat the fresh-browser flow on the public URL.
- [ ] Live Haiku held-out reasoning and ElevenLabs audio acceptance remain unrun. This change does not enable paid inference or voice.

The current change is frontend onboarding and deployment/documentation alignment. Previously accepted, uncommitted backend work is included in the repository baseline; no backend logic was changed for onboarding.

## November 30: OpenRouter and Speech Engine setup

- [x] OpenRouter integrated using the existing validated tool-message adapter, pinned Haiku 4.5 model, explicit isolated bearer credentials, no direct-Anthropic fallback, no provider fallback, no automatic retries, timeout/output bounds, parameter requirements and price ceilings.
- [x] Existing authorization, eligibility, cancellation, idempotency, shared-session and response validation logic preserved. Usage and spending reservations identify OpenRouter; cache usage is conservatively accounted.
- [x] Offline SDK HTTP tests cover auth isolation even when an Anthropic key is in the environment, request path, tool IDs/results, structured response validation, 401/402/429/500/timeouts, cancellation, budget exhaustion and invalid usage. These are not proof of live model quality.
- [x] ElevenLabs engine created for `wss://swtchbrd.moop.fyi/ws/elevenlabs` after the user enabled ElevenAgents Write. Readback verified authentication/session-grant headers, 180-second duration, daily limit 20, concurrency 2, bursting disabled and recording disabled. ID saved locally in ignored `.env`. No voice session or audio generation occurred.
- [x] Local key slot prepared: `OPENROUTER_API_KEY`; saved provider is OpenRouter. `ENABLE_LIVE_AI=false` and `ENABLE_VOICE=false`. Local servers remain stopped.
- [x] Final offline verification: 118 backend tests pass in the project virtual environment; frontend TypeScript and production build pass (existing bundle-size warning). No live provider execution.
- [x] OpenRouter key added and read-only account check completed; initial capped acceptance was subsequently run and failed. No Anthropic credits are authorized for this phase.
- [ ] Confirm/set the ElevenLabs personal API-key credit quota in its dashboard; API-key credit coverage is not established by engine readback. Keep account overages disabled.
- [ ] Deploy this integration and configure VPS credentials/engine ID without committing secrets. Existing VPS remains on the prior fixture build until updated.
- [ ] Run bounded live OpenRouter refund/guardrail cases, then live ElevenLabs microphone, playback, interruption and shared-session acceptance.
- [ ] Loom remains explicitly on hold.

## November 30: bounded live OpenRouter acceptance

- [x] Ran the approved $0.50-capped isolated live test: 11 scenarios, 19 turns, 39 model requests; $0.095386 conservative estimated usage. Saved live-AI and voice flags remain false; VPS unchanged.
- [x] Recorded actual retrieval, model tool choices, backend interventions and usage; zero unauthorized refunds.
- [ ] Functional acceptance FAILED: identity argument substitution blocked refunds; policy relevance had a false rejection and incomplete coverage. No completed refund in this run. See [acceptance report](openrouter-acceptance.md).
- [ ] Diagnose credential substitution, correct relevance/coverage defects, and obtain approval before another paid acceptance run.

## November 30: acceptance corrections (offline)

- [x] Corrected duplicate-versus-original relevance false rejection; added full-category and annual-review coverage checks.
- [x] Expanded actual vector retrieval for comparisons; verified all three synthetic policy categories are returned.
- [x] Added constrained credential choices and explicit safe placeholder binding, plus current-state response schema constraints. Unsupported model claims remain rejected.
- [x] Offline action regressions prove explicit approval is required, pending cancellation creates a handoff, and stale/repeated confirmations issue no extra refund.
- [x] Complete backend regression suite: 131 passed. No frontend code changed; no additional paid calls.
- [ ] Upstream placeholder origin remains unproven; live effectiveness remains untested. Do not mark live acceptance passed. Obtain a new cap before another paid run.

## November 30: correction review and evidence replay

- [x] Traced synthetic credentials through storage, conversion, real SDK serialization and parsed reconstructed response offline. Adapter matches original audit hash; original report hash verified unchanged.
- [ ] Exact live credential substitution point remains unknown because original raw HTTP capture is absent. Do not attribute it to the provider or model without evidence.
- [x] Replaced keyword-only answer coverage with complete source-clause facts; exact H3 passes, incomplete H4/H9 remain rejected, complete positive answers pass with provenance.
- [x] Full backend suite: 142 passed. Fixture authorized $29 refund, cancellation, ownership, idempotency and spending guards verified offline.
- [x] Prepared 10-scenario/18-turn targeted live retest with fresh wording and required wire capture; estimated $0.10-$0.25, proposed cap $0.25. Not executed.
- [ ] Functional live acceptance remains FAILED. Stop for review; separate approval required before paid retest. No deployment or voice activation. See [correction review](acceptance-correction-review.md).

## November 30: app completion release

- [x] Added real redacted model-request prompts and correlated SDK-returned text/tool arguments to the existing observability drawer. No trace is fabricated in fixture mode. Backend-confirmed actions remain separate from unverified model output.
- [x] Release verification: 145 backend tests passed; 19 browser tests passed and one live-provider test skipped; TypeScript and production build passed. Browser batch used isolated fixture-only session/chat limits of 100 after the normal limit correctly returned HTTP 429; the affected routing test also passed separately at normal limits. Production limits unchanged. No lint script exists; existing bundle-size warning remains. Temporary test server stopped; no paid calls, deployment or live audio.
- [x] Fixed the unawaited ElevenLabs browser startup promise so connection rejection reaches the existing recovery UI. This is an implementation correction, not live audio acceptance.
- [ ] Live reasoning acceptance still requires an approved bounded retest; the prior run failed. Source-fact/identity corrections have offline proof only. Exact upstream credential substitution origin remains unproven.
- [ ] Verify ElevenLabs key quota/credits and authorize live microphone, playback, transcript, waveform, interruption and chat/voice continuity acceptance. Do not activate voice automatically.
- [ ] User applies the pinned release update to the existing `/swtchbrd` deployment. Preserve `.env`, data volume, localhost port 8017 and all other projects. No deployment performed by this work.
- [ ] User handles Loom: the supplied brief requires 3–5 minutes, screen + webcam, demonstrating live chat/voice interruption, tools, RAG and guardrails. Do not claim those live flows have passed.

The brief now explicitly supplies these deliverables; do not keep treating them as unspecified. The user states November 30 is the final day. No additional model runs, provider changes, voice activation or submission are authorized by this release.

## November 30: public-facing frontend refinement

- [x] Increased spacing in the header, progress rail, messages, workflow rows, refund cards, composer, dialogs and observability. Preserved the existing design and backend behavior.
- [x] Removed repeated voice-unavailable banners and provider/cost jargon from the main workspace. Chat is labeled when voice is disabled; the microphone remains disabled with an accurate explanation. Guided mode explicitly identifies scripted responses and simulated payments.
- [x] Simplified supporting copy and ready-state instructions. No voice activation, provider configuration change or deployment.
- [x] TypeScript and production build passed; existing bundle-size warning remains. Desktop active conversation and desktop/mobile onboarding screenshots inspected. Browser regression results: 18 passed and one live-provider test skipped on the first run; one obsolete-copy assertion was corrected and its full refund/recovery test passed separately. All 19 offline browser cases passed across those runs. Temporary test server stopped.

## November 30: guided next steps and readable panels

- [x] Sessions explains the current conversation, resumes the same session, and separates account/scenario selection from technical session references.
- [x] Knowledge explains why passages appear, shows readable policy text and full-source links, and collapses identifiers/similarity metadata under source details. Empty state explains how to retrieve policies.
- [x] Start, verification, approval and receipt controls receive a finite two-cycle nudge when they appear; disabled controls and reduced-motion preferences suppress animation. No timers advance application state or authorize actions.
- [x] TypeScript and production build passed. No backend/provider changes, paid calls, deployment or voice activation.

- [x] Nine focused browser cases passed across the main run and a synchronization-corrected rerun; checked policy source retrieval, existing-session resume, reduced motion, refund authorization, recovery and responsive layouts. Sessions and Knowledge screenshots inspected. Temporary local server stopped.

## November 30: compact chat and voice controls

- [x] Composer replaces the waveform within one adaptive control surface; desktop no longer stacks chat over a separate voice bar. Keyboard/microphone controls remain accessible and session behavior is unchanged.
- [x] Build and four focused offline browser cases passed; desktop screenshot inspected and control height measured at 101px. Temporary server stopped. No paid calls, voice activation or deployment.
