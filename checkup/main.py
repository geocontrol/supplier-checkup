import re
import uuid
from collections import OrderedDict
from datetime import date
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup

from . import db
from .questions import EVIDENCE_KINDS, NCSC_SUPPLIER_QUESTIONS_URL

HERE = Path(__file__).resolve().parent
MAX_UPLOAD = 10 * 1024 * 1024
EXPIRING_DAYS = 60
KIND_LABELS = dict(EVIDENCE_KINDS)

app = FastAPI(title="Supplier Check-Up")
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.globals["ncsc_url"] = NCSC_SUPPLIER_QUESTIONS_URL
db.init()


def render(request: Request, name: str, **ctx):
    with db.connect() as conn:
        ctx["nav_charities"] = conn.execute("SELECT id, name FROM charities ORDER BY id").fetchall()
        ctx["nav_suppliers"] = conn.execute("SELECT id, name FROM suppliers ORDER BY id").fetchall()
    ctx["kind_labels"] = KIND_LABELS
    return templates.TemplateResponse(request, name, ctx)


def back(url: str) -> RedirectResponse:
    return RedirectResponse(url, status_code=303)


def one(conn, sql, *args):
    row = conn.execute(sql, args).fetchone()
    if row is None:
        raise HTTPException(404)
    return row


def evidence_status(expires: str | None) -> str:
    if not expires:
        return "valid"
    days = (date.fromisoformat(expires) - date.today()).days
    if days < 0:
        return "expired"
    if days <= EXPIRING_DAYS:
        return "expiring"
    return "valid"


def supplier_evidence(conn, sid: int) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM evidence WHERE supplier_id = ? ORDER BY expires IS NULL, expires", (sid,)
    ).fetchall()
    return [dict(r, status=evidence_status(r["expires"]), label=KIND_LABELS.get(r["kind"], r["kind"])) for r in rows]


def charity_questions(conn, cid: int, sid: int) -> list[dict]:
    """Every question in the shared bank, as this charity sees it for this supplier.

    A charity sees its own tailored answer if the supplier gave one, otherwise
    the supplier's shared baseline answer.
    """
    rows = conn.execute(
        """
        SELECT q.*, c.name AS raised_by_name,
               COALESCE(ca.body, ba.body) AS answer,
               CASE WHEN ca.id IS NOT NULL THEN 'charity'
                    WHEN ba.id IS NOT NULL THEN 'baseline' END AS scope,
               COALESCE(ca.answered_at, ba.answered_at) AS answered_at,
               r.created_at AS requested_at,
               a.verdict, a.note,
               (SELECT COUNT(*) FROM requests r2
                 WHERE r2.supplier_id = :sid AND r2.question_id = q.id) AS askers
        FROM questions q
        LEFT JOIN charities c ON c.id = q.raised_by
        LEFT JOIN answers ba ON ba.supplier_id = :sid AND ba.question_id = q.id AND ba.charity_id IS NULL
        LEFT JOIN answers ca ON ca.supplier_id = :sid AND ca.question_id = q.id AND ca.charity_id = :cid
        LEFT JOIN requests r ON r.charity_id = :cid AND r.supplier_id = :sid AND r.question_id = q.id
        LEFT JOIN assessments a ON a.charity_id = :cid AND a.supplier_id = :sid AND a.question_id = q.id
        ORDER BY q.id
        """,
        {"cid": cid, "sid": sid},
    ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["state"] = "answered" if d["answer"] else ("waiting" if d["requested_at"] else "not_asked")
        # answered before this charity ever asked: the shared-baseline payoff
        d["shared_win"] = bool(d["answer"]) and d["scope"] == "baseline" and (
            not d["requested_at"] or d["answered_at"] < d["requested_at"]
        )
        out.append(d)
    return out


def summary(questions: list[dict], evidence: list[dict]) -> dict:
    statuses = [e["status"] for e in evidence]
    kinds = {e["kind"] for e in evidence if e["status"] != "expired"}
    return {
        "answered": sum(q["state"] == "answered" for q in questions),
        "waiting": sum(q["state"] == "waiting" for q in questions),
        "total": len(questions),
        "concerns": sum(q["verdict"] == "concern" for q in questions),
        "valid": statuses.count("valid"),
        "expiring": statuses.count("expiring"),
        "expired": statuses.count("expired"),
        "has_cyber_essentials": bool(kinds & {"cyber_essentials", "cyber_essentials_plus"}),
        "has_backup_test": "backup_test" in kinds,
    }


def request_baseline(conn, cid: int, sid: int) -> None:
    conn.execute(
        """INSERT OR IGNORE INTO requests
           SELECT ?, ?, id, ? FROM questions WHERE raised_by IS NULL""",
        (cid, sid, db.now()),
    )


# ---------- public pages ----------

@app.get("/")
def home(request: Request):
    with db.connect() as conn:
        stats = {
            "charities": conn.execute("SELECT COUNT(*) FROM charities").fetchone()[0],
            "suppliers": conn.execute("SELECT COUNT(*) FROM suppliers").fetchone()[0],
            "answers": conn.execute("SELECT COUNT(*) FROM answers").fetchone()[0],
            "evidence": conn.execute("SELECT COUNT(*) FROM evidence").fetchone()[0],
        }
    return render(request, "home.html", stats=stats)


@app.get("/guide")
def guide(request: Request):
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT q.*, c.name AS raised_by_name FROM questions q "
            "LEFT JOIN charities c ON c.id = q.raised_by ORDER BY q.id"
        ).fetchall()
    topics: OrderedDict[str, list] = OrderedDict()
    for r in rows:
        topics.setdefault(r["topic"], []).append(r)
    return render(request, "guide.html", topics=topics)


@app.get("/how-it-works")
def how_it_works(request: Request):
    # Diagrams are generated by tools/diagrams.py and inlined so they follow the page's light/dark colours.
    diagrams = {p.stem: Markup(p.read_text(encoding="utf-8"))
                for p in sorted((HERE / "static" / "diagrams").glob("*.svg"))}
    return render(request, "how.html", d=diagrams)


@app.post("/reset")
def reset():
    db.init(reset=True)
    return back("/")


# ---------- charity side ----------

@app.get("/c/{cid}")
def charity_home(request: Request, cid: int):
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        links = conn.execute(
            "SELECT s.*, l.services AS used_for FROM links l JOIN suppliers s ON s.id = l.supplier_id "
            "WHERE l.charity_id = ? ORDER BY s.name",
            (cid,),
        ).fetchall()
        suppliers = []
        for s in links:
            ev = supplier_evidence(conn, s["id"])
            qs = charity_questions(conn, cid, s["id"])
            charities_sharing = conn.execute(
                "SELECT COUNT(*) FROM links WHERE supplier_id = ?", (s["id"],)
            ).fetchone()[0]
            suppliers.append({"s": s, "sum": summary(qs, ev), "sharing": charities_sharing})
        others = conn.execute(
            "SELECT * FROM suppliers WHERE id NOT IN (SELECT supplier_id FROM links WHERE charity_id = ?) ORDER BY name",
            (cid,),
        ).fetchall()
    return render(request, "charity.html", charity=charity, suppliers=suppliers, others=others)


@app.post("/c/{cid}/suppliers")
def add_supplier(
    cid: int,
    supplier_id: int | None = Form(None),
    name: str = Form(""),
    contact_email: str = Form(""),
    services: str = Form(""),
):
    with db.connect() as conn:
        one(conn, "SELECT id FROM charities WHERE id = ?", cid)
        if supplier_id is None:
            if not name.strip():
                raise HTTPException(400, "Supplier name required")
            sid = conn.execute(
                "INSERT INTO suppliers (name, services, contact_email) VALUES (?,?,?)",
                (name.strip(), services.strip(), contact_email.strip()),
            ).lastrowid
        else:
            sid = one(conn, "SELECT id FROM suppliers WHERE id = ?", supplier_id)["id"]
        conn.execute(
            "INSERT OR IGNORE INTO links VALUES (?,?,?,?)", (cid, sid, services.strip(), db.now())
        )
        request_baseline(conn, cid, sid)
    return back(f"/c/{cid}/s/{sid}")


@app.get("/c/{cid}/s/{sid}")
def charity_supplier(request: Request, cid: int, sid: int):
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        supplier = one(conn, "SELECT * FROM suppliers WHERE id = ?", sid)
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        ev = supplier_evidence(conn, sid)
        qs = charity_questions(conn, cid, sid)
        topics = sorted({q["topic"] for q in qs})
    return render(
        request, "charity_supplier.html",
        charity=charity, supplier=supplier, evidence=ev, questions=qs,
        sum=summary(qs, ev), topics=topics,
    )


@app.post("/c/{cid}/s/{sid}/ask")
def ask_existing(cid: int, sid: int, question_id: int = Form(...)):
    with db.connect() as conn:
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        conn.execute(
            "INSERT OR IGNORE INTO requests VALUES (?,?,?,?)", (cid, sid, question_id, db.now())
        )
    return back(f"/c/{cid}/s/{sid}#q{question_id}")


@app.post("/c/{cid}/s/{sid}/ask-new")
def ask_new(cid: int, sid: int, text: str = Form(...), topic: str = Form("Other")):
    if not text.strip():
        raise HTTPException(400, "Question text required")
    with db.connect() as conn:
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        qid = conn.execute(
            "INSERT INTO questions (topic, text, raised_by, created_at) VALUES (?,?,?,?)",
            (topic.strip() or "Other", text.strip(), cid, db.now()),
        ).lastrowid
        conn.execute("INSERT INTO requests VALUES (?,?,?,?)", (cid, sid, qid, db.now()))
    return back(f"/c/{cid}/s/{sid}#q{qid}")


@app.post("/c/{cid}/s/{sid}/assess")
def assess(cid: int, sid: int, question_id: int = Form(...), verdict: str = Form(...), note: str = Form("")):
    if verdict not in ("good", "unsure", "concern"):
        raise HTTPException(400)
    with db.connect() as conn:
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        conn.execute(
            "INSERT OR REPLACE INTO assessments VALUES (?,?,?,?,?)",
            (cid, sid, question_id, verdict, note.strip() or None),
        )
    return back(f"/c/{cid}/s/{sid}#q{question_id}")


# ---------- supplier side ----------

@app.get("/s/{sid}")
def supplier_home(request: Request, sid: int):
    with db.connect() as conn:
        supplier = one(conn, "SELECT * FROM suppliers WHERE id = ?", sid)
        pending = conn.execute(
            """
            SELECT q.*, c.id AS cid, c.name AS cname, r.created_at AS requested_at
            FROM requests r
            JOIN questions q ON q.id = r.question_id
            JOIN charities c ON c.id = r.charity_id
            WHERE r.supplier_id = :sid AND NOT EXISTS (
                SELECT 1 FROM answers a
                WHERE a.supplier_id = r.supplier_id AND a.question_id = r.question_id
                  AND (a.charity_id IS NULL OR a.charity_id = r.charity_id))
            ORDER BY q.id, c.name
            """,
            {"sid": sid},
        ).fetchall()
        inbox: OrderedDict[int, dict] = OrderedDict()
        for r in pending:
            item = inbox.setdefault(r["id"], {"q": r, "charities": []})
            item["charities"].append({"id": r["cid"], "name": r["cname"]})
        answered = conn.execute(
            """
            SELECT a.*, q.topic, q.text, c.name AS cname
            FROM answers a JOIN questions q ON q.id = a.question_id
            LEFT JOIN charities c ON c.id = a.charity_id
            WHERE a.supplier_id = ? ORDER BY a.charity_id IS NOT NULL, q.id
            """,
            (sid,),
        ).fetchall()
        charities = conn.execute(
            "SELECT c.* FROM links l JOIN charities c ON c.id = l.charity_id WHERE l.supplier_id = ? ORDER BY c.name",
            (sid,),
        ).fetchall()
        ev = supplier_evidence(conn, sid)
    return render(
        request, "supplier.html",
        supplier=supplier, inbox=list(inbox.values()), answered=answered,
        charities=charities, evidence=ev, kinds=EVIDENCE_KINDS,
    )


@app.post("/s/{sid}/answer")
def answer(sid: int, question_id: int = Form(...), body: str = Form(...), scope: str = Form("baseline")):
    """scope is 'baseline' (shared with every connected charity) or a charity id."""
    if not body.strip():
        raise HTTPException(400, "Answer required")
    charity_id = None if scope == "baseline" else int(scope)
    with db.connect() as conn:
        one(conn, "SELECT id FROM suppliers WHERE id = ?", sid)
        one(conn, "SELECT id FROM questions WHERE id = ?", question_id)
        conn.execute(
            "DELETE FROM answers WHERE supplier_id = ? AND question_id = ? AND charity_id IS ?",
            (sid, question_id, charity_id),
        )
        conn.execute(
            "INSERT INTO answers (supplier_id, question_id, charity_id, body, answered_at) VALUES (?,?,?,?,?)",
            (sid, question_id, charity_id, body.strip(), db.now()),
        )
    return back(f"/s/{sid}")


@app.post("/s/{sid}/evidence")
async def upload_evidence(
    sid: int,
    kind: str = Form(...),
    title: str = Form(""),
    ref: str = Form(""),
    issued: str = Form(""),
    expires: str = Form(""),
    file: UploadFile | None = File(None),
):
    if kind not in KIND_LABELS:
        raise HTTPException(400, "Unknown evidence type")
    filename = stored = None
    if file is not None and file.filename:
        data = await file.read(MAX_UPLOAD + 1)
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "File too large (10 MB max)")
        filename = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file.filename).name)[:100]
        stored = f"{uuid.uuid4().hex}_{filename}"
        (db.UPLOAD_DIR / stored).write_bytes(data)
    with db.connect() as conn:
        one(conn, "SELECT id FROM suppliers WHERE id = ?", sid)
        conn.execute(
            "INSERT INTO evidence (supplier_id, kind, title, ref, issued, expires, filename, stored_name, uploaded_at) "
            "VALUES (?,?,?,?,?,?,?,?,?)",
            (sid, kind, title.strip() or KIND_LABELS[kind], ref.strip() or None,
             issued or None, expires or None, filename, stored, db.now()),
        )
    return back(f"/s/{sid}#evidence")


@app.get("/evidence/{eid}/file")
def evidence_file(eid: int):
    with db.connect() as conn:
        row = one(conn, "SELECT filename, stored_name FROM evidence WHERE id = ?", eid)
    if not row["stored_name"]:
        raise HTTPException(404)
    return FileResponse(db.UPLOAD_DIR / row["stored_name"], filename=row["filename"])
