# Setup and operations

[README](../README.md) · [Technical architecture](architecture.md)

## Local guided mode

Requires Python 3.12 and Node.js 24. From the repository directory in PowerShell:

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

Open [localhost:8017](http://localhost:8017). The model-download command needs internet access. The default guided mode does not require a paid API key; inference and voice are disabled by default. Existing environment settings can override those defaults.

No `.env` is required for defaults. If you create one from [.env.example](../.env.example), do not overwrite an existing file. Keep `ENABLE_LIVE_AI=false` and `ENABLE_VOICE=false` for offline/guided verification. Environment variables can override the file. Never commit credentials.

For frontend development, run `npm run dev` inside `frontend` with the backend running on port 8017. For a local container build:

```bash
docker compose -p swtchbrd up -d --build --wait --wait-timeout 300
```

Docker base images are pinned by digest; runtime Python versions are locked in [requirements-linux.lock.txt](../requirements-linux.lock.txt). The Windows development lock remains separate. Python wheel hashes are not pinned.

The application is bound to localhost port 8017. The initial embedding setup can require a download. Configuration and resource limits are defined in [compose.yaml](../compose.yaml), not in a separate database container.

## Configuration reference

| Settings | Purpose |
| --- | --- |
| `ENABLE_LIVE_AI`, `LLM_PROVIDER` | Paid reasoning opt-in; configured provider is `openrouter`. |
| `OPENROUTER_API_KEY`, `OPENROUTER_MODEL` | OpenRouter credential and pinned `anthropic/claude-haiku-4.5` model. No direct Anthropic credential is needed for this route. |
| `ENABLE_VOICE`, `ELEVENLABS_API_KEY`, `ELEVENLABS_ENGINE_ID` | Voice opt-in, credential and Speech Engine resource ID. An API key ID is not a Speech Engine ID. |
| `PUBLIC_URL`, `SECURE_COOKIE`, `DEMO_ACCESS_CODE` | Public origin, HTTPS cookie protection and optional evaluator access gate. Configure access controls before enabling public paid usage. |
| `QDRANT_URL`, `QDRANT_API_KEY` | Optional external Qdrant; blank URL uses embedded persistent storage. |
| `EMBEDDING_MODEL_PATH`, `SUPPORT_DOCS_DIR`, `RAG_THRESHOLD` | Local embedding location, policy directory and similarity threshold. |
| `DAILY_BUDGET_USD`, `SESSION_BUDGET_USD`, `RUN_BUDGET_USD` | Transactional spending limits; run cap is optional and spans dates in the selected data directory. |
| `INPUT_USD_PER_MILLION`, `OUTPUT_USD_PER_MILLION`, `VOICE_USD_PER_MINUTE` | Configured estimate rates, not current pricing guarantees. |
| `VOICE_MAX_SECONDS`, `VOICE_DAILY_LIMIT`, `VOICE_CONCURRENCY_LIMIT` | Session and engine bounds; conversation counts are not monetary caps. |
| `EVENT_STREAM_LIMIT`, `EVENT_STREAMS_PER_OWNER` | Active SSE connections per worker (256 total, 4 per owned browser by default); disconnects release slots. |
| `RATE_*`, `MAX_TURNS`, `DATA_DIR` | Request limits, session-turn bound and persistent storage location. |

Exact defaults and validation ranges: [config.py](../backend/config.py). Retained direct Anthropic/Ollama settings support historical paths; they are not the preferred setup.

## Policy maintenance

```powershell
.\.venv\Scripts\python.exe -m scripts.ingest_documents --check
```

This validates metadata and previews chunks without provider calls. To reindex, stop the backend first, then run the same command without `--check`. Embedded Qdrant has one process owner. Startup also synchronizes the corpus. Review source-clause coverage mappings when changing policy text; documents do not change Python action authorization rules. Sources: [ingestion command](../scripts/ingest_documents.py), [chunker](../backend/documents.py), [relevance checks](../backend/policy_relevance.py).

## Verification commands

These commands are instructions, not a claim that they were run during this documentation change.

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm run build
npx playwright install chromium
npx playwright test
```

Browser tests need a running guided-mode backend, default `http://127.0.0.1:8017`; `TEST_BASE_URL` overrides it. Keep voice and live inference disabled. Some backend retrieval tests skip if the downloaded embedding model is absent. The optional Ollama browser case is skipped by default and is historical coverage. A dense browser batch may hit normal session limits; use a dedicated test configuration rather than increasing production limits.

## Voice readiness

The offline commands `python -m scripts.check_readiness` and `python -m scripts.setup_voice --dry-run --public-url https://swtchbrd.moop.fyi` inspect configuration or preview provisioning without provider calls. Actual provisioning and live tests require separate approval.

Live voice requires valid credentials, an authenticated Speech Engine resource, a reachable HTTPS/WebSocket backend, microphone permission, and applicable account credits. Engine limits and application reservations are separate from the API-key credit quota. Verify account entitlement/quota in ElevenLabs; do not infer it from a stored engine ID. No configuration example here enables voice automatically.

## Existing VPS deployment

The application directory is `/swtchbrd`, Compose project is `swtchbrd`, and public origin is `https://swtchbrd.moop.fyi/`. The application listens on `127.0.0.1:8017` behind its own Nginx subdomain configuration. Other hosted projects and the parent domain must remain unchanged.

Updates use a pinned GitHub source archive in the existing directory, followed by a rebuild of the existing Compose project. This deployment does not require cloning a second repository or starting a second stack. Preserve the existing `.env` and `app-data` volume. Do not run `docker compose down -v` or overwrite `.env` during an update.

A source push does not update the VPS. After an authorized update, confirm container health and the public page before reporting the deployed revision as verified. Public paid inference and voice activation are separate configuration decisions; an archive update preserves existing settings.

The prototype uses one worker and persistent local storage. Backups, current host capacity and longer-term operational stability require their own verification; no such guarantee follows from a passing build.
