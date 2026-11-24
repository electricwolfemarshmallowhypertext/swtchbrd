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

Open [localhost:8017](http://localhost:8017). No `.env` is required for the local fixture demo. Without an Anthropic key, responses come from an explicitly labeled deterministic fixture driver. Qdrant still performs actual vector retrieval with the downloaded BGE embeddings. Fixture mode is not an LLM. Voice stays disabled until ElevenLabs is configured; it never substitutes browser speech synthesis.

For frontend development, run `npm run dev` inside `frontend` while the backend is running. Vite proxies `/api` to FastAPI. For Docker, run `docker compose up --build -d`; the first start downloads embeddings and may take several minutes. SQLite, embeddings, and embedded Qdrant persist in the `app-data` volume. The Docker configuration binds port 8017 to localhost. Run one backend worker: embedded Qdrant and per-session turn serialization are intentionally scoped to one process.

## Demo accounts

| Customer | Demo email | Demo PIN | Case |
| --- | --- | --- | --- |
| Maya Chen | maya@example.com | 4242 | $29 duplicate charge, 2 days old; eligible |
| Jordan Ellis | jordan@example.com | 1818 | $12 monthly charge, 45 days old; denied |
| Alex Morgan | alex@example.com | 9090 | $199 annual contract charge; human review |

Start a session, send `I was charged twice. Can I get a refund?`, then provide Maya's email and PIN. The timeline shows identity verification, vector policy retrieval, and eligibility checking. Type `confirm refund` or use the confirmation button to execute the simulated refund. Each session owns isolated synthetic transactions so evaluators can repeat the scenario.

The recovery controls can fail a policy lookup or lose a refund acknowledgement after the SQLite commit. Retrying a committed refund returns the existing receipt. The unique `(session_id, transaction_id)` key prevents a second refund. Session ownership is protected by an HttpOnly cookie; another browser cannot read or mutate a session by knowing its ID.

## Enable Claude and ElevenLabs later

Copy `.env.example` to `.env` locally and add your keys. Set `ENABLE_LIVE_AI=true` when you want Claude, and `ENABLE_VOICE=true` when you want ElevenLabs. Both are false by default, including when keys are inherited from the host environment. Never commit `.env`. The default Claude model is the active legacy Haiku 4.5 snapshot; its model ID and cost rates are configurable. If you select another model, update the cost rates too. These are direct provider integrations; a chat subscription is not automatically API credit.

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
  API <--> Claude[Claude Haiku]
  API <--> Qdrant[Qdrant + local BGE embeddings]
  API <--> DB[SQLite: sessions, messages, events, actions]
  API --> Rules[Code-enforced mock refund policy]
  Rules --> DB
```

`backend/actions.py` owns identity checks and policy enforcement. The model can select tools but cannot supply a refund amount, override eligibility, or bypass confirmation. Retrieval scores are cosine similarities, not calibrated probabilities. Below-threshold retrieval withholds the answer and creates a structured ticket. All policies are versioned, synthetic fixtures in `backend/fixtures.py`. Qdrant can run embedded locally or use `QDRANT_URL` and `QDRANT_API_KEY` for an existing cluster. The embedding model runs locally in both configurations.

`backend/orchestrator.py` serializes chat and voice turns per session, limits iterations/context/turns, persists request IDs, and emits traces. `backend/voice.py` uses the official Speech Engine SDK for protocol lifecycle and interruption handling. The React activity panel receives persisted events over SSE; reconnecting replays the event log.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm run build
npx playwright test
```

Browser tests require the backend at `http://127.0.0.1:8017` in fixture mode. Install Chromium with `npx playwright install chromium` once. The backend tests exercise identity and transaction ownership, policy denial, confirmation, duplicate prevention, concurrency, failure recovery, interruption, state persistence, budget reservations, cookie isolation, and the real ElevenLabs SDK wire protocol with a locally signed test JWT. Protocol tests do not establish live audio acceptance.

See [the demo walkthrough](docs/demo.md) and [the implementation checklist](docs/requirements.md). Live provider speech quality, microphone interruption latency, actual credit deductions, public deployment, and a recorded walkthrough remain unverified until the user enables credentials and hosting. The current requested deliverable is the local demo.

## Sources and implementation notes

- [ElevenLabs Speech Engine overview](https://elevenlabs.io/docs/overview/capabilities/speech-engine/)
- [Python Speech Engine SDK](https://elevenlabs.io/docs/eleven-api/resources/libraries/speech-engine/python-sdk-reference)
- [Speech Engine creation API](https://elevenlabs.io/docs/api-reference/speech-engine/create)
- [ElevenLabs API pricing](https://elevenlabs.io/pricing/api)
- [Claude Haiku 4.5 specifications and pricing](https://platform.claude.com/docs/en/models/haiku-4-5/overview)

Windows Application Control blocked gRPC 1.85.4 in the initial environment. The project pins compatible gRPC 1.78.0, which loaded successfully. The model download helper uses the official Qdrant Hugging Face repository at a resolved revision and checks the large-file SHA-256; this avoids a Hub streaming connection issue observed locally. The application does not disable OS security controls.
