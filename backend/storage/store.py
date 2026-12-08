import sqlite3
from backend.config import canonical
from backend.security.access import authorize

class Store:
    def __init__(self, path=":memory:"):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS cases(id TEXT PRIMARY KEY, owner TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS snapshots(case_id TEXT REFERENCES cases(id), revision INTEGER, payload TEXT NOT NULL, PRIMARY KEY(case_id,revision));
        CREATE TABLE IF NOT EXISTS audit(event_id TEXT PRIMARY KEY, case_id TEXT REFERENCES cases(id), revision INTEGER NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL);
        CREATE TRIGGER IF NOT EXISTS no_snapshot_update BEFORE UPDATE ON snapshots BEGIN SELECT RAISE(ABORT,'immutable snapshot'); END;
        CREATE TRIGGER IF NOT EXISTS no_snapshot_delete BEFORE DELETE ON snapshots BEGIN SELECT RAISE(ABORT,'immutable snapshot'); END;
        CREATE TRIGGER IF NOT EXISTS no_audit_update BEFORE UPDATE ON audit BEGIN SELECT RAISE(ABORT,'immutable audit'); END;
        CREATE TRIGGER IF NOT EXISTS no_audit_delete BEFORE DELETE ON audit BEGIN SELECT RAISE(ABORT,'immutable audit'); END;
        """)
    def append(self, actor, case_id, owner, revision, payload, event_id, action="assess"):
        authorize(actor, action, owner)
        with self.db:
            self.db.execute("INSERT OR IGNORE INTO cases VALUES(?,?)", (case_id,owner))
            actual = self.db.execute("SELECT owner FROM cases WHERE id=?", (case_id,)).fetchone()[0]
            if actual != owner:
                raise PermissionError("owner mismatch")
            last = self.db.execute("SELECT COALESCE(MAX(revision),0) FROM snapshots WHERE case_id=?", (case_id,)).fetchone()[0]
            if revision != last+1:
                raise ValueError("stale revision")
            self.db.execute("INSERT INTO snapshots VALUES(?,?,?)", (case_id,revision,canonical(payload)))
            self.db.execute("INSERT INTO audit VALUES(?,?,?,?,?)", (event_id,case_id,revision,actor.user_id,action))
    def owner(self, case_id):
        row = self.db.execute("SELECT owner FROM cases WHERE id=?", (case_id,)).fetchone()
        if row is None:
            raise KeyError(case_id)
        return row[0]
    def timeline(self, actor, case_id):
        import json
        authorize(actor,"timeline",self.owner(case_id))
        return [json.loads(row[0]) for row in self.db.execute("SELECT payload FROM snapshots WHERE case_id=? ORDER BY revision",(case_id,))]
    def latest(self, actor, case_id):
        import json
        owner = self.owner(case_id)
        authorize(actor,"read_customer" if actor.role=="customer" else "read",owner)
        row = self.db.execute("SELECT payload FROM snapshots WHERE case_id=? ORDER BY revision DESC LIMIT 1",(case_id,)).fetchone()
        payload = json.loads(row[0])
        if actor.role=="customer":
            return {k: payload[k] for k in ("transaction_id","revision","customer_question","customer_message") if k in payload}
        return payload
