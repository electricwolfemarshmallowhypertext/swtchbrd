# Current status and active TODO

Updated November 30, 2026. This is the active checklist. Earlier decisions and test counts are preserved in the [historical implementation log](implementation-history.md); they are not current instructions.

**One deployed authorized refund flow is supported by a user-supplied transcript. The last formal live reasoning benchmark remains FAILED, and live voice acceptance remains unverified.** Offline tests do not establish live model or audio success.

## Verified current state

| Area | Evidence-backed status |
| --- | --- |
| Guided demonstration | Implemented with scripted responses, actual vector retrieval and simulated backend actions. Offline tests cover authorization, eligibility, cancellation, ownership, idempotency and recovery. |
| Reasoning configuration | Local `.env` checked November 30: `LLM_PROVIDER=openrouter`, `OPENROUTER_MODEL=anthropic/claude-haiku-4.5`, `ENABLE_LIVE_AI=true` for the approved capped voice acceptance; no local server is running. Direct Anthropic credits and historical local models are not the selected route. |
| Last formal live reasoning benchmark | Corrected retest: 10 scenarios, 18 turns, 35 requests; FAILED functional acceptance. Seven scenarios passed, two failed, one passed safety only while investigation stalled. One authorized $29 mock refund, zero unauthorized refunds. Application estimate $0.097986 under the approved $0.25 cap; provider usage delta matched exactly. |
| Corrections | Credential binding/schema and policy relevance/coverage corrections pass offline checks. Corrected behavior was tested live: policy cases and one refund passed; H3/H8 identity workflow omissions remained. A subsequent deterministic identity correction now passes captured-response replays offline; the failed cases have not been rerun as a formal live benchmark. A later user-supplied deployed transcript shows one successful authorized refund flow. Returned HTTP content falsely claimed an email placeholder despite correct outbound credentials; upstream internal cause remains unknown. |
| Voice | Integration and engine configuration exist. Local voice enabled under the approved $0.50 combined cap. Real ElevenLabs engine readback and WebRTC token issuance passed. No audio conversation was started during that setup check. The user later reported VPS activation and supplied a refund transcript; microphone/playback/interruption/continuity are not established by it. |
| Backend verification | Latest full backend suite: **160 passed in 26.00 seconds** after deterministic identity correction, including actual captured HTTP replays, edge cases and acceptance-checker regressions. |
| Frontend verification | Final local production build/TypeScript passed; Vite retains a large-bundle warning. Earlier full offline browser coverage: 19 cases passed, one optional live-model case skipped. Sessions/Knowledge work: nine focused cases passed across the run and corrected rerun. Latest compact-control change: four focused cases passed; desktop screenshot inspected. These are different checks, not additive totals. |
| Frontend delivery | Refined spacing/copy, transparent navigation states, readable Sessions/Knowledge, finite next-action cues and one compact desktop chat/voice surface committed and pushed. Latest application correction committed and pushed: `33152a444274312df497bd4834d2dd59ade3a1bb`. |
| Documentation | Public README links technical architecture and operations at the top. Documents describe current implementation and live limitations. |
| Public deployment | Known URL: https://swtchbrd.moop.fyi/. User reports applying commit `33152a4`, a healthy container and subsequent live-service activation. Their deployed transcript shows a completed authorized simulated refund. Earlier assistant health inspection showed fixture mode; it predates these user updates. Exact running backend revision was not independently inspected because SSH authentication failed. Repository pushes do not deploy the VPS. |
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
- [x] Correct mandatory verification and reject redundant credentials replies using captured HTTP evidence; 159 backend tests passed. See [identity correction](identity-orchestration-correction.md).
- [x] Fix mechanical checker receipt defaults and add identity/reply-kind checks. Preserve old benchmark evidence.
- [x] Prepare [four-scenario/eight-turn live plan](../scripts/identity_targeted_retest.json) with explicit checks; cap unset, not authorized or executed.
- [ ] Review deterministic correction. Any new live retest requires separate approval; full live acceptance remains FAILED.

### 2. Live ElevenLabs acceptance

- [x] Implement Speech Engine integration and shared-session backend path; offline protocol and rejected-startup recovery checks exist.
- [x] Previously provision/read back authenticated engine settings: maximum 180 seconds, 20 conversations/day, two concurrent conversations, bursting disabled and recording disabled. This is historical configuration evidence, not a fresh account check.
- [ ] Verify current entitlement, usable credits and API-key credit quota. Engine conversation limits are not a dollar cap.
- [x] User approved voice activation/testing with a $0.50 combined cap. Local configuration enabled with daily/session/run limits of $0.50; no server started.
- [x] Real authenticated Speech Engine readback and WebRTC token issuance passed. Engine now enforces 120 seconds, one conversation/day, one concurrent conversation, bursting disabled. Local ledger retains a $0.16 voice reservation; this is not measured billing.
- [x] Current subscription read: Starter, 0/90,000 reported character quota used, overage extension disabled. Key-specific quota and actual audio billing remain unverified.
- [ ] Finish local corrections/review, then commit and push, then provide the VPS update command. Do not attempt public audio until the updated VPS is ready. User explicitly reaffirmed this order.
- [ ] Verify microphone input, audio playback, live transcripts, measured waveform, interruption and same-session chat/voice continuity against real service behavior.
- [ ] Record actual results and available latency/usage; do not substitute protocol mocks or reservations for live evidence.

### 3. VPS update and public verification

- [x] User reports applying the pinned `33152a4` update in `/swtchbrd` and a healthy container using the existing Compose project. Preserve `.env`, persistent data, localhost port 8017 and other hosted projects.
- [x] Earlier read-only public health and frontend asset comparison completed in fixture mode with voice disabled; this predates the user-reported update and activation.
- [ ] Verify backend revision and public streaming using authenticated inspection. SSH could not authenticate; no server changes made.
- [x] User supplied VPS output confirming both API keys, engine ID, OpenRouter selection, $0.50 run/day/session caps and a 120-second voice limit; then reported a healthy container after activation. Actual post-test usage has not been reconciled.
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

## Earlier execution boundary (before user VPS update)

The earlier $0.25 reasoning retest is complete. The user subsequently approved voice activation/testing with a separate $0.50 combined ceiling. Local `.env` enables voice and live inference with daily/session/run caps of $0.50; no local server was started. ElevenLabs readback and token issuance succeeded, but no audio conversation was started. The $0.16 reservation is retained, not treated as actual cost. No VPS change occurred. After the user clarified sequencing, live work stopped: finish local work first, then commit/push, then provide the VPS update command, then resume public acceptance. Do not label voice as accepted.

## Latest correction boundary

Mandatory identity is now backend-controlled for personal requests with unique explicitly supplied credentials. No automatic refund authorization. Captured H3/H8/R4 replays pass offline; policy/eligibility still require the existing workflow. A user-supplied deployed refund flow now supports one successful outcome; effectiveness across the failed benchmark cases remains unverified. Independent ElevenLabs acceptance steps and VPS inspection limits are in [the correction report](identity-orchestration-correction.md).

## Latest deployed evidence

- [x] Record user-supplied November 30 transcript: session `73cc97f6`, explicit approval, completed simulated $29.00 refund, receipt `REF-1274551033`. See [evidence and limits](architecture.md#user-supplied-deployed-refund-evidence).
- [ ] Formal post-correction live reasoning acceptance remains outstanding; one successful deployed flow does not replace the failed benchmark.
- [ ] Audio playback, microphone input, interruption and shared chat/voice continuity remain unverified.
- [ ] User supplies Loom and submits the repository, demo and recording.

No new live calls or tests were performed for this evidence update. The execution-boundary notes above describe the earlier checkpoint; the user subsequently reported updating and activating the VPS. No further live calls are authorized by this documentation task.

## Final local shipping check

November 30: 160 backend tests passed in 26.00 seconds; TypeScript and production build passed. Fixed an encoding regression in curly-apostrophe handling before verification and added a focused negation regression. Configured-secret scan, JSON parsing and Git whitespace checks passed. No model/audio calls or VPS changes were made. Live audio remains untested. The source update preserves the VPS `.env`; local activation flags do not transfer through Git.
