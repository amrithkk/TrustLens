# Requirements and dataset contract
R1 ingestion, features, replay, detection; R2 reasoning; R3 detection and reasoning;
R4 assessment and storage; R5 API and storage; R6 datasets, evidence and snapshots;
R7 review and policy; R8 screening and graph; R9 questions and policy.
Tests live in tests/; official dataset schema, package approvals and policy are unresolved.

Local synthetic CSV contract: transaction_id,timestamp,sender_id,receiver_id,amount,currency,status,description; optional available_at. INR paise only. Entity CSV: entity_id,name. Sanctions CSV: sanction_id,entity_id,entity_name. Imported sanctions IDs are untrusted unless independently mapped; name-only matches remain potential. Uploaded data is local, never committed. Invalid payments are quarantined by row number without retaining rejected contents. Dataset IDs are content hashes and imported transaction IDs are namespaced. One observed row per transaction; lifecycle joins and real identity mapping require organizer data.

Scenarios: normal, sparse history, high legitimate payment, reported impersonation, direct mapped sanctions, name candidate, exposure-only, missing ID, malformed CSV, duplicate, stale revision, skip, completed payment, forbidden override, historical reconstruction, counterfactual, offline runtime.
