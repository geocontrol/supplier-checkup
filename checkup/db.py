import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from .questions import BASELINE_QUESTIONS

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DB_PATH = DATA_DIR / "checkup.db"
UPLOAD_DIR = DATA_DIR / "uploads"

SCHEMA = """
CREATE TABLE charities (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, reg_no TEXT, size TEXT
);
CREATE TABLE suppliers (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, services TEXT, contact_email TEXT
);
CREATE TABLE links (
    charity_id INTEGER NOT NULL REFERENCES charities(id),
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    services TEXT,
    added_at TEXT NOT NULL,
    PRIMARY KEY (charity_id, supplier_id)
);
CREATE TABLE evidence (
    id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    kind TEXT NOT NULL, title TEXT, ref TEXT,
    issued TEXT, expires TEXT,
    filename TEXT, stored_name TEXT,
    uploaded_at TEXT NOT NULL
);
CREATE TABLE questions (
    id INTEGER PRIMARY KEY,
    key TEXT UNIQUE,  -- baseline questions only
    topic TEXT NOT NULL, text TEXT NOT NULL,
    why TEXT, good TEXT, red TEXT, ncsc TEXT,
    raised_by INTEGER REFERENCES charities(id),
    created_at TEXT NOT NULL
);
-- charity_id NULL = the supplier's shared baseline answer
CREATE TABLE answers (
    id INTEGER PRIMARY KEY,
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    question_id INTEGER NOT NULL REFERENCES questions(id),
    charity_id INTEGER REFERENCES charities(id),
    body TEXT NOT NULL,
    answered_at TEXT NOT NULL
);
CREATE UNIQUE INDEX answers_one ON answers(supplier_id, question_id, IFNULL(charity_id, 0));
CREATE TABLE requests (
    charity_id INTEGER NOT NULL REFERENCES charities(id),
    supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
    question_id INTEGER NOT NULL REFERENCES questions(id),
    created_at TEXT NOT NULL,
    PRIMARY KEY (charity_id, supplier_id, question_id)
);
-- a charity's private view of an answer
CREATE TABLE assessments (
    charity_id INTEGER NOT NULL, supplier_id INTEGER NOT NULL, question_id INTEGER NOT NULL,
    verdict TEXT NOT NULL CHECK (verdict IN ('good', 'unsure', 'concern')),
    note TEXT,
    PRIMARY KEY (charity_id, supplier_id, question_id)
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init(reset: bool = False) -> None:
    DATA_DIR.mkdir(exist_ok=True)
    UPLOAD_DIR.mkdir(exist_ok=True)
    if reset and DB_PATH.exists():
        DB_PATH.unlink()
    fresh = not DB_PATH.exists()
    with connect() as conn:
        if fresh:
            conn.executescript(SCHEMA)
        sync_baseline(conn)
        if fresh:
            seed(conn)


def sync_baseline(conn: sqlite3.Connection) -> None:
    """Bring the baseline question bank in a database up to date with questions.py.

    Runs on every start, so edits and new questions reach an existing demo
    database without a reset. Matches on key; databases from before keys
    existed are matched once on the question text.
    """
    cols = {r["name"] for r in conn.execute("PRAGMA table_info(questions)")}
    if "key" not in cols:
        conn.execute("ALTER TABLE questions ADD COLUMN key TEXT")
        conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS questions_key ON questions(key)")
    if "ncsc" not in cols:
        conn.execute("ALTER TABLE questions ADD COLUMN ncsc TEXT")
    for q in BASELINE_QUESTIONS:
        conn.execute(
            "UPDATE questions SET key = ? WHERE key IS NULL AND raised_by IS NULL AND text = ?",
            (q["key"], q["text"]),
        )
        fields = (q["topic"], q["text"], q["why"], q["good"], q["red"], q["ncsc"])
        updated = conn.execute(
            "UPDATE questions SET topic = ?, text = ?, why = ?, good = ?, red = ?, ncsc = ? WHERE key = ?",
            (*fields, q["key"]),
        ).rowcount
        if not updated:
            conn.execute(
                "INSERT INTO questions (topic, text, why, good, red, ncsc, key, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (*fields, q["key"], now()),
            )


def seed(conn: sqlite3.Connection) -> None:
    """Entirely fictional organisations: no real data, per hack day rules."""
    ts = now()
    conn.executemany(
        "INSERT INTO charities (id, name, reg_no, size) VALUES (?,?,?,?)",
        [
            (1, "Riverside Community Food Bank", "DEMO-0001", "12 staff, 80 volunteers"),
            (2, "Hollybrook Youth Trust", "DEMO-0002", "5 staff, 30 volunteers"),
        ],
    )
    conn.executemany(
        "INSERT INTO suppliers (id, name, services, contact_email) VALUES (?,?,?,?)",
        [
            (1, "Larkspur IT Support", "Managed IT, Microsoft 365, backups", "help@larkspur.example"),
            (2, "Copperbeech Cloud", "Website and donor database hosting", "support@copperbeech.example"),
        ],
    )
    conn.executemany(
        "INSERT INTO links VALUES (?,?,?,?)",
        [
            (1, 1, "Managed IT and Microsoft 365", ts),
            (1, 2, "Website hosting", ts),
            (2, 1, "Managed IT", ts),
        ],
    )
    today = date.today()
    conn.executemany(
        "INSERT INTO evidence (supplier_id, kind, title, ref, issued, expires, uploaded_at) VALUES (?,?,?,?,?,?,?)",
        [
            (1, "cyber_essentials", "Cyber Essentials certificate", "DEMO-CE-48213",
             str(today - timedelta(days=200)), str(today + timedelta(days=165)), ts),
            (1, "backup_test", "Quarterly backup restore test", None,
             str(today - timedelta(days=150)), str(today - timedelta(days=60)), ts),
            (2, "iso27001", "ISO 27001 certificate", "DEMO-ISO-7731",
             str(today - timedelta(days=700)), str(today + timedelta(days=30)), ts),
        ],
    )
    # Larkspur has already answered some baseline questions (for Riverside, originally)
    baseline = {
        1: "We back up nightly to a separate cloud tenant with 30-day retention. Our last full restore test was in the summer; we're due another.",
        2: "Yes, Cyber Essentials (certificate DEMO-CE-48213), covering our managed service platform and client devices.",
        4: "MFA is enforced on all Microsoft 365 accounts we manage, including our own admin accounts.",
        10: "You own your Microsoft 365 tenant and domain. We hold delegated admin access only, and our contract includes a 30-day handover plan.",
    }
    for qid, body in baseline.items():
        conn.execute(
            "INSERT INTO answers (supplier_id, question_id, charity_id, body, answered_at) VALUES (1,?,NULL,?,?)",
            (qid, body, ts),
        )
    conn.executemany(
        "INSERT INTO requests VALUES (?,?,?,?)",
        [(1, 1, q, ts) for q in (1, 2, 4, 10, 3, 7)],
    )
