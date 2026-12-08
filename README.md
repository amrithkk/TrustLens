# TrustLens 2.0

Deterministic, LLM-independent payment deception decision support. Synthetic demo only; no real payment execution, real customer data, external AI API or downloaded model weights.

## Offline quick start
Python 3.11+ from repository root:
```bash
python -m backend.demo
python -m unittest discover -s tests -v
python -m backend.evaluate
```
Core needs no installation. The API test is skipped when optional approved dependencies are unavailable. Obtain approved pinned packages internally before using FastAPI/Pydantic/Uvicorn/HTTPX; requirements.txt lists optional dependencies, not an approved lockfile.

## Optional local API
Set distinct random environment tokens TRUSTLENS_TOKEN_RAHUL, TRUSTLENS_TOKEN_VIJAY, TRUSTLENS_TOKEN_ANALYST, TRUSTLENS_TOKEN_SUPERVISOR and TRUSTLENS_TOKEN_AUDITOR. Set TRUSTLENS_DB to a local ignored .db file. Run python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000. Swagger docs at http://127.0.0.1:8000/docs. Use Bearer tokens. Do not expose this demo service publicly.

## Structure
- backend/ingestion.py and features.py: point-in-time validation and rolling statistics.
- backend/detection.py: evidence, screening and bounded exposure paths.
- backend/reasoning.py and assessment.py: intent hypotheses, question budget, recommendation and isolated what-if.
- backend/storage.py: role-filtered views, SQLite snapshots and simulated review.
- backend/main.py: optional HTTP API.
- backend/demo.py, evaluate.py and tests/: repeatable synthetic demonstration.
- config/settings.json: versioned demo assumptions and weights.

The technical guide's consolidated dictionary-based reference layout replaces the initial experimental dataclass skeleton; the original commit remains in history.

## Verification and limitations
Extracted reference code passed 14 local tests (including optional API test), demo and synthetic evaluation. Results apply only to these fixtures. The full browser UI, dataset upload/quarantine, delayed event and multi-currency support, production-grade authorization/assignment, independent outcome verification, bank package approvals and official data integration remain open. No measured production effectiveness is claimed. Optional LLM and ML are not implemented. See docs/requirements.md.
