# Acceptance correction review — November 30, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

**Functional live acceptance remains FAILED.** This review made zero provider calls. No deployment, voice activation, frontend changes, model comparison or prompt tuning occurred. Saved enable flags remain unchanged. The prior live result is not replaced by offline test results.

## Credential trace: established boundary and missing evidence

The first recorded substitution is in the parsed model tool candidate returned by the adapter: `[EMAIL]` instead of the synthetic address, and once `4242` in the email field. The original audit stored input, parsed candidates and backend events, but did not store raw serialized requests or HTTP response bodies. Therefore the exact live substitution point cannot be determined from retained evidence. Provider redaction and model transcription error remain unproven hypotheses.

The adapter file is byte-identical to the source hash recorded in the failed audit. The new offline test traces the captured synthetic input through session storage, message conversion, real SDK JSON serialization, a reconstructed HTTP response, SDK parsing and backend identity invocation. Input email survives conversion and outbound serialization exactly. The reconstructed response's `[EMAIL]` survives SDK parsing unchanged. This establishes application behavior under the test; reconstructed HTTP data is explicitly not historical wire evidence.

The existing deterministic binding is retained: the model must select verify_identity; a recognized placeholder can bind only to the sole explicitly supplied email while retaining a PIN actually supplied by the user. Real email arguments are never silently replaced. Ambiguity, missing credentials, wrong PINs and cross-account verification remain rejected. Binding is attributed to `backend.credentials_bound`, not autonomous model correctness. A general no-argument identity tool was not introduced because it would broaden the tool contract and require resolving ambiguous credential histories.

## Confirmed causes and minimal corrections

| Case | Confirmed cause | Correction and offline result |
|---|---|---|
| H3 | Backend demanded “monthly” in a valid original-versus-extra-charge answer. | Exact captured candidate now passes. Original retention is required; an unasked deadline is not. |
| H4 | Retrieved evidence already included annual non-duplicate review; model-selected quotes omitted that distinction. | Captured incomplete answer remains withheld and escalated. Positive tests require both the all-contract duplicate exception and non-duplicate annual review. |
| H9 | Top-three retrieval returned monthly eligibility and two approval chunks, omitting duplicate eligibility and annual review; generic topic checks accepted incomplete coverage. | Comparison retrieval includes all seven existing chunks within its eight-result bound. Selected quotations must cover category-specific source facts, not just contain topic words/numbers. Complete positive answers pass; dropping any required fact group fails. |
| State mismatch | Two captured candidates asserted NEW after recorded ESCALATED. | Current-state schema constraints remain; validation still rejects mismatches rather than silently replacing model claims. Live effectiveness is unverified. |

Policy coverage now uses reviewed, complete source clauses for duplicate and monthly windows, original-charge retention, all-contract duplicate eligibility, annual review, identity/confirmation and ordering of approval steps. Tests verify every clause exists in the checked-in corpus. Quotation provenance remains independently enforced. Source edits require reviewing these mappings; stale mappings fail closed.

Query routing is still a bounded classifier for this synthetic corpus, **not a universal semantic relevance evaluator**. Tests include fresh wording and negative keyword-soup/cross-category-number cases. No claim is made that all unseen questions are understood.

The response schema now permits four quotes, allowing separate category and approval evidence when it spans four chunks. The existing per-quote size bound, output-token ceiling, context bound and spending reservations remain intact. No hidden model reasoning is exposed.

## Verification and evidence preservation

**142 backend tests passed in 25.40 seconds.** The full suite covers session ownership, identity, cancellation, state validation, authorization, idempotency and spending safeguards. No frontend code changed; the frontend build was not rerun for this backend-only review.

Exact captured H3/H4/H9 candidates were replayed offline with actual vector retrieval. Fixture execution demonstrated zero refunds before explicit approval, one authorized $29.00 simulated refund, and no duplicate on retry. Additional model-mocked regressions exercised placeholder recovery, cancellation of a real pending proposal, recorded handoff and stale-confirmation refusal. These are distinct from live autonomous success.

Original report SHA-256, verified unchanged: `146e92fbda2f6ac7704194dbc4fad44ad4621f19ee397ccb8419bb4b14da96ad`.
Adapter SHA-256, matching the audit: `ab587f001e7aae01fa4515d00a2f0c3b0b824a33f1edd62b910703359f681dfb`.

A small synthetic candidate extract is committed in `backend/tests/fixtures/openrouter_acceptance_failures.json`; original reports, SQLite records and private local evidence remain untouched and ignored. Local review manifest: `data/validation/acceptance-correction-review.json`.

## Proposed live retest — not executed or approved

Frozen plan: `scripts/scenarios/openrouter_targeted_retest.json`, **10 scenarios / 18 turns**, including the affected cases, authorized execution and receipt continuity, cancellation/handoff, and fresh original-charge, annual-contract and administrator-override wording.

Estimated cost: **$0.10–$0.25**; proposed hard application reservation cap: **$0.25**. This estimate extrapolates from the previous $0.095386 run and allows for expanded retrieval. It is not a provider quote or a measured retest cost. Stop if the cap prevents completion; do not silently increase it.

Before that approved run, its isolated harness must capture synthetic user input, converted messages, actual SDK request JSON, actual HTTP 200 response content and parsed tool arguments before backend normalization. Do not capture auth headers or keys. Preserve those as ignored evidence, distinguish model choices from backend binding, and reconcile provider usage against the ledger. No ongoing public inference or voice is enabled by retest approval.

Stop for review. The credential substitution root cause and live acceptance remain unresolved until the missing boundary is observed; no further paid calls are authorized by this document.
