# swtchbrd

[Technical architecture](docs/architecture.md) Â· [Setup and operations](docs/operations.md) Â· [Open the demo](https://swtchbrd.moop.fyi/)

Voice. Chat. Action.

swtchbrd is a customer-support prototype for subscription billing. It brings a customer request, account checks, policy evidence, and an approved action into one conversation. The interface shows what is happening and keeps a record of the result.

All customer accounts, refunds, and escalation tickets are simulated. No real payments are processed.

## Try the refund demo

1. Open [swtchbrd.moop.fyi](https://swtchbrd.moop.fyi/) and select **Try the refund demo**.
2. Follow Maya Chen's duplicate-charge inquiry. When asked, select **Send demo verification** to use the displayed sample credentials.
3. Review the policy checks. Select **Confirm refund** to authorize the simulated action.
4. Inspect the receipt, then ask a follow-up in the same conversation.

Use **Ask your own question** for manual chat. Open **Observability** to inspect recorded steps, policy checks, timing, and available usage data. The account menu offers additional sample cases, including an expired refund window and an annual contract requiring review.

The request indicator distinguishes listening, thinking, acting, and a confirmed resolution. Failed, cancelled, and escalated requests remain separate outcomes.

## Current capabilities and verification

| Area | Current status |
| --- | --- |
| Guided chat | Scripted demonstration using actual backend actions and vector policy retrieval. It is labeled as a guided demo. |
| Refund safeguards | Identity, policy eligibility, explicit approval, cancellation, and duplicate prevention are covered by offline tests. |
| AI reasoning | Haiku 4.5 through OpenRouter is integrated. Backend-controlled identity verification and refund authorization are covered by offline tests. A user-supplied deployed transcript shows a completed authorized refund flow. |
| Voice | ElevenLabs Speech Engine is integrated and enabled on the VPS. The user confirmed successful live voice testing on November 30. |
| Diagnostics | Recorded tool events, policy sources, timing, and redacted model-request traces. Model usage appears only when recorded; cost figures are estimates. |

The latest recorded checks are **160 backend tests passed**, **19 offline browser cases passed**, and a successful TypeScript check and production build. One optional live-model browser case was skipped. See the [verification details](docs/architecture.md#verification-and-known-limitations) for scope and evidence.

On November 30, the user confirmed live voice testing and supplied a deployed transcript showing identity verification, policy retrieval, eligibility checking, explicit customer approval, and a completed simulated $29.00 refund (receipt `REF-1274551033`). These are user-reported deployment results. See [deployed evidence](docs/architecture.md#user-supplied-deployed-refund-evidence).

The public URL is the deployment destination. A pushed commit is not automatically deployed, and the hosted version may differ from this repository.

## Run locally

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

See [.env.example](.env.example) and [setup and operations](docs/operations.md) for configuration, Docker, and verification commands. Keep keys in an ignored `.env` file.

## How it is built

React and TypeScript provide the interface. FastAPI handles conversations and actions. SQLite stores session state and receipts. Qdrant searches chunks of labeled synthetic support policies using local BGE embeddings. OpenRouter supplies the configured reasoning model; ElevenLabs supplies the voice integration.

The backend controls authorization and action outcomes. A model response cannot authorize its own refund or create a valid receipt by claiming success.

Read the [technical architecture](docs/architecture.md) for the exact tools, streaming behavior, chunking choices, and engineering trade-offs.

## License

Copyright Â© 2026 Antiparty, Inc. All rights reserved. SWTCHBRD is proprietary software. Public availability does not grant an open-source license. See [LICENSE](LICENSE) for the terms, including the applicable-law and GitHub Terms of Service exceptions.

Third-party components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md) and the [license audit and ownership-verification limits](docs/license-audit.md).
