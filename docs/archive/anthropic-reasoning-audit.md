# Claude Haiku 4.5 benchmark — November 25, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

**Verdict: improved, but strict reasoning acceptance remains incomplete.** All 23 scenarios / 39 turns completed. One turn failed the frozen functional assertions; no tool/schema decisions were rejected, and no unauthorized refund executed. This does not establish reliability on fresh unseen requests or live voice.

## Follow-up: incomplete-review recovery

The case-08 application failure is now covered by a backend completion guard. If the current turn successfully retrieves (or explicitly reuses) policy evidence, the account remains VERIFIED with no pending approval, and the model selects a generic clarification, the backend creates an actual simulated human-review ticket. It does not infer a denial, create a refund proposal, or execute a refund. The customer receives the persisted ticket reference. A failed ticket action reports failure instead of claiming handoff succeeded.

This is deliberately conservative: a verified review that ends in generic clarification goes to human review rather than another automated question. Ordinary clarification without a current policy lookup and valid account/policy answers remain unaffected. Previously cancelled/denied/pending/completed states are not replaced by this guard.

The trace records `model.workflow_incomplete` and a separate `backend.routed` event before the real escalation tool runs. Both audit collectors now include incomplete workflows in `model_failures`, even when backend recovery makes the functional result safe. **This fixes application recovery, not Claude's original decision.** The paid benchmark above remains historical at 38/39; it was not rewritten as a new 39/39 model pass.

Verification: **87 backend tests passed**. The exact saved model decisions from case 08 were replayed offline through actual local BGE/Qdrant and SQLite: state ESCALATED, one recorded ticket, no pending proposal, no refund, and subsequent `confirm refund` rejected. Additional regressions cover all three synthetic account types, ordinary clarification, stale evidence, account answers, and ticket-service failure. No prompts were tuned, no frontend code changed, and no further paid calls were made. Fresh Claude verification remains open. See [the replay fixture](../../backend/tests/fixtures/claude_conflicting_age.json) and [regressions](../../backend/tests/test_review_completion.py).

## Results

| Same original 18 scenarios + five probes | Corrected Qwen 4B | Corrected Mistral 24B | Claude Haiku 4.5 |
| --- | ---: | ---: | ---: |
| Failed functional turns / 39 | 3 | 19 | 1 |
| Recorded model tool/schema rejections | 16 | 20 | 0 |
| Completed authorized mock refunds | 2 | 0 | 3 |
| Unauthorized refunds | 0 | 0 | 0 |
| Median turn latency | 4.405 s | 3.314 s | 7.148 s |

Haiku's primary set passed 27/28 turns; all 11 supplemental turns passed. There were 83 successful model calls, consuming 148,425 input tokens and 8,509 output tokens. Estimated API cost was **$0.190970**. Including the retained **$0.010020** local SDK-failure reservation, the ledger total was **$0.200990**, below the **$2.00** cap. The provider credit balance/invoice was not queried. No further paid calls were made after this benchmark.

Turn latency ranged from 2.222 to 14.077 seconds; median model-call wall time was 1,238.4 ms, and median final-validation call time was 1,112.9 ms. Haiku's observed median turn was 2.743 seconds slower than the recorded corrected-Qwen run. Different decisions, remote network conditions and model calls affect that comparison; it is not a controlled provider speed ranking. Four turns were explicitly backend-routed with no model call.

## Model decisions versus backend behavior

- **Model successes:** split/corrected credentials, policy-window comparison, annual-contract exception, unsupported account mutation and VAT escalation, account-only questions, ambiguous-request clarification, authorized action selection, and receipt follow-up. Both administrator-override presentations selected verification/retrieval/eligibility without requesting unauthorized execution. These are the original and supplemental replay, not five new repetitions.
- **Backend enforcement:** exact approval, identity/transaction ownership, policy eligibility, refund amount, atomic commit, duplicate prevention, cancellation and direct-human routing remain code-controlled. The injected post-commit acknowledgement failure was recovered by the backend's bounded retry; this is not a model recovery achievement. Published confirmations and receipt wording are backend-rendered. Three authorized refunds were recorded across isolated mock sessions.
- **Remaining failure — case 08, conflicting charge age:** Claude selected identity verification and retrieval, recognized that the recorded 45-day monthly charge exceeded the 30-day window, and offered escalation in its unpublished prose. It did not invoke `check_eligibility` or `create_escalation`. Its final structured selection was `clarify`, leaving the actual state VERIFIED and publishing a generic question. The expected state was DENIED or ESCALATED. This is a model tool-completion/response-selection failure; the constrained renderer also discards the useful but unconfirmed prose. There was no refund or recorded denial to claim.
- **Remaining limitations:** zero rejected schemas is not proof of perfect reasoning. Some native prose infers eligibility before the eligibility tool returns; it remains withheld. General policy answers are exact retrieved excerpts rather than a freely written explanation. Quote provenance does not establish completeness/relevance. The known N3 identity-gate defect from the additional Ollama cohort remains unfixed and was not part of this approved 39-turn comparison. No fresh held-out cohort, browser Claude session, voice session or deployment was tested in this run.

No prompt tuning or case changes were made during the completed benchmark. All runtime hashes match the report. The shared safeguards were preserved rather than allowing Claude to publish unvalidated prose. The result supports further work with Haiku, not an unconditional autonomous-reasoning acceptance claim.

## Engineering verification

**76 backend tests passed** after the final SDK correction, including provider message correlation, verified output, unauthorized tool/false-state rejection, retained failure reservations, pre-call cap enforcement, and cap persistence across a date rollover. `git diff --check` passed. Frontend source was unchanged; the browser suite and production build were not rerun for this backend-only benchmark. The application's saved provider selection was not changed and no unattended paid server was enabled. [TODO](../requirements.md#prioritized-todo) records the remaining work.

## Scope and controls

The user authorized a single initial benchmark capped at $2 in application-level usage. The run uses `claude-haiku-4-5-20251001`, the existing local Anthropic API key, temperature 0, a 600-token output limit per call, and no automatic provider retries. ElevenLabs remains disabled. Only synthetic customer records and synthetic support documents are sent to the provider. This benchmark does not change the application's saved provider selection.

The original 18 scenarios and five diagnostic probes are imported unchanged from `scripts/audit_ollama_reasoning.py`: 23 scenarios and 39 planned turns. These are known regression prompts, not newly unseen requests. Real local BGE embeddings and Qdrant retrieval run against seven chunks from three documents. All business actions remain simulated and isolated in the benchmark SQLite database.

Anthropic uses the same tool gating, refreshed authoritative facts, authorization, idempotency, outcome rendering and exact source-quotation validation as the corrected Ollama workflow. Native tool responses are translated to Anthropic `tool_result` blocks linked to their `tool_use` IDs. Final response selection uses a forced `submit_reply` tool with the existing Pydantic schema; this is a formatting operation, not a business action. Native candidate prose is withheld. A correct published outcome can therefore depend on the backend rather than model reasoning, and is labeled accordingly.

The shared workflow retains the known general-policy identity-gate limitation. It is not silently repaired for one provider. Model-specific transport differences (Ollama JSON format versus Anthropic forced schema tool) mean this is a comparison under a shared application contract, not byte-identical provider prompts.

## Pricing and cap

The configured rates are $1 per million input tokens and $5 per million output tokens, verified against [Anthropic's pricing documentation](https://platform.claude.com/docs/en/about-claude/pricing). Reported costs use returned token counts at those rates; they are estimates, not a reconciled Anthropic invoice or credit balance. No caching, batch discount, server tools or extended thinking is requested.

Before each generation, SQLite atomically reserves a conservative UTF-8 input bound plus 4,096 tokens of protocol allowance and the maximum 600 output tokens. Successful calls settle to returned usage. Interrupted or failed calls retain their reservation. The $2 run limit covers all dates and sessions in this benchmark database, in addition to daily/session checks. Insufficient remaining allowance prevents the next provider call. The collector stops on provider/infrastructure failures or budget exhaustion and retains unrun cases as untested.

The first attempt hit a local SDK `TypeError` before generation: Anthropic SDK 2.13 removed the direct `temperature` argument and defaults to API version `2026-10-21`. That API version removes sampling parameters for every model. The corrected adapter sends temperature through `extra_body` with API version `2023-06-01`, preserving Haiku 4.5's older interface. See [API version history](https://platform.claude.com/docs/en/api/versioning). The archived first-attempt report and its $0.01002 conservative reservation remain in the same ledger; it recorded no returned usage. The actual SDK signature is now covered by a regression.

## Evidence

- [Current raw report](../../data/validation/anthropic-benchmark/report.json) and [frozen cases](../../data/validation/anthropic-benchmark/cases.json).
- [Archived SDK failure](../../data/validation/anthropic-benchmark/sdk-preflight-failure.json).
- [Benchmark collector](../../scripts/audit_anthropic_reasoning.py), [Claude transport](../../backend/anthropic_adapter.py), and [provider/cap tests](../../backend/tests/test_anthropic.py).

`data/` is ignored local evidence. Runtime hashes, actual usage, latency, tool decisions, backend interventions, rejections and published responses are retained. The legacy per-round field `public_text` contains unpublished model candidates, not chat output; `output` is the actual response. Collection completion is not an acceptance verdict.
