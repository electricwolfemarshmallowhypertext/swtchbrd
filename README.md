# swtchbrd

[Technical architecture](docs/architecture.md) · [Documentation](docs/README.md) · [Setup and operations](docs/operations.md) · [Open the demo](https://swtchbrd.moop.fyi/)

Voice. Chat. Action.

swtchbrd is a customer-support prototype for subscription billing. It brings a customer request, account checks, policy evidence, and an approved action into one conversation. The interface shows what is happening and keeps a record of the result.

All customer accounts, refunds, and escalation tickets are simulated. No real payments are processed.

## Try the refund demo

Use the deployed application at [swtchbrd.moop.fyi](https://swtchbrd.moop.fyi/). No local installation is required.

1. Open [swtchbrd.moop.fyi](https://swtchbrd.moop.fyi/) and select **Try the refund demo**.
2. Follow Maya Chen's duplicate-charge inquiry. When asked, select **Send demo verification** to use the displayed sample credentials.
3. Review the policy checks. Select **Confirm refund** to authorize the simulated action.
4. Inspect the receipt, then ask a follow-up in the same conversation.

Use **Ask your own question** for manual chat. Open **Observability** to inspect recorded steps, policy checks, timing, and available usage data. The account menu offers additional sample cases, including an expired refund window and an annual contract requiring review.

The request indicator distinguishes listening, thinking, acting, and a confirmed resolution. Failed, cancelled, and escalated requests remain separate outcomes.

## Current capabilities and verification

| Area | Current status |
| --- | --- |
| Guided chat | Guided starting scenario using the normal backend and vector policy retrieval. Local fixture mode is scripted; live mode uses the configured reasoning provider. |
| Refund safeguards | Identity, policy eligibility, explicit approval, cancellation, and duplicate prevention are covered by offline tests. |
| AI reasoning | Haiku 4.5 through OpenRouter is integrated. Backend-controlled identity verification and refund authorization are covered by offline tests. A user-supplied deployed transcript shows a completed authorized refund flow. |
| Voice | ElevenLabs Speech Engine is integrated and enabled on the VPS. The user confirmed successful live voice testing on November 30. |
| Diagnostics | Recorded tool events, policy sources, timing, and redacted model-request traces. Model usage appears only when recorded; cost figures are estimates. |

## How it is built

React and TypeScript provide the interface. FastAPI handles conversations and actions. SQLite stores session state and receipts. Qdrant searches chunks of labeled synthetic support policies using local BGE embeddings. OpenRouter supplies the configured reasoning model; ElevenLabs supplies the voice integration.

The backend controls authorization and action outcomes. A model response cannot authorize its own refund or create a valid receipt by claiming success.

Read the [technical architecture](docs/architecture.md) for the exact tools, streaming behavior, chunking choices, and engineering trade-offs.

## Repository layout

| Directory | Contents |
| --- | --- |
| [backend](backend/) | FastAPI application, orchestration, tools and backend tests |
| [frontend](frontend/) | React interface and browser tests |
| [knowledge](knowledge/) | Labeled synthetic support policies |
| [scripts](scripts/README.md) | Setup, maintenance and evaluation tools |
| [docs](docs/README.md) | Current guides, engineering reports, licensing and historical records |

Build configuration, dependency manifests and the project license remain at the repository root.

## License

Copyright © 2026 Antiparty, Inc. All rights reserved. SWTCHBRD is proprietary software. Public availability does not grant an open-source license. See [LICENSE](LICENSE) for the terms, including the applicable-law and GitHub Terms of Service exceptions.

Third-party components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md) and the [license audit and ownership-verification limits](docs/legal/license-audit.md).
