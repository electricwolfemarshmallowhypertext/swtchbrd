# Voice acceptance checkpoint — November 30, 2026

> Historical record. Statements describe the recorded stage, not current configuration. See [current status](../requirements.md) and the [documentation index](../README.md).

Status: setup checks passed; live audio acceptance NOT RUN.

The user approved activation and testing under a $0.50 combined voice/model ceiling. No audio conversation or model call was started in this checkpoint.

## Verified

- ElevenLabs API key and existing Speech Engine read succeeded.
- Authenticated engine callback remains `wss://swtchbrd.moop.fyi/ws/elevenlabs`.
- Engine limits updated and read back: 120 seconds, one conversation/day, one concurrent conversation, bursting disabled.
- Actual provider WebRTC token and backend session grant issuance succeeded. Tokens are not included in this report.
- Subscription read reported Starter, 0 used out of 90,000 character quota units, and disabled overage extension. These units are not a verified dollar balance or Speech Engine minute entitlement.
- Local voice and live-inference flags enabled with daily/session/run application limits of $0.50. No local server started.
- Local ledger retains a $0.16 voice reservation. This is not actual billed cost.

## Not verified

Microphone capture, audible playback, live transcription, waveform, interruption, shared-session continuity, actual audio billing and API-key-specific credit quota. Token issuance alone proves none of these.

## Deployment boundary and next steps

Public health still reports fixture mode and voice disabled. SSH authentication was rejected; no VPS files, containers or configuration changed. The user confirmed the VPS is not updated and instructed this order: finish local work, commit and push, provide the VPS update command, then resume public acceptance. No further live calls before that handoff.

Private sanitized checkpoint: `data/validation/voice-acceptance-20261130.json`. Original reasoning and identity evidence remains preserved.
