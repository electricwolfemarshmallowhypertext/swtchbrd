# Local demo walkthrough

Allow approximately five minutes for the local walkthrough; use a new session for each account case.

1. **Eligible refund.** Choose Maya, start a session, ask about a duplicate charge, and provide `maya@example.com 4242`. Show the three completed tools in the activity timeline. Open policy evidence. Confirm the refund and show the receipt. Explain that the refund is simulated.
2. **Out-of-policy denial.** Choose Jordan; this starts a fresh isolated session. Send `Refund please. jordan@example.com 1818`. Show the 45-day charge and the 30-day policy limit. Confirm there is no refund receipt.
3. **Unknown policy.** Start a new session and ask `What is your policy on cryptocurrency payments?`. Show the retrieval score and the structured human-review ticket. The answer is withheld.
4. **Shared chat/voice state (credentials required later).** Verify Maya and reach the pending-confirmation state in chat. Start ElevenLabs voice. Say `confirm refund`. End voice and show the same receipt, identity, and mixed-channel history in chat.
5. **Interruption (credentials required later).** While the assistant is speaking, interrupt it with a new request. Confirm playback stops and the new turn uses the same session. Show `turn.interrupted` if generation was still active. Audio can continue playing after generation completes; the provider handles playback interruption independently.
6. **Failure recovery.** In Maya's pending-refund state, open recovery controls and choose **Lose next refund acknowledgement**. Confirm the refund. Show the failed tool followed by recovery of the same receipt and exactly one refund. Separately, fail a policy lookup and show the escalation with no action.
7. **Observability.** Expand a tool event to show its trace ID, result, and latency. With local Ollama selected, show actual input/output tokens and measured model latency. Local inference has no per-token API charge; hardware and electricity are excluded from the displayed $0 API cost. Fixture mode has no model usage. If paid providers are configured later, show their estimated costs and the separately labeled ElevenLabs reservation.

For an eventual recording, introduce the stack in one sentence, show these cases, and close with the shared backend action boundary. Identify Ollama/Qwen as the current reasoning provider and all billing operations as simulated. Do not present fixture responses as model output, protocol tests as live microphone tests, reservations as exact billed costs, or local hosting as a public deployment.
