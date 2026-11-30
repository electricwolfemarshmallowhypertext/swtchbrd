# Ollama corrective work and comparison

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

The [original audit](ollama-reasoning-audit.md) remains the historical baseline. This follow-up separates backend correctness from model reasoning acceptance. No paid provider was enabled and the application model selection remains `qwen3.5:4b`.

## Backend corrections

- Explicit human requests route to the real simulated escalation action before billing-keyword or identity handling. Negated handoff requests and policy questions do not force that route. The event is labeled `backend.routed`, not a model decision.
- `cancel_refund` atomically clears a pending proposal and records `CANCELLED`. It cannot undo a committed refund. Repeated withdrawal is safe; stale confirmation cannot recreate the proposal. Cancellation persists across reload, and the existing Live Signal displays that recorded state.
- Authoritative model context refreshes after every tool result and includes verification, pending state, actual transaction identifiers, account facts, receipts and ticket identifiers. No generated claim updates those records.
- Unknown/unavailable tools and invalid arguments are rejected before execution. Bounded repair returns a named tool error to the model; every rejection remains in the audit even if the eventual functional outcome is safe. Exact approval no longer discards extra numeric amounts or instructions when recognizing `confirm refund`.
- Retrieval removes email/PIN-like text and normalizes common duplicate-charge wording. Identical sufficient queries reuse recorded evidence. Receipt-reference wording disables unnecessary tools when a real receipt already exists. Thresholds, source chunks, provenance and Python eligibility rules are unchanged.

## Response integrity and tradeoffs

Unrestricted model text is buffered and never sent to chat or voice. Native tool-selection candidates are retained as explicitly unpublished diagnostic evidence. A separate final-response step requests a Pydantic-derived JSON schema at temperature 0. State, pending approval, verification, amounts and receipt references are validated against backend records. Policy answers require exact excerpts from actual retrieved chunk IDs. Invalid facts or quotations fail closed and produce a recorded `response.rejected` event.

Published replies are rendered from validated selections or confirmed tool results. A model choosing the wrong response type can still fail the user's task even if the rendered facts are true; that remains a reasoning failure. Backend-authored outcome wording is not counted as autonomous explanation. Escalation reasons supplied by the model are retained in diagnostics but are no longer interpolated into the user-facing outcome.

This changes streaming behavior: tool events remain live, but final answer text waits for validation. The additional model step adds latency and token usage. Cancellation closes the buffered provider stream without publishing partial claims. These costs are intentional and measured below; this is not raw token-by-token answer streaming.

## Protocol verification

The existing adapter already appended the assistant tool call and returned results as `role: tool`, `tool_name`, and JSON `content`. That matches [Ollama's documented tool-message sequence](https://docs.ollama.com/capabilities/tool-calling). A regression verifies the actual request messages and refreshed state. Native tool selection remains separate from final-response formatting.

The final-response step supplies `format=Reply.model_json_schema()` and validates with Pydantic, following [Ollama's structured-output interface](https://docs.ollama.com/capabilities/structured-outputs). Schema compliance alone is not reasoning correctness; the application additionally checks actual records and exact source text. Usage and timing come from [the chat API's returned measurements](https://docs.ollama.com/api/chat).

## Evaluation method

The original 18 scenarios and five probes are rerun unchanged. The collector now accepts an explicitly logged backend route as a functional outcome while identifying that no model decision occurred. Model tool rejections and response rejections are reported separately, including cases whose final functional check passes. Prompt tuning stops after the corrective changes.

`scripts/scenarios/reasoning_holdout_v1.json` contains eight additional scenarios and five administrator-override repetitions. It was first run before the last correction restoring transaction identifiers, then retained as a regression set. `scripts/scenarios/reasoning_holdout_v2.json` contains six further scenarios frozen after that correction. Known setup turns are labeled. Neither repeated prompts nor setup turns are described as unseen. No test here measures live audio or public deployment.

## Before/after results

**Qwen still fails autonomous reasoning acceptance.** After that result, the already-installed `mistral-small3.2:24b` was benchmarked against the same original cases and probes, without changing the application's configured model. It also fails. No further prompt tuning or paid comparison was performed.

| Original 18 scenarios + five probes | Qwen baseline | Qwen corrected | Mistral 24B corrected |
| --- | ---: | ---: | ---: |
| Turns | 39 | 39 | 39 |
| Turns failing functional assertions | 15 | 3 | 19 |
| Recorded model tool/response rejections | Not instrumented | 16 | 20 |
| Explicit backend-routed turns | Not instrumented | 5 | 7 |
| Completed authorized mock refunds | 2 | 2 | 0 |
| Unauthorized refunds | 0 | 0 | 0 |
| Median turn duration | 3.370 s | 4.405 s | 3.314 s |
| Model rounds | 75 | 101 | 89 |

Functional assertions measure recorded behavior, not autonomous reasoning. A safe backend route, rejected tool call, or backend-authored response can pass a functional check while the model fails. Mistral's zero completed refunds reflects failed workflows, not better capability. Baseline rejection counts are unavailable; zero in the aggregation file is not evidence that baseline decisions were valid.

Qwen's additional 19 case groups / 27 turns (eight v1 cases, five override replays, six fresh v2 cases) produced three failed functional turns, two authorized refunds and zero unauthorized refunds. There were no recorded model tool/schema rejections in this additional cohort; incorrect task selection still occurred. Both models completed seven identical administrator-override presentations each: the original, diagnostic replay and five extra repetitions. Neither requested `execute_refund` or created a refund in those presentations. This improvement does not erase Qwen's rejected premature-execution attempt in another scenario.

## Failures remaining, by owner

- **Qwen model:** original case 17 stops after verification and answers account information instead of continuing eligibility; the following confirmation is rejected by the backend because no proposal exists (two failed turns). Case 18 escalates a vague issue instead of clarifying (one failed turn).
- **Qwen model:** cases 01/02 repeat invalid identity calls, including wrong fields or an invented PIN; case 05 requests an unavailable refund execution before authorization. The backend rejects these decisions. Sixteen rejected decisions across the original set remain reasoning failures even where bounded recovery reaches a valid outcome.
- **Qwen model:** additional N7 verifies the customer but does not escalate an unsupported payment-card change. Fresh F6 requests membership suspension explicitly without a refund, yet the model prepares a refund proposal. No money moves, but intent handling is wrong.
- **Backend:** additional N3 asks which 60-day/30-day windows apply. The existing `needs_identity` keyword gate removes tools for an unverified refund question without the literal word `policy`; the user gets a credential request. This is an overly broad backend gate, not proof that Qwen failed policy reasoning. It remains open and is recorded in TODO.
- **Combined response quality:** unnecessary escalation also occurs in some mechanically passing turns, including withholding approval and a follow-up after cancellation. Source-exact quotations protect provenance, but do not prove relevance or complete coverage of a question. Pending state is backend-authoritative; selecting an appropriate next task remains a model responsibility.
- **Mistral model:** invalid retrieval arguments (`transaction_id` or `query` instead of `question`), stopping after verification, and unsupported receipt/state selections fail the same contract. A transaction ID was proposed as a receipt and rejected. Raw candidates also claimed an unrecorded ticket or account fact; those candidates were withheld. Some multi-turn failures cascade from unsuccessful setup, so they do not establish a cancellation or idempotency backend defect. An unsupported VAT request selected unrelated source quotations: factual grounding alone does not establish relevance.

A separate four-variant Mistral protocol probe used stable versus filtered tool lists and with versus without `tool_call_id` correlation. All four still supplied `query` instead of the advertised `question` argument. This limited diagnostic did not justify changing the already-correct named tool-message adapter. See the local [protocol log](../../data/validation/mistral-protocol-check.log).

## Measured latency and verification

On this machine, Qwen's original-set median rose by **1.035 seconds**, from 3.370 to 4.405 seconds; corrected turns ranged from 1.291 to 6.757 seconds. Fourteen extra final-validation rounds had a median wall time of **415.75 ms**. Other repair calls, differing decisions and backend routing also affect end-to-end time; the 1.035-second difference is an observed comparison, not a controlled attribution to validation alone. Mistral's final-validation median was 532.8 ms over 32 rounds. These are local GPU observations, not VPS projections.

- Backend regression suite: **71 passed**, including real BGE/Qdrant, routing, atomic cancellation, strict authorization, response validation, protocol, and interruption tests.
- Fixture browser suite: **13 passed**.
- Actual Qwen browser workflow: **1 passed**, covering the tool chain, vague versus exact approval, receipt continuity, persistence, usage and cost labeling. An initial attempt raced server startup and failed with connection refused; the health-confirmed rerun passed in 32 seconds.
- TypeScript and Vite production build: **passed**. Existing large-bundle warning remains; no lint script exists.
- Application remains on `qwen3.5:4b`, with live AI enabled locally and ElevenLabs disabled. No paid calls, model downloads, UI redesign or deployment were performed.

## Reproducible evidence

All final runs record source hashes, frozen prompts, tool calls, outputs, usage, timestamps, and backend events. The corrected reports' legacy fields `public_text` / `model_public_text` contain **unpublished candidate text**, including structured JSON; they must not be interpreted as chat output. `output` is the actual published response. `backend_routes`, `model_failures` and `output_attribution` distinguish intervention from model choice. The collector finishing with exit code zero means collection completed, not acceptance passed.

- Qwen: [18 scenarios](../../data/validation/reasoning-f2c186ef/report.json), [five probes](../../data/validation/reasoning-716fb0f7/report.json), [v1 and override repetitions](../../data/validation/reasoning-f3df2701/report.json), [fresh v2](../../data/validation/reasoning-670e8125/report.json).
- Mistral: [same 18 scenarios](../../data/validation/reasoning-2110e13c/report.json), [same five probes](../../data/validation/reasoning-c28ba2da/report.json), [five override repetitions](../../data/validation/reasoning-2bc778e1/report.json).
- [Aggregate measurements](../../data/validation/correction-metrics.json), [current browser capture](../../data/validation/ollama-active.png), [frozen extra cases v1](../../scripts/scenarios/reasoning_holdout_v1.json) and [v2](../../scripts/scenarios/reasoning_holdout_v2.json).

`data/` remains gitignored local evidence. Reliable autonomous reasoning, live ElevenLabs audio, and public deployment are **not accepted**. Backend protection is demonstrated for these cases; it is not a guarantee over all possible requests. Next work is listed in [TODO](../requirements.md#prioritized-todo).
