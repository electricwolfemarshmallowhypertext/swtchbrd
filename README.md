# swtchbrd

[Technical architecture](docs/architecture.md) · [Live demo](https://swtchbrd.moop.fyi/) · [Documentation](docs/README.md)

Voice. Chat. Action.

swtchbrd is an AI customer-support application for subscription billing. Customers can ask questions by text or voice, review the relevant policy, and approve an action within the same conversation.

The demo uses sample customer accounts, simulated refunds and escalation tickets. No real payments are processed.

## From question to resolution

- **Chat and voice share one conversation.** Switch between typing and speaking without starting over.
- **Answers draw on support policies.** The agent retrieves relevant passages and checks whether there is enough evidence to answer.
- **Actions require authorization.** Account verification, policy eligibility and explicit customer approval are enforced by the backend before a refund can execute.
- **The process is visible.** The Live Signal shows the current state. Observability exposes recorded tool activity, policy sources, timing, available token usage and estimated API costs.

Requests that cannot be supported by the available policies can produce an escalation ticket. Failed, cancelled and escalated actions remain distinct from completed refunds.

## Try it

Open [swtchbrd.moop.fyi](https://swtchbrd.moop.fyi/) and select **Try the refund demo**.

1. Follow Maya Chen's duplicate-charge inquiry.
2. Select **Send demo verification** when prompted.
3. Review the eligibility result and select **Confirm refund** to authorize the simulated action.
4. Inspect the receipt and ask a follow-up in the same conversation.

Choose **Ask your own question** to explore another request, or use the microphone control for voice. The account menu includes other billing scenarios. Open **Observability** to inspect the steps behind a response.

## How it works

React and TypeScript provide the interface. FastAPI coordinates the conversation and support tools. SQLite stores session history and action records. Qdrant searches support-policy passages using local BGE embeddings. Haiku 4.5 through OpenRouter provides reasoning, and ElevenLabs Speech Engine provides voice.

Policy documents are split into passages with source references. Long sections use overlap to retain context. The backend checks retrieved evidence and controls authorization, so a model's statement cannot create a refund or substitute for a recorded result.

The [technical architecture](docs/architecture.md) explains document chunking, streaming, state management and engineering trade-offs. [Setup and operations](docs/operations.md) covers development, configuration and deployment.

## License

Copyright © 2026 Antiparty, Inc. All rights reserved. SWTCHBRD is proprietary software. Public availability does not grant an open-source license. See [LICENSE](LICENSE) for the terms, including the applicable-law and GitHub Terms of Service exceptions.

Third-party components retain their own licenses. See [third-party notices](THIRD_PARTY_NOTICES.md) and the [license audit and ownership-verification limits](docs/legal/license-audit.md).
