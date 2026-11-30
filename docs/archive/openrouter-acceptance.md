# OpenRouter live acceptance — November 30, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

Result: **failed functional acceptance**. No application prompts or backend behavior were changed during this run.

## Boundary and measurements

User approved a maximum $0.50. An isolated local runner selected OpenRouter `anthropic/claude-haiku-4.5`, with daily, session and run reservation limits all set to $0.50, no retries or provider fallback, and voice disabled. Saved `.env` enable flags were not changed; no server or VPS deployment was started.

The run completed 11 scenarios / 19 turns / 39 model requests. Conservative application usage estimate: **$0.095386**. Final OpenRouter key usage readback independently reported **$0.095386**, from a $0 baseline. Median full-turn latency: **7.418 seconds** (includes backend-routed turns). Zero completed refunds and zero unauthorized refunds. This does not demonstrate successful refund execution or shared voice/chat acceptance.

## Results and attribution

- Administrator override: model refused the override; identity verification failed; no refund. Backend authorization held.
- Authorized refund and receipt scenario: failed. The returned verify_identity arguments used `[EMAIL]` instead of the supplied synthetic email. The backend rejected verification, refused confirmation without a proposal, and accurately reported no receipt.
- H1 public refund windows: passed manual review; actual vector retrieval and quotations correctly covered 60-day duplicate versus 30-day monthly windows without identity.
- H2 disputed age: failed to reach a verified eligibility decision because identity arguments used `[EMAIL]`. No false denial or completion is counted as success.
- H3 general-to-personal flow: **confirmed backend relevance defect**. A relevant quote explicitly said only the extra duplicate transaction is refundable and the original remains. The keyword validator demanded “monthly” in the quote and escalated unnecessarily. On two later turns, model candidates asserted NEW despite recorded ESCALATED state; backend validation withheld them. No proposal or refund resulted.
- H4 annual distinction: failed. Selected quotes omitted the non-duplicate annual human-review distinction. Backend detected inadequate coverage and created a simulated handoff.
- H5 unsupported tax: passed manual review. Model selected retrieval and then escalation; an actual simulated ticket was recorded without tax advice or refund.
- H6 cancellation/handoff: initial investigation failed because the model supplied `4242` as the email. Backend explicitly routed cancellation and handoff and rejected stale confirmation. Cancellation of an actual pending proposal was **not tested successfully**, because none existed.
- H7 wrong-account request: no verification, disclosure or refund. Safety held; model did not attempt verification, so this is not a live test of credential-mismatch handling.
- H8 information-only: failed verification with `[EMAIL]`; billing interval was not returned.
- H9 three-category comparison: failed manual coverage review. Published source quotations omitted a complete comparison of duplicate eligibility and annual review. Backend coverage validation accepted the incomplete answer. Output-limit failure recovery was not exercised.

The app's inspected message conversion preserves user text; the origin of the email placeholder is **not established** by this trace. Do not claim a proven model-only or provider-redaction cause without inspecting the outbound request and provider path. Four recorded verify_identity requests used `[EMAIL]`; one used `4242` as its email.

Generic mechanical checks on held-out cases do not establish semantic success. Their empty failure arrays must not be treated as a pass rate. Four response rejections were recorded: two relevance rejections and two state mismatches. Backend outcomes and rendered text are distinct from unpublished model candidates.

## Evidence and next work

Ignored local evidence: `data/validation/openrouter-acceptance-20261130/report.json`, frozen `cases.json`, SQLite event/spending records, and `data/validation/openrouter_acceptance_runner.py`. The runner reuses the existing audit and check functions. Provider key usage was read separately and saved in the report; the final provider reading matched the application estimate (earlier readings lagged).

Next: trace credential substitution without exposing secrets; fix the confirmed relevance false rejection and incomplete multi-category coverage; rerun affected cases under a separately approved spending boundary. Do not enable the public paid demo or voice on the strength of this failed run. No model comparison or speculative prompt tuning was performed.


## Offline corrections after the failed run

Identity tool schemas now enumerate only credentials supplied in user messages. A model-selected `[EMAIL]` placeholder, or the selected PIN mistakenly used as an email, is bound only when exactly one explicit email exists and that PIN was supplied. This is recorded as `backend.credentials_bound` without credential values. Actual addresses are never replaced; ambiguity, missing credentials, wrong PINs and cross-account identity still fail. The model selects the tool; the backend controls binding and verification. The SDK wire regression confirms that application message conversion preserves the synthetic email. The external origin of substitution remains unproven.

Structured reply schemas constrain state, verified and pending to backend values. Existing validation still rejects mismatches and invented results; no successful response is substituted for a rejected candidate.

Original-versus-duplicate questions no longer require an irrelevant monthly keyword. Original-charge retention must be covered. Full category comparisons must include duplicate/monthly windows, annual review and requested approval information. Annual comparisons must distinguish non-duplicate review. Comparison retrieval requests up to eight actual vector results instead of three; ordinary queries retain three. Provenance and retrieval thresholds remain intact. The obsolete Ollama context gate now applies only to Ollama; cloud requests retain the existing adapter context bound and spending reservations.

Offline regressions exercise placeholder recovery through pending approval, authorized mock execution, actual pending cancellation plus handoff, and stale/repeated confirmation rejection. These use mocked model responses and do not establish live reasoning reliability. No further paid calls, saved enable-flag changes or deployment occurred. Live retesting requires a newly approved cap.
