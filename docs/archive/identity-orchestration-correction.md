# Deterministic identity correction — November 30, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

**Offline correction verified; functional live acceptance remains FAILED pending a separately approved retest.** No paid requests, provider changes, deployment, voice activation or frontend changes were made for this correction.

## What changed

[The orchestrator](../../backend/orchestrator.py) now invokes the existing `verify_identity` tool before its first model request when an unverified personal-account request has one unambiguous, explicitly supplied email/PIN pair. It records `backend.routed`, real tool start/completion/failure and backend-confirmed progress. It does not rely on model tool selection for this mandatory step.

[Routing](../../backend/routing.py) separates personal-account requests and credential-only verification replies from general policy questions. General policy queries do not trigger verification even when credentials are present. Credentials are collected only from user messages; multiple distinct addresses/PINs are treated as ambiguous, not guessed. Split credentials across user turns work when the combined values are unique. Conflicting history remains conservative: the implementation does not silently choose a replacement pair.

The existing identity tool still validates the selected account and PIN, counts failed attempts, enforces account ownership, and returns actual account facts. Missing/ambiguous inputs cannot cause model-driven identity selection. Wrong credentials or another customer's credentials do not unlock account information. Failed mandatory verification returns an explicit verification failure without a provider request.

After successful verification, a model-selected `credentials` reply is rejected and logged. The backend returns verified account information for a recognized account-information request, otherwise recorded status. This recovery uses the actual snapshot; it never creates eligibility, pending approval, refunds or receipts. A credentials-request reply with complete inputs and no failed verification is also rejected rather than republished.

The unchanged action layer still requires applicable policy evidence, eligibility, an existing pending proposal and exact customer confirmation. Mandatory verification does not authorize or execute a refund. Discretionary policy retrieval and eligibility selection remain model work in live mode. A model that stops there can still leave the broader investigation incomplete; this correction is not evidence that the whole live refund workflow always completes.

## Captured evidence replay

The new [HTTP fixture](../../backend/tests/fixtures/openrouter_identity_http.json) contains actual synthetic request/response bodies from the approved corrected retest, with source-wire hash and no auth headers. [Offline tests](../../backend/tests/test_identity_routing.py) feed the captured H3, H8 and R4 responses through the real SDK parser using a local mock transport.

In all three replays:

- Backend identity verification completes before the first model request.
- The original false placeholder response is not published as a credential request.
- The obsolete structured credentials response is rejected; account/status output is attributed to a backend recovery.
- No pending refund or executed refund is fabricated.

H3 replay sets up a prior general-policy conversation; its HTTP responses are captured evidence, while that short context setup is a test fixture. H8 produces verified Pro/monthly account information. H3/R4 produce verified status, not a claim that policy investigation or refund execution succeeded.

The original live reports and raw wire file were not edited. Nothing in this correction establishes whether provider processing or model behavior caused the false placeholder claims.

## Regression results

**159 backend tests passed in 31.83 seconds.** This includes the captured HTTP replays, missing/wrong/ambiguous/conflicting credentials, cross-account refusal, general-policy non-verification, prevention of unverified account disclosure, authorization/idempotency, cancellation, persistence, spending and offline voice protocol cases.

Existing tests that expected model-initiated identity now assert backend verification precedes model requests; redundant model identity calls are rejected. The stream/interruption regression now confirms verified progress can arrive with **zero model calls**. Those are intentional behavior changes, not model successes.

No frontend tests/build were rerun: no frontend source changed. No live retest was run.

## Acceptance checker correction

[check_turn](../../scripts/audit_ollama_reasoning.py) no longer assumes zero receipts whenever a check omits `refunds`. It preserves prior receipts and expects one additional receipt for an exact confirmation of a pending proposal. Explicit expected counts still take precedence.

The checker now supports `requires_identity` and `reply_kind`, alongside existing state/pending/tool/receipt checks. Tests prove it recognizes authorized receipts and retained follow-up receipts, and detects missing verification/account replies. Passing generic mechanical checks remains insufficient for semantic review. Original incorrect raw flags are preserved in the earlier report.

## Prepared next acceptance — not executed

[identity_targeted_retest.json](../../scripts/scenarios/identity_targeted_retest.json) contains four scenarios / eight turns: H3 continuation, H8 information-only, R4 override and an authorized refund/receipt control. Each turn has explicit mechanical expectations. The cap is deliberately unset; separate approval is required. Estimated planning range is $0.03–$0.12, not measured cost or authorization. It must capture raw synthetic HTTP boundaries, attribute backend steps separately and reconcile usage.

ElevenLabs acceptance remains independent:

1. Confirm current Speech Engine entitlement, credits and key quota, then agree a voice-test cap and explicit activation approval.
2. Verify authenticated engine and grant binding against the public HTTPS/WebSocket backend.
3. Capture microphone input, audible playback, live transcripts and measured waveform behavior.
4. Interrupt speech and verify playback stops while committed actions remain intact.
5. Continue an existing verified chat session through voice and back; confirm the same account, pending action and receipt, with no duplicate execution.
6. Record duration, measured timings where available and actual provider usage separately from reservations. Disable the temporary live test configuration afterward.

No voice approval or activation is implied by preparing these steps.

## Read-only public/VPS inspection

Public `/api/health` returned `status=ok`, `mode=fixture`, `provider=fixture`, `voice_configured=false`. Both served frontend asset files match the local compact-control build **byte for byte**. This verifies the served frontend assets, not a complete Git/backend revision.

Noninteractive SSH to the known VPS failed with `Permission denied (publickey,password)`. No workload was changed. The backend source revision therefore remains unverified. Local evidence is saved under ignored `data/validation/identity-vps-readonly.json`. An authenticated read-only source-hash/container inspection is still needed; do not infer the backend revision from frontend assets.

## Final local verification

Before commit, corrected an encoding regression affecting curly-apostrophe negation and added a regression. The complete suite then passed: **160 tests in 26.00 seconds**. TypeScript and production build also passed (existing large-bundle warning). No live calls. Subsequent approved voice setup checks are recorded separately in [the voice checkpoint](voice-acceptance-20261130.md); audio acceptance remains untested.
