# TrustLens 2.0

Deterministic, LLM-independent payment-deception decision support. Synthetic demo only; no real payment execution, real customer data, external AI API or downloaded model weights.

## Offline quick start

Python 3.11+ from the repository root:

```bash
python -m backend.demo
python -m unittest discover -s tests -v
python -m backend.evaluate
```

Core needs no installation. Optional API tests are skipped when their dependencies are unavailable. To verify the standard-library-only core, use python -S -m unittest discover -s tests -v.

## Optional local browser workspace

Obtain approved pinned FastAPI, Pydantic, Uvicorn and HTTPX packages internally before use. The requirements file is a dependency inventory, not an approved lockfile. Set five distinct random environment tokens (TRUSTLENS_TOKEN_RAHUL, TRUSTLENS_TOKEN_VIJAY, TRUSTLENS_TOKEN_ANALYST, TRUSTLENS_TOKEN_SUPERVISOR, TRUSTLENS_TOKEN_AUDITOR). Set TRUSTLENS_DB to an ignored local .db file. Never commit tokens or share real data.

```bash
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000/ for the workspace or /docs for the API. Paste an authorized demo role token into the password field. Start with the analyst token, validate the fixture, replay or assess T009, inspect the evidence. Switch to Rahul's token, load T009 and answer Q1. Switch to analyst, reload and record a simulated review. Switch to auditor to inspect the historical timeline. The backend checks all role permissions; visibility of buttons is not authorization. To reset, stop the local server and use a new empty database path.

## Architecture

- backend/ingestion.py, features.py, replay.py: validation and observed-history processing.
- backend/detection.py: evidence, mapped-identity screening and bounded directed exposure paths.
- backend/reasoning.py, assessment.py: hypotheses, minimum-question heuristic, policy and isolated hypothetical verification.
- backend/storage.py: demo roles, authorized snapshot persistence, review and audit history.
- backend/main.py: optional local HTTP API, dataset fixture validation, replay, queue and metrics.
- frontend/: static HTML, CSS and JavaScript, no external frontend dependencies.
- backend/demo.py, evaluate.py, tests/: reproducible synthetic demonstration.
- config/settings.json: versioned demo policy, questions and weights.

The technical guide's consolidated dictionary-based reference layout replaces the initial experimental dataclass skeleton; the original commit remains in history. See docs/progress.md and docs/requirements.md for exact verification and gaps.

## Status

Local verification: 22 tests passed with optional API dependencies installed; 20 passed and 2 optional tests skipped with site-packages disabled. Python statement coverage 94%, compilation/indentation checks and JavaScript syntax check passed. Browser navigation was blocked by the test environment's administrator policy, so visual and browser interaction acceptance remains unverified. No production effectiveness, bank approval or full release readiness is claimed.
