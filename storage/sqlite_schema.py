SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    file_type TEXT,
    status TEXT DEFAULT 'pending',
    file_path TEXT,
    created_at TEXT,
    updated_at TEXT
);

CREATE TABLE IF NOT EXISTS ingestion_tasks (
    doc_id TEXT PRIMARY KEY,
    step TEXT,
    progress INTEGER DEFAULT 0,
    error TEXT
);

CREATE TABLE IF NOT EXISTS audit_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    action TEXT,
    target_id TEXT,
    detail TEXT,
    created_at TEXT
);
"""

MIGRATE_LEGACY_DOCUMENTS_SQL = """
INSERT OR IGNORE INTO documents (
    id, filename, file_type, status, file_path, created_at, updated_at
)
SELECT
    doc_id,
    filename,
    NULL,
    'completed',
    NULL,
    upload_time,
    upload_time
FROM documents_legacy
"""
