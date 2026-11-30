# Loopp requirements verification — November 30, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

**Historical source audit, superseded in part by the complete brief subsequently pasted by the user.** That brief supplies the technical requirements, GitHub/README/environment deliverables, live URL, 3–5 minute Loom screen + webcam requirement and seven-day window. The user states November 30 is the final day. Exact submission destination and deadline timezone remain absent. The comparisons below record the earlier rubric-only audit; use the current TODO for implementation status. This is an evidence audit, not an official submission package or a readiness certification. No weighted score is assigned. Functional live acceptance remains FAILED.

## Source register and limits

- **R1 — User-provided Evaluation Rubric**, pasted in this conversation on November 30, 2026. Exact wording reproduced below. No original URL, document identity, sender metadata or revision was supplied. Its official provenance and currentness remain **Unverified**.
- **O1 — [Loopp Careers](https://loopp.com/careers/)**, inspected November 30. Public recruitment page and application form; does not establish this second-round assignment, judging weights, submission deadline or artifact format.
- **O2 — [Join Loopp](https://loopp.com/get-hired/)**, inspected November 30. Public builder application asks for applicant details, experience, CV and portfolio information. It is not evidence that the existing second-round candidate must resubmit that application.
- **O3 — [Loopp About](https://loopp.com/about/)** identifies the AI systems company. The public company spelling is Loopp. This does not independently authenticate R1 or identify the candidate's assigned brief.
- **D1 — Original supplied attachment**, `70bf5848-2d3f-4dee-9929-2f57976ebe00/Pasted text.txt`: an architectural recommendation beginning with swtchbrd branding, not an issuer-authenticated assessment brief.
- **D2 — [Historical requirements/TODO](../requirements.md)**: explicitly based on the user's supplied checklist and local design map. It is derivative project planning, not an official Loopp source.

Searches of the official site and public web did not locate the assignment. Connected Drive searches for Loopp, Looppp and assessment returned no results. The attached text and targeted local file-name search did not yield an official assessment document. These search results do not prove the document does not exist or is not available in a private invitation.

## Exact supplied Evaluation Rubric (R1; official provenance unverified)

> Agentic Architecture & Tool Orchestration (35%): Multi-step reasoning loops, reliable tool chaining, hallucination prevention, and confidence-scoring logic.
>
> Voice & Real-Time Streaming UX (25%): Smooth bi-directional voice streaming, clean audio waveform/interruption handling, and responsive state indicators.
>
> Code Quality & System Design (25%): Modular separation between frontend UI, agent orchestrator, tools, and vector store; clean typing.
>
> Production Readiness (15%): Rate limiting, graceful error recovery, deployment stability, and clear communication in your video walkthrough.

These weights sum to 100%, but no pass threshold, grading scale, mandatory technical stack, or submission procedure follows from that arithmetic. The prior 15-item work queue must not be substituted for this wording.

## Requirement-by-requirement evidence comparison

Statuses describe demonstrated project behavior at the stated boundary, not an issuer's judgment. **Satisfied** means verified at that boundary; **Missing** means required behavior/artifact is not demonstrated or known acceptance failed; **Unverified** means evidence is incomplete. Every row below traces to R1, whose official-source verification remains unresolved.

| R1 category | Exact criterion | Status | Evidence and limits |
|---|---|---|---|
| Agentic Architecture & Tool Orchestration (35%) | Multi-step reasoning loops | Unverified | [Orchestrator](../../backend/orchestrator.py), [actual OpenRouter audit](openrouter-acceptance.md) record tool-selection loops; latest live acceptance failed. Fixture orchestration is not proof of reliable autonomous reasoning. |
| Same | reliable tool chaining | Missing | Latest live run issued zero successful refunds. [Offline corrections/replay](acceptance-correction-review.md) and [action tests](../../backend/tests/test_actions.py) demonstrate guarded fixture execution; corrected live chaining is not yet verified. |
| Same | hallucination prevention | Unverified | [Response validation](../../backend/responses.py), [source-fact coverage](../../backend/policy_relevance.py), [replay tests](../../backend/tests/test_acceptance_replay.py) block invented state and incomplete captured answers offline. Latest live failures and credential substitution boundary remain unresolved; no universal hallucination-prevention claim. |
| Same | confidence-scoring logic | Unverified | [RAG](../../backend/rag.py) computes cosine similarity and applies a configured threshold; [action layer](../../backend/actions.py) escalates insufficient evidence. This is retrieval scoring, not a calibrated answer-confidence probability. R1 does not define the intended confidence measure. |
| Voice & Real-Time Streaming UX (25%) | Smooth bi-directional voice streaming | Missing | [Voice adapter](../../backend/voice.py) and [SDK protocol tests](../../backend/tests/test_api_voice.py) exist. Engine provisioned; live microphone/playback acceptance unrun. [Deployment health](https://swtchbrd.moop.fyi/api/health) currently reports voice unconfigured. |
| Same | clean audio waveform/interruption handling | Unverified | [Live Signal](../../frontend/src/components/LiveSignal.tsx) and protocol/cancellation tests exist; no real audio waveform or audible interruption result. |
| Same | responsive state indicators | Unverified | [Signal tests](../../frontend/tests/liveSignal.spec.ts) and [active conversation tests](../../frontend/tests/active-conversation.spec.ts) cover fixture events. No fresh live-voice responsiveness evidence. |
| Code Quality & System Design (25%) | Modular separation between frontend UI, agent orchestrator, tools, and vector store | Satisfied | Separate [frontend](../../frontend/src), [orchestrator](../../backend/orchestrator.py), [tools](../../backend/actions.py), [vector store](../../backend/rag.py), and [state store](../../backend/store.py). Structural separation verified; this is not a full maintainability score. |
| Same | clean typing | Unverified | Current `npm run build` passed TypeScript and Vite on November 30. [Pydantic schemas](../../backend/actions.py) validate boundaries. No complete Python static-type-check evidence; no frontend lint script in [package.json](../../frontend/package.json). “Clean” is qualitative and not defined further in R1. |
| Production Readiness (15%) | Rate limiting | Satisfied | [Bounded single-worker limiter](../../backend/rate_limit.py), [rate-limit tests](../../backend/tests/test_rate_limit.py). Verified local boundary; not a distributed-load certification. |
| Same | graceful error recovery | Satisfied | [Upstream failure tests](../../backend/tests/test_upstream_failures.py), [action recovery/idempotency tests](../../backend/tests/test_actions.py): injected timeout/429/500, cancellation and lost acknowledgement. No claim of live-provider outage testing. |
| Same | deployment stability | Unverified | Read-only public health GET returned 200 on November 30: fixture mode, local Qdrant, voice unconfigured. A single health response does not establish stability, latest deployed revision, live inference or voice. No new deployment permitted. |
| Same | clear communication in your video walkthrough | Missing | [Local walkthrough draft](demo.md) exists; no verified recorded video/link. Recording remains on hold. R1 mentions video, but does not specify Loom, duration or encoding. |

No category is certified complete: live reasoning and audio have outstanding failures or missing acceptance; typing and production stability remain unverified.

## Mandatory deliverables, format, deadline and eligibility

| Requested verification | Status | Official-source evidence |
|---|---|---|
| Complete mandatory deliverable list | Unverified | O1/O2 are general application pages; R1 is judging text, not a complete deliverable list. Need second-round brief. |
| Submission destination, required fields, naming, file types and sizes | Unverified | No assessment portal or invitation supplied. General application-form fields are not substituted. |
| Deadline and timezone; late/resubmission rules | Unverified | Not established in R1 or inspected public assessment materials. Do not infer a seven-day deadline. |
| Eligibility, individual/team rules, permitted assistance and tools | Unverified | No assignment-specific source. Do not infer model/provider restrictions or AI-assistance permission. |
| Video host, duration and required demonstration sequence | Unverified | R1 refers to a video walkthrough only. Prior “3–5 minute Loom” claim lacks an authenticated source here. |
| Repository visibility/access, license/IP and evaluator credentials | Unverified | Existing public repository is a project fact, not proof of Loopp's required access or ownership terms. |
| Public prototype URL as mandatory submission field | Unverified | Existing URL and user instructions establish a project target, but R1 only names deployment stability. Need official submission instructions. |
| Judging weights and criterion wording are current official instructions | Unverified | Exact R1 transcription retained; direct original-source verification pending. |

## Verified existing artifacts; not an invented submission package

- Public repository: [electricwolfemarshmallowhypertext/swtchbrd](https://github.com/electricwolfemarshmallowhypertext/swtchbrd). Read-only GitHub metadata returned 200 and public visibility; main at the inspected local revision was `25ade7a01f05b00013b544afa96df8b77aeeb79d`. No fresh-clone installation was tested in this review.
- Tracked [README](../../README.md), [.env.example](../../.env.example), [Dockerfile](../../Dockerfile) and [Compose configuration](../../compose.yaml) verified present.
- Latest complete backend run: **142 passed**, recorded in [correction review](acceptance-correction-review.md). No reason to repeat unchanged backend tests solely for this documentation audit.
- Current frontend check rerun: TypeScript plus production build passed. Existing ~899 KB minified JS bundle warning remains. No lint script exists; no lint pass is claimed.
- Actual OpenRouter run: **19 turns / 39 calls / $0.095386**, provider usage matched ledger; **functional acceptance failed**. [Report](openrouter-acceptance.md). No paid rerun performed here.
- Existing deployed fixture health is reachable. Fresh-browser/live audio/production stability acceptance is not established by this read-only probe.

Completed locally from verified work: this evidence checklist; source-provenance correction in the historical TODO; removal of stale current-Ollama and unverified submission claims from the walkthrough/README. No pitch, recording, unofficial format, deadline or substitute submission bundle was created.

## Required user input and stop condition

Provide the original second-round invitation/brief and submission page, including their URL or original attachment, any deadline/timezone and follow-up amendments. A pasted rubric alone cannot establish every mandatory deliverable or authenticate currentness. If the source is private, access or the original complete text with issuer/date context is needed. Do not provide passwords or API keys.

Once available, reconcile every official requirement against this evidence and create only the exact missing artifacts it requests. Further paid acceptance and recording/deployment actions remain separate approval boundaries. No submission, publishing, push, deployment, provider inference or voice activation occurred in this audit.
