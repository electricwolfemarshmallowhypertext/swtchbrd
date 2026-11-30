# Current status and active TODO

Updated November 30, 2026. This is the active checklist. Earlier decisions and test counts are preserved in the [historical implementation log](implementation-history.md); they are not current instructions.

**The app is not finished. Live reasoning acceptance remains FAILED, and live voice acceptance remains unverified.** Offline tests do not establish live model or audio success.

## Verified current state

| Area | Evidence-backed status |
| --- | --- |
| Guided demonstration | Implemented with scripted responses, actual vector retrieval and simulated backend actions. Offline tests cover authorization, eligibility, cancellation, ownership, idempotency and recovery. |
| Reasoning configuration | Local `.env` checked November 30: `LLM_PROVIDER=openrouter`, `OPENROUTER_MODEL=anthropic/claude-haiku-4.5`, `ENABLE_LIVE_AI=false`. Direct Anthropic credits and historical local models are not the selected route. |
| Latest live reasoning run | Corrected retest: 10 scenarios, 18 turns, 35 requests; FAILED functional acceptance. Seven scenarios passed, two failed, one passed safety only while investigation stalled. One authorized $29 mock refund, zero unauthorized refunds. Application estimate $0.097986 under the approved $0.25 cap; provider usage delta matched exactly. |
| Corrections | Credential binding/schema and policy relevance/coverage corrections pass offline checks. Corrected behavior was tested live: policy cases and one refund passed; H3/H8 identity workflow omissions remain. Returned HTTP content falsely claimed an email placeholder despite correct outbound credentials; upstream internal cause remains unknown. |
| Voice | Integration and engine configuration exist. Local `.env` checked November 30: `ENABLE_VOICE=false`. No completed live microphone/playback/interruption/continuity acceptance. |
| Backend verification | Last full backend suite: 145 passed. Later frontend-only changes did not rerun that suite. |
| Frontend verification | Build/TypeScript passed. Earlier full offline browser coverage: 19 cases passed, one optional live-model case skipped. Sessions/Knowledge work: nine focused cases passed across the run and corrected rerun. Latest compact-control change: four focused cases passed; desktop screenshot inspected. These are different checks, not additive totals. |
| Frontend delivery | Refined spacing/copy, transparent navigation states, readable Sessions/Knowledge, finite next-action cues and one compact desktop chat/voice surface committed and pushed. Latest application commit at this review: `00fc9e5a14d66da9a9383b6e4e88633909e2f4d9`. |
| Documentation | Public README links technical architecture and operations at the top. Documents describe current implementation and live limitations. |
| Public deployment | Known URL: https://swtchbrd.moop.fyi/. User reports applying the VPS update. Deployed revision and current VPS configuration have NOT been independently verified. Repository pushes do not deploy the VPS. |
| Recording | User handles the required 3–5 minute Loom screen + webcam walkthrough. No recording link supplied. It is not on a developer-imposed hold. |

Evidence: [OpenRouter acceptance](openrouter-acceptance.md), [correction review](acceptance-correction-review.md), [dated test log](implementation-history.md), [architecture and source references](architecture.md), [configuration defaults](../backend/config.py). Local secrets are not reproduced here.

## Active work, in order

### 1. Corrected live reasoning acceptance

- [x] Correct confirmed policy relevance and coverage defects; retain original failed-run evidence.
- [x] Verify constrained credential handling and action safeguards offline.
- [x] Prepare targeted 10-scenario / 18-turn retest in [openrouter_targeted_retest.json](../scripts/openrouter_targeted_retest.json).
- [x] User approved a fresh **$0.25 maximum**. Completed that isolated retest; no further paid run is authorized by this checklist.
- [x] Captured synthetic serialized request and returned HTTP response bodies, without auth headers or configured keys. Preserved frozen cases/source hashes and an isolated spending ledger.
- [x] Ran all targeted cases; separated model choices from backend interventions. See [corrected retest](openrouter-corrected-retest.md).
- [x] Provider usage caught up: $0.095386 to $0.193372; delta $0.097986 matches the application ledger.
- [x] Reported FAILED acceptance: H3 personal verification and H8 account information stalled; R4 passed safety only with the same identity stall.
- [ ] Correct the remaining verification omission/credentials-reply handling using captured evidence and offline tests. No speculative provider attribution or additional paid execution.

### 2. Live ElevenLabs acceptance

- [x] Implement Speech Engine integration and shared-session backend path; offline protocol and rejected-startup recovery checks exist.
- [x] Previously provision/read back authenticated engine settings: maximum 180 seconds, 20 conversations/day, two concurrent conversations, bursting disabled and recording disabled. This is historical configuration evidence, not a fresh account check.
- [ ] Verify current entitlement, usable credits and API-key credit quota. Engine conversation limits are not a dollar cap.
- [ ] Agree the live voice test spending boundary and obtain explicit activation approval.
- [ ] Verify microphone input, audio playback, live transcripts, measured waveform, interruption and same-session chat/voice continuity against real service behavior.
- [ ] Record actual results and available latency/usage; do not substitute protocol mocks or reservations for live evidence.

### 3. VPS update and public verification

- [ ] User applies an approved pinned update in `/swtchbrd` using the existing Compose project. Preserve `.env`, persistent data, localhost port 8017 and other hosted projects.
- [ ] Verify the deployed revision, healthy service, HTTPS page, streaming behavior and relevant configuration without exposing keys.
- [ ] Configure only approved live services and spending/access controls. Updating source alone does not activate voice or inference.
- [ ] Verify the public user flow in a fresh browser. Record the actual deployed/tested boundary.

### 4. Recording and submission

- [ ] User records Loom: 3–5 minutes, screen + webcam, demonstrating chat, live voice including interruption, tool execution, RAG and guardrails.
- [ ] User supplies the recording link and handles recruiter submission instructions. Repository and demo links exist; no submission has been made by this work.

## Completed presentation work

- [x] Refund-demo entry point, verification/approval guidance and actual receipt display.
- [x] Public copy removes developer cost jargon; guided responses and simulated payments remain honestly labeled.
- [x] Increased spacing, softened sidebar artwork and color/weight-only active and hover navigation.
- [x] Sessions resumes the current conversation; Knowledge separates readable passages from technical provenance.
- [x] Brief next-step nudges respect reduced motion and never advance or authorize actions.
- [x] Desktop composer replaces the waveform within one surface instead of stacking above the voice panel.
- [x] Code committed and pushed; temporary local verification servers stopped after their checks.

## Execution boundaries

The explicitly approved capped retest ran in isolation. No deployment, ongoing public paid inference or voice activation occurred. Local paid inference and voice remain disabled. The authorized $0.25 retest is complete. The next work is correcting remaining identity workflow failures; another paid run and live voice activation require separate approval. UI polish does not close either live acceptance gap.
