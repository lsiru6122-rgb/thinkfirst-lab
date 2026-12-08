CREATE TABLE IF NOT EXISTS actors (
    id TEXT PRIMARY KEY, token_hash TEXT UNIQUE, role TEXT NOT NULL, class_id TEXT NOT NULL,
    expires REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY, owner TEXT NOT NULL REFERENCES actors(id),
    create_id TEXT NOT NULL, problem_id TEXT NOT NULL, problem_version INTEGER NOT NULL,
    starter_ast TEXT NOT NULL, started_at TEXT NOT NULL, completed_at TEXT,
    UNIQUE(owner, create_id)
);
CREATE TABLE IF NOT EXISTS attempts (
    claim_id TEXT PRIMARY KEY, session_id TEXT NOT NULL REFERENCES sessions(id),
    request_id TEXT NOT NULL, mode TEXT NOT NULL, signature TEXT NOT NULL, code_hash TEXT NOT NULL,
    started REAL NOT NULL, ast_hash TEXT, finished_at TEXT, summary TEXT,
    UNIQUE(session_id, request_id)
);
CREATE INDEX IF NOT EXISTS attempts_by_session ON attempts(session_id, finished_at);
CREATE INDEX IF NOT EXISTS sessions_by_owner ON sessions(owner, started_at);
