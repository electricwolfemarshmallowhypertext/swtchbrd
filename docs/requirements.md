# Brief coverage

The original brief was read in full. The user replaced OpenAI Realtime with ElevenLabs Speech Engine and later limited delivery to a local demo; API keys and hosting will be configured later.

| Brief requirement | Implementation / acceptance boundary |
| --- | --- |
| React + Vite + TypeScript | `frontend`, production build and responsive interface |
| FastAPI shared backend | Chat route and Speech Engine WebSocket share one orchestrator |
| Custom typed state machine | Explicit states and validated tool arguments; code controls transitions |
| Claude Haiku reasoning | Direct Anthropic streaming/tool loop; fixture driver when no key is set |
| ElevenLabs voice update | Official Speech Engine SDK, WebRTC token route, JWT + session grant, managed interruption |
| Qdrant RAG | Actual vectors from local BGE model; persistent local mode and Cloud configuration |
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
| Deployment persistence | Docker + volume; one worker; public TLS/WebSocket deployment deferred by user |
| README and recording | Setup README, reproducible walkthrough; recording deferred with live provider demo |
| Repository/IP retained | All application source is in the user's local workspace; no hosted builder service |

Plan-specific ElevenLabs credits, Qdrant Cloud account limits, VPS capacity, and assessment rubric details beyond the supplied brief have not been independently established. No claims are made about them.
