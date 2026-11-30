# Maintenance and evaluation scripts

Run Python entry points from the repository root with Python's module runner. Script locations are kept stable for existing imports and commands.

| Purpose | Entry points |
| --- | --- |
| Local setup and policy maintenance | download_model.py, ingest_documents.py |
| Readiness and infrastructure inspection | check_readiness.py, check_vps_capacity.sh |
| Voice configuration | setup_voice.py |
| Isolated performance evaluation | evaluate_reliability.py, profile_local_runtime.py |
| Reasoning evaluation and historical model diagnostics | audit_anthropic_reasoning.py, audit_ollama_reasoning.py, validate_ollama.py |
| Frozen scenario inputs | [scenarios](scenarios/README.md) |

Provider evaluation and actual voice provisioning can incur costs or change external configuration. Run only when explicitly authorized; use documented dry-run options for offline preparation. Do not run load tests against the public VPS.

See [Operations](../docs/operations.md) and the [reliability report](../docs/reports/audit-corrections.md) for commands and boundaries.
