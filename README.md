# TrustLens 2.0

Synthetic payment-deception decision support. No live payments, external AI, or downloaded model weights. Standard-library core; optional local browser/API requires bank-approved packages.

## Run the offline core
Python 3.11+ from the repository root:
```sh
python -m backend.demo
python -S -m unittest discover -s tests -v
python -m backend.evaluate
```

## Run the complete local workspace
Use an approved local environment with FastAPI, Pydantic, Uvicorn and HTTPX. requirements.txt is an inventory, not an approved lockfile.
```sh
python -m backend.run
```
The launcher prints distinct local demo role tokens and binds only to 127.0.0.1:8000. Open http://127.0.0.1:8000/ and enter the desired token. Never share tokens or use real customer data. Set TRUSTLENS_DB to a fresh local ignored database path to reset; stop the server first. Existing pre-upgrade snapshots may lack new fields; use a fresh DB for this demo.

1. Analyst: select built-in fixture, replay or assess T009.
2. Inspect evidence, competing intents, exposure graph and hypothetical verification.
3. Sign in as Rahul; load T009, answer Q1 YES.
4. Supervisor: assign the case to analyst if desired.
5. Analyst: reload and record a simulated disposition; record a separate simulated investigation outcome.
6. Auditor: load T009 and inspect all historical revisions.
7. Optionally register authorized synthetic CSVs, select the dataset, and replay. Unmapped sanctions IDs are never treated as confirmed. See docs/traceability.md.

Run all tests with optional dependencies installed:
```sh
python -m unittest discover -s tests -v
python -m compileall -q backend tests
python -m tabnanny backend tests
node --check frontend/app.js
```
Extended synthetic evaluation: python -c "from backend.evaluate import extended_evaluation; import json; print(json.dumps(extended_evaluation(), indent=2))"

## Scope and architecture
contracts, ingestion, datasets, replay, features -> detection -> reasoning -> assessment -> storage -> local API and browser. Evidence records carry source IDs, configuration and dataset digests. SQLite stores append-only revision history and local dataset registry. Explicit staff assignment, customer ownership checks, simulated outcomes and protected sanctions referrals. No LLM or ML runtime required.

The roadmap is the source of acceptance criteria. See docs/traceability.md, docs/progress.md and THIRD_PARTY_NOTICES. No real-world accuracy or bank approval is asserted. The new gap-closure code requires a fresh regression run; earlier 22-test results apply only to the earlier commit.
