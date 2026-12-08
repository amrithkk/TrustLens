# Phase implementation and acceptance status

This branch implements a synthetic-data proof of concept based on both supplied guides. All numbers, policies, identities and labels are fictional. Core has no LLM or third-party runtime dependency. Optional local HTTP/browser features require approved FastAPI packages.

| Phase | Implemented | Remaining gate |
|---|---|---|
| 0 | Requirements traceability, assumptions, synthetic fixtures | Official dataset, policy, team ownership and package approvals |
| 1 | Versioned config, SQLite snapshots, auth checks | Strict typed domain contracts, schema migrations, formal config validation |
| 2 | INR validation, replay, time/availability cutoffs, deduplication, mean/median/MAD and velocity | Arbitrary upload/quarantine, lifecycle joins, persistent dataset registry, other currencies |
| 3 | Detection, direct ID and fuzzy candidate screening, exposure paths with edge timestamps | Real identity resolution, historical sanctions versions, complete lineage and truncation metadata |
| 4 | Multiple weighted hypotheses, contradictions, unknown, confidence basis | Validate weights and rationale with domain experts |
| 5 | Ranked approved-style demo questions, two-question limit, stale answer checks | Actual bank-approved question bank and measured friction |
| 6 | Mandatory review routing, simulated disposition, role-checked overrides | Production case assignment, independent outcome verification and approved policy |
| 7 | Append-only snapshots, historical reconstruction, customer field allowlist | Tokenization, sensitive-access logs, stronger operational security |
| 8 | Static browser workspace, local APIs, fixture validation, replay/queue, review and timeline | Browser acceptance, richer visual graph/role screens, actual dataset upload |
| 9 | Isolated hypothetical verification, synthetic threshold comparison, metrics API | Larger held-out evaluation; optional ML/LLM deliberately not implemented |
| 10 | README, repeatable CLI, regression and release smoke tests | Bank-environment test, dependency approvals, full release gate and demo rehearsal |

## Final local test evidence

Python 3.13.5; all 22 unittest tests passed with optional API dependencies installed. Running with python -S (site-packages disabled): 20 passed, 2 optional API/UI HTTP tests skipped. Statement coverage measured with local coverage tooling: 435/461 statements, rounded 94%. No coverage tooling is required by the application.

Compilation (compileall), indentation checks (tabnanny) and Node JavaScript syntax check passed. Manual module-boundary and authorization review performed. Dedicated formatter/linter was not available; full PEP 8 compliance is not certified. Actual browser navigation failed because Chromium returned ERR_BLOCKED_BY_ADMINISTRATOR; HTTP integration is verified, browser interactions are not.

CLI: T009 mean 314000 paise, median 300000, MAD 150000, ratio 63.6943; B009 exposure via T006, not a confirmed designation; CLARIFY Q1 -> ESCALATE -> CANCEL_SIMULATED; isolated what-if WARN; timeline revisions 1, 2, 3.

Synthetic evaluation on four scripted cases: baseline TP1 FP1 TN1 FN1; TrustLens TP2 FP1 TN1 FN0. Counts measure simulated interventions, not validated fraud detection or realized savings. Sample is illustrative, not held-out real data.

The GitHub code and fixtures were checked against the locally tested files using Git blob hashes. Public repository contains synthetic source and documentation only; do not add any restricted bank materials.

## Reproduce

python -m unittest discover -s tests -v
python -S -m unittest discover -s tests -v
python -m backend.demo
python -m backend.evaluate
python -m compileall -q backend tests
python -m tabnanny backend tests
node --check frontend/app.js
