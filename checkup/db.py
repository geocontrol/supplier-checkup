import json
import sqlite3
from datetime import date, datetime, timedelta, timezone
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


# R2.1 audit log. Kept outside SCHEMA so existing demo databases gain it on start.
# Append-only: triggers refuse UPDATE and DELETE. Only the monthly 12-month prune
# (R1.2, prune_audit below) removes rows, by dropping the delete trigger inside its
# own audited transaction and putting it back before that transaction commits.
AUDIT_NO_DELETE = """CREATE TRIGGER IF NOT EXISTS audit_no_delete BEFORE DELETE ON audit
    BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;"""
AUDIT_RETENTION_DAYS = 365
AUDIT_SCHEMA = """
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY,
    at TEXT NOT NULL,              -- UTC
    actor TEXT NOT NULL,           -- demo role, e.g. 'supplier:1' (no sign-in yet)
    on_behalf_of TEXT,
    action TEXT NOT NULL,          -- create | update | delete | reset | seed
    record_type TEXT NOT NULL,
    record_id TEXT,
    before TEXT, after TEXT,       -- JSON, sensitive values masked
    ip TEXT,
    outcome TEXT NOT NULL DEFAULT 'ok'
);
CREATE INDEX IF NOT EXISTS audit_record ON audit(record_type, record_id);
CREATE TRIGGER IF NOT EXISTS audit_no_update BEFORE UPDATE ON audit
    BEGIN SELECT RAISE(ABORT, 'audit log is append-only'); END;
""" + AUDIT_NO_DELETE + "\n"

# "Check your plans" (checkup/plancheck.py). Only the report and file metadata are kept,
# never document text. Kept outside SCHEMA so existing demo databases gain it on start.
PLAN_SCHEMA = """
CREATE TABLE IF NOT EXISTS plan_checks (
    id INTEGER PRIMARY KEY,
    charity_id INTEGER NOT NULL REFERENCES charities(id),
    created_at TEXT NOT NULL,      -- UTC
    delete_after TEXT NOT NULL,    -- UTC, created_at + 365 days (docs/retention.md)
    files_json TEXT NOT NULL,      -- [{name, kind, bytes}], never content
    report_json TEXT NOT NULL,
    model TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS plan_checks_charity ON plan_checks(charity_id);
"""
PLAN_CHECK_DAYS = 365

# Organisation profile (checkup/profile.py): what a charity confirms about itself so Plan Check
# fits its size and its data. One row per charity, replaced on edit; every change is audited.
PROFILE_SCHEMA = """
CREATE TABLE IF NOT EXISTS org_profiles (
    charity_id INTEGER PRIMARY KEY REFERENCES charities(id),
    profile_json TEXT NOT NULL,    -- answers as option ids; one free-text answer, asked without names
    updated_at TEXT NOT NULL       -- UTC; shown as "last confirmed"
);
"""

RIVERSIDE_PROFILE = {
    "legal_form": "cio", "nations": ["england_wales"], "income_band": "100k_1m", "staff": 12, "volunteers": 80,
    "activities": "A community food bank: emergency food parcels, a weekly community café and referrals to "
                  "debt and benefits advice for local families.",
    "data_held": ["contacts", "donors", "clients", "health", "staff_records"],
    "systems": ["microsoft_365", "shared_files", "website", "online_payments", "own_devices", "messaging"],
    "it_support": "mixed",
}

MASKED = {"contact_email"}


def mask_email(v: str | None) -> str | None:
    if not v or "@" not in v:
        return v
    local, domain = v.split("@", 1)
    return f"{local[:1]}***@{domain}"


def _clean(d: dict | None) -> str | None:
    if d is None:
        return None
    return json.dumps({k: (mask_email(v) if k in MASKED else v) for k, v in d.items()}, sort_keys=True)


def utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def audit(conn: sqlite3.Connection, actor: str, action: str, record_type: str, record_id=None,
          before: dict | None = None, after: dict | None = None, ip: str | None = None,
          on_behalf_of: str | None = None, outcome: str = "ok", at: str | None = None) -> None:
    """Write one audit entry. Call it on the same connection, before commit, as the change itself."""
    conn.execute(
        "INSERT INTO audit (at, actor, on_behalf_of, action, record_type, record_id, before, after, ip, outcome) "
        "VALUES (?,?,?,?,?,?,?,?,?,?)",
        (at or utcnow(), actor, on_behalf_of, action, record_type,
         None if record_id is None else str(record_id), _clean(before), _clean(after), ip, outcome),
    )


def clear_uploads() -> int:
    """R1.3: resetting demo data clears the file store too."""
    n = 0
    for f in UPLOAD_DIR.glob("*"):
        if f.is_file():
            f.unlink()
            n += 1
    return n


def sweep_orphans(conn: sqlite3.Connection, now: datetime | None = None, grace_hours: int = 24) -> int:
    """R1.3: delete uploaded files no evidence row points to, after a 24-hour grace period.
    Safe to run twice. The audit entry records a count, never file names."""
    now = now or datetime.now(timezone.utc)
    referenced = {r[0] for r in conn.execute("SELECT stored_name FROM evidence WHERE stored_name IS NOT NULL")}
    cutoff = now.timestamp() - grace_hours * 3600
    n = 0
    for f in UPLOAD_DIR.glob("*"):
        if f.is_file() and f.name not in referenced and f.stat().st_mtime < cutoff:
            f.unlink()
            n += 1
    if n:
        audit(conn, "system", "delete", "upload_file", after={"orphans_deleted": n, "reason": "orphan: 24 hours"},
              at=_utc_iso(now))
    return n


def sweep_plan_checks(conn: sqlite3.Connection, now: datetime | None = None) -> int:
    """R1.1: hard-delete plan checks past their 12-month retention. Safe to run twice.
    The audit entry records a count, never content."""
    stamp = _utc_iso(now or datetime.now(timezone.utc))
    n = conn.execute("DELETE FROM plan_checks WHERE delete_after < ?", (stamp,)).rowcount
    if n:
        audit(conn, "system", "delete", "plan_check", after={"expired_deleted": n, "reason": "retention: 12 months"},
              at=stamp)
    return n


def prune_audit(conn: sqlite3.Connection, now: datetime | None = None) -> int:
    """R1.2: hard-delete audit entries older than 12 months. Runs monthly (checkup/scheduler.py).

    The only way rows leave the append-only log. In one transaction: drop the delete trigger,
    delete the old rows, put the trigger back, and write one audit entry with the count and
    cut-off. If anything fails, the rollback brings back the trigger and every row.
    The entry is written even when nothing was old enough, so the schedule can read when the
    prune last ran after a restart (latest_audit_prune). Answer history older than the cut-off
    goes with it, as docs/retention.md intends."""
    now = now or datetime.now(timezone.utc)
    stamp = _utc_iso(now)
    cutoff = _utc_iso(now - timedelta(days=AUDIT_RETENTION_DAYS))
    # Python's sqlite3 doesn't open a transaction before DDL, so a bare DROP TRIGGER would
    # commit on its own. Open one first, so the drop rolls back with everything else.
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
    old = conn.execute("SELECT COUNT(*) FROM audit WHERE at < ?", (cutoff,)).fetchone()[0]
    n = 0
    if old:
        conn.execute("DROP TRIGGER audit_no_delete")
        n = conn.execute("DELETE FROM audit WHERE at < ?", (cutoff,)).rowcount
        conn.execute(AUDIT_NO_DELETE)
    audit(conn, "system", "delete", "audit", after={"pruned": n, "cutoff": cutoff, "reason": "retention: 12 months"},
          at=stamp)
    return n


def latest_audit_prune(conn: sqlite3.Connection) -> datetime | None:
    """When the audit prune last ran, from its own audit entry. None if it never has (or that
    entry has itself been pruned, after more than a year without a prune)."""
    at = conn.execute("SELECT MAX(at) FROM audit WHERE actor = 'system' AND action = 'delete' "
                      "AND record_type = 'audit'").fetchone()[0]
    return datetime.fromisoformat(at) if at else None


def _utc_iso(t: datetime) -> str:
    """The same shape as utcnow(), so string comparisons with stored UTC times hold."""
    return t.astimezone(timezone.utc).isoformat(timespec="seconds")


def run_sweep(sweep, now: datetime | None = None) -> int:
    """Run one sweep in its own transaction, deletes and audit entry together (R2.1).
    Used by the daily schedule (checkup/scheduler.py)."""
    conn = connect()
    try:
        with conn:
            return sweep(conn, now)
    finally:
        conn.close()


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
    files_cleared = 0
    if reset:
        if DB_PATH.exists():
            DB_PATH.unlink()
        files_cleared = clear_uploads()
    fresh = not DB_PATH.exists()
    with connect() as conn:
        if fresh:
            conn.executescript(SCHEMA)
        conn.executescript(AUDIT_SCHEMA)
        conn.executescript(PLAN_SCHEMA)
        conn.executescript(PROFILE_SCHEMA)
        if "profile_json" not in {r["name"] for r in conn.execute("PRAGMA table_info(plan_checks)")}:
            # the profile as it was when the check ran, so a report can say what it was based on
            conn.execute("ALTER TABLE plan_checks ADD COLUMN profile_json TEXT")
        sync_baseline(conn)
        if fresh:
            seed(conn)
            if reset:
                # the old log went with the old database; the new one starts by saying so
                audit(conn, "demo", "reset", "demo_data", after={"files_deleted": files_cleared})
        swept = sweep_orphans(conn)
        if swept:
            print(f"orphan sweep: deleted {swept} file(s)")
        expired = sweep_plan_checks(conn)
        if expired:
            print(f"plan check sweep: deleted {expired} expired report(s)")


def migrate_open_trust(conn: sqlite3.Connection) -> None:
    """Open trust layer columns (docs/open-trust.md). Publishing is opt-in, per organisation."""
    sup = {r["name"] for r in conn.execute("PRAGMA table_info(suppliers)")}
    for col, decl in [("regions", "TEXT"), ("published_at", "TEXT"), ("licence_accepted_at", "TEXT"),
                      ("self_signed_up", "INTEGER NOT NULL DEFAULT 0")]:
        if col not in sup:
            conn.execute(f"ALTER TABLE suppliers ADD COLUMN {col} {decl}")
    cha = {r["name"] for r in conn.execute("PRAGMA table_info(charities)")}
    for col, decl in [("trust_published_at", "TEXT"), ("trust_names_suppliers", "INTEGER NOT NULL DEFAULT 0")]:
        if col not in cha:
            conn.execute(f"ALTER TABLE charities ADD COLUMN {col} {decl}")


def sync_baseline(conn: sqlite3.Connection) -> None:
    """Bring the baseline question bank in a database up to date with questions.py.

    Runs on every start, so edits and new questions reach an existing demo
    database without a reset. Matches on key; databases from before keys
    existed are matched once on the question text.
    """
    migrate_open_trust(conn)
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
    migrate_open_trust(conn)
    conn.execute("UPDATE suppliers SET regions = 'London, South East England', published_at = ?, "
                 "licence_accepted_at = ? WHERE id = 1", (ts, ts))
    conn.execute("UPDATE suppliers SET regions = 'UK-wide' WHERE id = 2")
    conn.execute(
        "INSERT INTO suppliers (id, name, services, contact_email, regions, published_at, licence_accepted_at, self_signed_up) "
        "VALUES (3, 'Oakfield Digital Co-op', 'Managed IT, Google Workspace, cyber training', 'hello@oakfield.example', "
        "'Wales, North West England', ?, ?, 1)", (ts, ts))
    conn.execute("INSERT INTO evidence (supplier_id, kind, title, ref, issued, expires, uploaded_at) VALUES "
                 "(3, 'cyber_essentials_plus', 'Cyber Essentials Plus', 'DEMO-CEP-20931', ?, ?, ?)",
                 (str(today - timedelta(days=90)), str(today + timedelta(days=275)), ts))
    for qid, body in {2: "Yes, Cyber Essentials Plus (DEMO-CEP-20931), independently tested in September.",
                      4: "2-step verification is enforced on every Google Workspace account we manage."}.items():
        conn.execute("INSERT INTO answers (supplier_id, question_id, charity_id, body, answered_at) "
                     "VALUES (3,?,NULL,?,?)", (qid, body, ts))
    conn.execute("UPDATE charities SET trust_published_at = ? WHERE id = 1", (ts,))
    # Riverside has filled in its profile; Hollybrook hasn't yet, so the demo shows both paths
    conn.execute("INSERT INTO org_profiles VALUES (1, ?, ?)", (json.dumps(RIVERSIDE_PROFILE), utcnow()))
    audit(conn, "charity:1", "create", "org_profile", 1, after=RIVERSIDE_PROFILE)
    audit(conn, "demo", "seed", "demo_data", after={"charities": 2, "suppliers": 3})
    # The backups answer has a history: Larkspur first answered in the summer, then
    # added its restore testing when the demo starts. Charities can see the earlier version.
    earlier = datetime.now(timezone.utc) - timedelta(days=150)
    first_backup = "We back up nightly to a separate cloud tenant."
    for qid, body in baseline.items():
        aid = conn.execute(
            "INSERT INTO answers (supplier_id, question_id, charity_id, body, answered_at) VALUES (1,?,NULL,?,?)",
            (qid, body, ts),
        ).lastrowid
        if qid == 1:
            audit(conn, "supplier:1", "create", "answer", aid, after={"body": first_backup},
                  at=earlier.isoformat(timespec="seconds"))
            audit(conn, "supplier:1", "update", "answer", aid,
                  before={"body": first_backup}, after={"body": body})
        else:
            audit(conn, "supplier:1", "create", "answer", aid, after={"body": body})
    conn.executemany(
        "INSERT INTO requests VALUES (?,?,?,?)",
        [(1, 1, q, ts) for q in (1, 2, 4, 10, 3, 7)],
    )
