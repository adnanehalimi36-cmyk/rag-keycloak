"""Journal des accès (F6) : utilisateur, question, documents utilisés, décision.

Double écriture : SQLite (requêtes d'audit) et JSONL (lecture simple, archivage).
Le journal contient les identifiants des documents RETIRÉS par le filtrage : il est
réservé aux administrateurs et n'est jamais exposé dans l'interface utilisateur.
"""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS access_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    request_id TEXT NOT NULL,
    username TEXT NOT NULL,
    subject TEXT,
    roles TEXT,
    clearance INTEGER,
    question TEXT NOT NULL,
    strategy TEXT NOT NULL,
    candidates INTEGER,
    removed_doc_ids TEXT,
    context_doc_ids TEXT,
    guard_violations TEXT,
    decision TEXT NOT NULL,
    latency_ms REAL,
    model TEXT
);
CREATE INDEX IF NOT EXISTS idx_access_user ON access_log(username);
CREATE INDEX IF NOT EXISTS idx_access_decision ON access_log(decision);
"""


class AuditLog:
    def __init__(self, log_dir: Path):
        log_dir.mkdir(parents=True, exist_ok=True)
        self.jsonl_path = log_dir / "access_log.jsonl"
        self.db_path = log_dir / "access_log.sqlite"
        self._lock = threading.Lock()
        self._db = sqlite3.connect(self.db_path, check_same_thread=False)
        self._db.execute("PRAGMA journal_mode=WAL")
        self._db.executescript(SCHEMA)

    def record(self, **entry) -> dict:
        entry = {"ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"), **entry}
        row = {k: (json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v)
               for k, v in entry.items()}
        cols = ["ts", "request_id", "username", "subject", "roles", "clearance", "question", "strategy",
                "candidates", "removed_doc_ids", "context_doc_ids", "guard_violations", "decision",
                "latency_ms", "model"]
        with self._lock:
            self._db.execute(f"INSERT INTO access_log ({','.join(cols)}) VALUES ({','.join('?' * len(cols))})",
                             [row.get(c) for c in cols])
            self._db.commit()
            with open(self.jsonl_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return entry

    def recent(self, limit: int = 50, username: str | None = None) -> list[dict]:
        q = "SELECT * FROM access_log"
        args: list = []
        if username:
            q += " WHERE username = ?"
            args.append(username)
        q += " ORDER BY id DESC LIMIT ?"
        args.append(limit)
        with self._lock:
            cur = self._db.execute(q, args)
            names = [c[0] for c in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]
