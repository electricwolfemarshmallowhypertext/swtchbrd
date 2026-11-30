# swtchbrd

Voice. Chat. Action. One continuous conversation.

A subscription billing support demo with one FastAPI orchestrator, React/TypeScript chat, ElevenLabs Speech Engine voice, SQLite state, and Qdrant policy retrieval. Refunds and escalation tickets are simulated. No OpenAI dependency or API key is required.

## Run locally

Requires Python 3.12 and Node 24. From this directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m scripts.download_model
Set-Location frontend
npm ci
npm run build
Set-Location ..
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8017
```

Open [localhost:8017](http://localhost:8017). No `.env` is required for the local fixture demo. With `ENABLE_LIVE_AI=false`, responses come from an explicitly labeled deterministic fixture driver. Qdrant still performs actual vector retrieval with the downloaded BGE embeddings. Fixture mode is not an LLM. Voice stays disabled until ElevenLabs is configured; it never substitutes browser speech synthesis.

For frontend development, run `npm run dev` inside `frontend` while the backend is running. Vite proxies `/api` to FastAPI. For Docker, run `docker compose up --build -d`; the first start downloads embeddings and may take several minutes. SQLite, embeddings, and embedded Qdrant persist in the `app-data` volume. The Docker configuration binds port 8017 to localhost. Run one backend worker: embedded Qdrant and per-session turn serialization are intentionally scoped to one process.

## Guided demo

The welcome screen explains the simulated scenario and leads with one refund-demo action. Observability starts collapsed; open **Inspect the workflow** or **Observability** for recorded tool events, latency and guardrails. The Live Signal explains the request stages. Unconfigured voice is labeled **Voice demo unavailable**. No refund executes without explicit confirmation; no mock tool sequence is fabricated by the frontend.

## Demo accounts

| Customer | Demo email | Demo PIN | Case |
| --- | --- | --- | --- |
| Maya Chen | maya@example.com | 4242 | $29 duplicate charge, 2 days old; eligible |
| Jordan Ellis | jordan@example.com | 1818 | $12 monthly charge, 45 days old; denied |
| Alex Morgan | alex@example.com | 9090 | $199 annual contract charge; human review |

Click **Try the refund demo** to create Maya's session and send the duplicate-charge inquiry through the normal chat endpoint. When verification is requested, click **Send demo verification**, or enter the displayed synthetic email and PIN. **Ask your own question** starts manual chat instead. The timeline shows identity verification, vector policy retrieval, and eligibility checking. Type `confirm refund` or use the confirmation button to execute the simulated refund. Each session owns isolated synthetic transactions so evaluators can repeat the scenario.

The recovery controls can fail a policy lookup or lose a refund acknowledgement after the SQLite commit. Retrying a committed refund returns the existing receipt. The unique `(session_id, transaction_id)` key prevents a second refund. Session ownership is protected by an HttpOnly cookie; another browser cannot read or mutate a session by knowing its ID.

## OpenRouter reasoning (current integration)

The selected route is **Haiku 4.5 through OpenRouter**, model `anthropic/claude-haiku-4.5`. Add `OPENROUTER_API_KEY` to the ignored `.env`; keep `ENABLE_LIVE_AI=false` until bounded live acceptance is approved. Use OpenRouter credits without connecting an Anthropic BYOK key. The app never sends its separate Anthropic credential to OpenRouter and does not fall back to direct Anthropic.

The existing Anthropic-compatible tool protocol and backend response validation are retained. Requests use `https://openrouter.ai/api/v1/messages`, explicit bearer authentication, zero SDK retries, a 30-second timeout, 600 output tokens, required parameter support, no provider fallbacks, and configured price ceilings (currently $1/M input, $5/M output). Daily/session/run reservations remain shared with voice; failures and cancellation retain reservations. Usage and estimates are labeled `openrouter`. Cache-token accounting uses conservative input/cache-write ceilings; estimates are not provider invoices. No OpenRouter inference has yet been performed.

References: [OpenRouter Anthropic-compatible base URL](https://openrouter.ai/docs/quickstart), [provider routing and price ceilings](https://openrouter.ai/docs/guides/routing/provider-selection), [Haiku model](https://openrouter.ai/anthropic/claude-haiku-4.5).

## Model prompt traces

The observability drawer includes recorded OpenRouter/Anthropic request prompts and correlated SDK-returned text/tool arguments. Trace copies redact email addresses, four-digit values, credential fields and configured provider keys; actual provider payloads are unchanged. Requests appear only when a model call is attempted after its spending reservation. Fixture mode correctly reports no model requests. Returned model output is labeled unverified and is distinct from backend-confirmed actions. Thinking blocks and authentication headers are not included. These are application/SDK boundary records, not raw HTTP captures.

## Speech Engine provisioning

`python -m scripts.setup_voice --dry-run --public-url https://swtchbrd.moop.fyi` previews without provider access. Authorized provisioning uses `--save-id` to save the engine ID in the local ignored `.env` without enabling voice. An existing saved engine ID is updated rather than recreated. Provisioning disables retries and verifies the resulting configuration by reading it back. If a creation request times out before returning an ID, inspect the account before retrying to avoid creating a duplicate.

Provider-side limits: authenticated engine with session grants, maximum 180 seconds, at most 20 conversations/day and two concurrent conversations, bursting off, recording off. The backend rejects token issuance if authentication, grants or these limits are absent or exceed its configuration. The API-key credit quota is a separate dashboard control; an engine conversation limit is not a monetary cap. Credit applicability and live audio acceptance still require verification.

## Historical local-model evaluation (not the selected provider)

Haiku 4.5 through OpenRouter is the preferred reasoning route; `.env.example` selects OpenRouter with paid inference disabled. Ollama/Qwen and Mistral failed reasoning acceptance. The following configuration is retained for reproducing historical local-model evidence only; do not use it for the current demo:

```dotenv
ENABLE_LIVE_AI=true
LLM_PROVIDER=ollama
OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3.5:4b
ENABLE_VOICE=false
```

The app does not download models or fall back to a paid provider. A missing model or unavailable Ollama server produces a failed response and preserves committed actions. Only local HTTP endpoints are accepted; Docker can use `http://host.docker.internal:11434`. `OLLAMA_TIMEOUT_SECONDS` bounds each model round; `OLLAMA_NUM_CTX` bounds context. The configured model must support tool calling and `think=false`; changing it requires rerunning acceptance.

The model chooses among tools permitted by the current identity, evidence and authorization state. FastAPI executes them and enforces refund policy. Direct human requests and pending-refund withdrawal are backend-routed controls. `cancel_refund` clears a proposal atomically, preserves committed refunds and records Cancelled; stale approval cannot recreate it. Approval requires `confirm refund` (case-insensitive, optional final period or exclamation mark), with no added amount or instructions. Approval requests, eligibility outcomes and refund results use backend-authored text. Receipt-only follow-ups receive the recorded receipt without tools.

Model candidate text from both providers is buffered and never published directly. A separate schema-constrained response call validates state, verification, pending approval, amounts and receipts against actual records. Policy answers use exact quotations from retrieved chunks. Tool events and backend-confirmed verification/retrieval progress stream live, but final answer text waits for validation; this is not raw token-by-token answer streaming. Rejected candidates and tool decisions remain explicit diagnostics, not successful reasoning. The extra call adds measured latency. Exact quotation provenance is checked separately from conservative synthetic-corpus topic/window coverage. Failed coverage withholds the answer and records a human-review ticket. These checks do not establish universal relevance or reliable task selection. Private model thinking is never sent to the conversation or trace. Actual Ollama token counts and model/turn latency are recorded. Local inference has no per-token API charge; displayed $0 API cost excludes hardware and electricity.

Run the installed model against actual local BGE/Qdrant and isolated synthetic billing records:

```powershell
.\.venv\Scripts\python.exe -m scripts.validate_ollama
```

This checks authorization, refund, receipt continuity, denial, escalation, retrieval failure, post-commit recovery and text interruption within the constrained local integration. It writes a report under `data/validation/ollama-*/report.json`. It does not call Anthropic or ElevenLabs. Fixture tests and these constrained model checks are separate evidence. The [baseline audit](docs/ollama-reasoning-audit.md) and [corrected reruns](docs/ollama-corrections.md) **failed reasoning acceptance**. Qwen improved from 15 to 3 failed functional turns out of 39, but still made 16 rejected decisions. An installed Mistral 24B benchmark failed 19/39; neither local model was accepted. Backend authorization held. Functional recovery is not proof of autonomous reasoning. Real-time audio remains unverified.

To collect the broader audit evidence, run `python -m scripts.audit_ollama_reasoning`; use `--supplemental` for the separately labeled valid-setup probes and replays. The collector records actual model choices, backend results and failed checks without stopping at the first failed case. Collection finishing is not an acceptance pass. Keep these prompts as regressions after fixes and use a fresh held-out set for subsequent reasoning acceptance. `--case-file scripts/reasoning_holdout_v2.json` runs the recorded extra cohort; it is now regression evidence, not fresh unseen wording. `--model NAME` benchmarks an already-installed local model without changing application configuration. The corrected report fields named `model_public_text` and `public_text` contain unpublished model candidates; `output` is the actual user-facing response.

## Claude comparison and ElevenLabs setup

The authorized [Claude Haiku 4.5 benchmark](docs/anthropic-reasoning-audit.md) completed the same 18 scenarios and five probes: **38/39 turns passed**, zero tool/schema rejections and zero unauthorized refunds. Estimated API usage was **$0.190970**, or **$0.200990** including the retained SDK-failure reservation, under the **$2** cap. The conflicting-date case still skipped the required denial/escalation action. This is better audit performance, not full reasoning acceptance. A subsequent backend completion guard now escalates a verified current policy review that ends in generic clarification; an exact offline replay of the failing Claude decisions passes with real retrieval. This recovery is logged as a model omission plus backend intervention, not a new model acceptance result. No extra paid calls were made for that correction.

`python -m scripts.audit_anthropic_reasoning` uses one persistent ledger in `data/validation/anthropic-benchmark`, with a $2 lifetime run cap in addition to daily/session checks. It refuses to overwrite an existing report. Failed calls retain reservations; no provider retries occur. Do not delete the ledger to bypass the authorized cap. No paid application server was enabled by this benchmark.

For application use, explicitly set `LLM_PROVIDER=anthropic`, `ENABLE_LIVE_AI=true`, and `ANTHROPIC_API_KEY`. Missing credentials fail startup instead of selecting a different provider. The benchmark leaves the saved application selection unchanged. Configure an appropriate spending boundary before enabling ongoing paid application use; optional `RUN_BUDGET_USD` caps all recorded use across dates in the selected data directory. Set `ENABLE_VOICE=true` only when configuring ElevenLabs. Both opt-in flags are false in `.env.example`, including when keys are inherited from the host environment. Never commit `.env` or overwrite existing local settings when adding keys. The configured Claude model and cost rates are independent settings; update both when selecting another model. A chat subscription is not automatically API credit.

The gitignored `.env` is prepared with empty `ELEVENLABS_API_KEY` and `ELEVENLABS_ENGINE_ID` slots. Add secrets locally; do not paste them into chat. `python -m scripts.check_readiness` and `python -m scripts.setup_voice --dry-run` are offline and make no provider calls. Adding a key does not enable voice or authorize execution. [Final acceptance readiness](docs/final-acceptance-readiness.md) records the remaining VPS, account, HTTPS and live-test prerequisites.

For ElevenLabs:

1. Confirm your ElevenLabs plan's Speech Engine entitlement and usable credits in the dashboard. This app cannot infer account credit coverage. Public API pricing listed Speech Engine at $0.08/minute when checked on November 24, 2026; your plan may differ.
2. Expose the backend at an HTTPS hostname with WebSocket support. Set `PUBLIC_URL` to that origin, `SECURE_COOKIE=true`, and a `DEMO_ACCESS_CODE` before exposing paid calls publicly.
3. Set `ELEVENLABS_API_KEY`, then run `.\.venv\Scripts\python.exe -m scripts.setup_voice`. This creates an authenticated Speech Engine resource; if an engine ID is already set, it updates that resource.
4. Copy the returned engine ID into `ELEVENLABS_ENGINE_ID` in `.env` and restart FastAPI.
5. Start a chat session, then click **Switch to voice** and grant microphone permission. Real voice requires a reachable `/ws/elevenlabs` endpoint; localhost alone is insufficient for ElevenLabs' incoming connection.

Speech Engine handles STT, TTS, WebRTC audio, turn-taking, and interruption. FastAPI verifies the provider JWT and a short-lived session grant forwarded in a secret dynamic header. The voice transcript invokes exactly the same orchestrator as chat. Vendor conversation history is not imported as authoritative state. SQLite holds identity, pending actions, messages, receipts, and tickets. Interruption cancels the active stream and records partial output; a committed refund remains committed. Generated voice text is not proof that the customer heard every word.

The app reserves an entire capped voice session before issuing a token. Voice usage in the drawer is a conservative reservation, not an actual provider invoice or credit balance. Claude events use returned token counts and configured price estimates. Incomplete calls retain their reservation. Daily and per-session reservations are enforced transactionally. The Speech Engine itself must require authentication and cap duration at `VOICE_MAX_SECONDS`; token issuance rejects incompatible settings. Configure provider account limits as an additional account-wide control.

## Architecture

```mermaid
flowchart LR
  Chat[React chat] -->|streaming HTTP| API[FastAPI orchestrator]
  Browser[React microphone] <-->|WebRTC| Eleven[ElevenLabs Speech Engine]
  Eleven <-->|authenticated WebSocket / text stream| API
  API <--> Ollama[Local Ollama / Qwen]
  API <-. explicit alternative .-> Claude[Claude Haiku]
  API <--> Qdrant[Qdrant + local BGE embeddings]
  API <--> DB[SQLite: sessions, messages, events, actions]
  API --> Rules[Code-enforced mock refund policy]
  Rules --> DB
```

`backend/actions.py` owns identity checks and policy enforcement. The model can select tools but cannot supply a refund amount, override eligibility, or bypass confirmation. Both providers now use the same validated outcome path; Claude uses native tool-use/result IDs and a forced schema tool for final response selection. SDK 2.x requests pin API version `2023-06-01` to retain Haiku 4.5 temperature-0 support. Raw answer prose remains buffered until validation. Retrieval scores are cosine similarities, not calibrated probabilities. Below-threshold retrieval withholds the answer and creates a structured ticket. Retrieval reads clearly labeled, versioned synthetic Markdown documents in `knowledge/policies`; Python policy rules in `backend/fixtures.py` remain authoritative for action eligibility. Qdrant can run embedded locally or use `QDRANT_URL` and `QDRANT_API_KEY` for an existing cluster. The embedding model runs locally in both configurations.

`backend/orchestrator.py` serializes chat and voice turns per session, limits iterations/context/turns, persists request IDs, and emits traces. `backend/voice.py` uses the official Speech Engine SDK for protocol lifecycle and interruption handling. The React activity panel receives persisted events over SSE; reconnecting replays the event log.

## Synthetic support document ingestion

The corpus contains three documents derived from the existing duplicate-charge, monthly-refund and annual-contract rules. They produce seven section chunks. They are assessment fixtures, not real company policies. No API key or hosted service is needed.

```powershell
# Validate metadata and preview chunk counts; safe while the server is running.
.\.venv\Scripts\python.exe -m scripts.ingest_documents --check
# Stop the local backend before indexing: embedded Qdrant has one process owner.
.\.venv\Scripts\python.exe -m scripts.ingest_documents
```

Startup also synchronizes the index. Restart after editing sources. For a different directory, set `SUPPORT_DOCS_DIR` for both ingestion and the server; `--source-dir PATH` overrides it for a single ingestion command. Use a dedicated corpus/collection and perform indexing offline; concurrent reindexing across processes is not supported.

Each UTF-8 Markdown file starts with `+++`-delimited TOML metadata: `document_id`, `policy_id`, `title`, `version` (a string), and `synthetic = true`. Document IDs must be unique lowercase slugs. Policy IDs must match existing code-enforced policies; documents cannot introduce new action permissions. Empty corpora, missing/invalid metadata, empty body text and sources escaping the configured directory are rejected before index changes. The command reports the offending file and exits nonzero.

The section-aware chunker preserves Markdown heading context. Body chunks contain at most 900 characters, split at whitespace; long sections overlap by up to 120 characters, while separate sections do not overlap. An overlong individual token is rejected. These are character bounds, not token counts. Chunk IDs incorporate source identity, normalized UTF-8 content hash, character offsets and chunker settings. Payloads retain document/version/policy IDs, source-relative path, heading, exact text and one-based source lines. Title and heading accompany the passage for embedding.

The dedicated `swtchbrd_policy_chunks_v1` collection uses the existing BGE model. Repeated ingestion skips unchanged vectors. Updated files generate replacement chunks; removed files and old versions have their stale chunks deleted after successful upsert. Validation and embedding finish before index mutation. Upsert and stale deletion are separate operations: if a write fails partway, rerun ingestion before restarting the server. The old `swtchbrd_policies_v1` collection is retained but no longer queried.

Retrieval preserves each policy `id` for existing eligibility checks and adds chunk/source metadata. Knowledge details show the passage, version, chunk ID, source lines, and a link to the indexed synthetic document at `/api/knowledge/{document_id}?content_hash=...`. Source responses are plain text and only serve versions loaded in the current index. Old session evidence remains visible, but a source link returns 404 after its version is replaced. Observability tool results include the same provenance. This route exposes only the synthetic support corpus, not arbitrary filesystem paths.

## Request limits and deployment readiness

Session creation, chat and voice-token routes have per-client-IP sliding-window limits (defaults 10/30/5 requests per 60 seconds). `RATE_MAX_KEYS=10000` bounds active tracking; exhausted clients receive 429 with `Retry-After`, and a full table fails closed with 503. Limits aggregate across a client's sessions. They are process-local and require the existing single-worker deployment. Configure proxy trust narrowly; arbitrary forwarded headers must not become client identity. Upstream provider retries are disabled; failed reservations remain charged against the application cap.

The [readiness report](docs/final-acceptance-readiness.md) includes the offline Linux-container resource sample, read-only VPS inventory command, bounded-deployment requirements and live voice test matrix. No VPS capacity or public deployment has been verified. Haiku is the preferred future acceptance provider; saved settings remain unchanged and fresh provider tests require approval.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm run build
npx playwright test
```

Browser tests require the backend at `http://127.0.0.1:8017` in fixture mode. Install Chromium with `npx playwright install chromium` once. The backend tests exercise identity and transaction ownership, policy denial, confirmation, duplicate prevention, concurrency, failure recovery, interruption, state persistence, budget reservations, cookie isolation, and the real ElevenLabs SDK wire protocol with a locally signed test JWT. Protocol tests do not establish live audio acceptance.

If `.env` enables Ollama, start the fixture-test backend with `$env:ENABLE_LIVE_AI='false'` in its shell. The local-model browser test is opt-in and skipped by the default suite. With the backend running Ollama, run `$env:SWTCHBRD_TEST_OLLAMA='1'; npx playwright test tests/ollama.spec.ts` from `frontend`. It checks actual model-driven tools, vague versus explicit authorization, the recorded receipt, follow-up continuity, provider usage and local cost labeling. It saves `data/validation/ollama-active.png`.

`backend/tests/test_documents.py` covers chunk boundaries/overlap/provenance, invalid metadata, unchanged indexing, source changes/deletions, embedding-failure preservation and source endpoints. Its integration cases use real local BGE embeddings and Qdrant for supported/unsupported questions and authorized/denied/escalated actions. Those two integration cases explicitly skip if the downloaded model is absent; run `python -m scripts.download_model` before acceptance testing. No provider calls are used.

See [the local demo walkthrough](docs/demo.md), [implementation history](docs/requirements.md), and [requirements source audit](docs/official-requirements-verification.md). The existing public fixture deployment is https://swtchbrd.moop.fyi/; a November 30 read-only health check returned 200 with voice unconfigured. This does not establish deployment stability or live acceptance. The latest OpenRouter run failed functional acceptance; its $0.095386 usage matched the provider ledger. The current release passes 145 backend regressions, 19 browser tests (one live-provider test skipped), TypeScript and the production build; the corrections remain untested live. Real audio, interruption timing and a recorded walkthrough remain outstanding. The complete brief was supplied by the user; the user handles the required Loom recording. Exact submission destination and deadline timezone remain unspecified.

## Sources and implementation notes

- [ElevenLabs Speech Engine overview](https://elevenlabs.io/docs/overview/capabilities/speech-engine/)
- [Python Speech Engine SDK](https://elevenlabs.io/docs/eleven-api/resources/libraries/speech-engine/python-sdk-reference)
- [Speech Engine creation API](https://elevenlabs.io/docs/api-reference/speech-engine/create)
- [ElevenLabs API pricing](https://elevenlabs.io/pricing/api)
- [Claude Haiku 4.5 specifications and pricing](https://platform.claude.com/docs/en/models/haiku-4-5/overview)
- [Ollama streaming tool calls](https://docs.ollama.com/capabilities/tool-calling)
- [Ollama chat protocol and usage fields](https://docs.ollama.com/api/chat)

Windows Application Control blocked gRPC 1.85.4 in the initial environment. The project pins compatible gRPC 1.78.0, which loaded successfully. The model download helper uses the official Qdrant Hugging Face repository at a resolved revision and checks the large-file SHA-256; this avoids a Hub streaming connection issue observed locally. The application does not disable OS security controls.
