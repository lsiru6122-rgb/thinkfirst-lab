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

CREATE TABLE IF NOT EXISTS attempt_learning (
    claim_id TEXT PRIMARY KEY REFERENCES attempts(claim_id), normalized_ast TEXT,
    cases TEXT NOT NULL, evidence TEXT NOT NULL, counted INTEGER NOT NULL, effective INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tutor_state (
    session_id TEXT PRIMARY KEY REFERENCES sessions(id), stage INTEGER NOT NULL CHECK(stage BETWEEN 1 AND 3),
    version INTEGER NOT NULL, prediction_id TEXT NOT NULL, verified INTEGER NOT NULL, cooldown_until INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS tutor_hints (
    session_id TEXT NOT NULL REFERENCES sessions(id), stage INTEGER NOT NULL,
    prediction_id TEXT NOT NULL UNIQUE, payload TEXT NOT NULL, answer TEXT NOT NULL,
    first_correct INTEGER, attempts INTEGER NOT NULL DEFAULT 0, verified_at TEXT,
    PRIMARY KEY(session_id, stage)
);
CREATE TABLE IF NOT EXISTS tutor_actions (
    session_id TEXT NOT NULL REFERENCES sessions(id), request_id TEXT NOT NULL,
    signature TEXT NOT NULL, event TEXT NOT NULL, created_at TEXT NOT NULL,
    PRIMARY KEY(session_id, request_id)
);
CREATE INDEX IF NOT EXISTS tutor_actions_by_session_time ON tutor_actions(session_id, created_at, request_id);
CREATE TABLE IF NOT EXISTS scores (
    session_id TEXT PRIMARY KEY REFERENCES sessions(id), factors TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS classrooms (
    id TEXT PRIMARY KEY, scope TEXT NOT NULL, name TEXT NOT NULL, invite_hash TEXT UNIQUE,
    UNIQUE(scope, name)
);
CREATE TABLE IF NOT EXISTS class_choices (
    actor_id TEXT PRIMARY KEY REFERENCES actors(id), class_id TEXT NOT NULL REFERENCES classrooms(id)
);
CREATE TABLE IF NOT EXISTS session_classes (
    session_id TEXT PRIMARY KEY REFERENCES sessions(id), class_id TEXT NOT NULL REFERENCES classrooms(id)
);
CREATE TABLE IF NOT EXISTS classroom_actions (
    actor_id TEXT NOT NULL REFERENCES actors(id), request_id TEXT NOT NULL,
    signature TEXT NOT NULL, result TEXT NOT NULL,
    PRIMARY KEY(actor_id, request_id)
);
CREATE INDEX IF NOT EXISTS session_classes_by_class ON session_classes(class_id, session_id);
CREATE INDEX IF NOT EXISTS actors_by_class ON actors(class_id, role);
