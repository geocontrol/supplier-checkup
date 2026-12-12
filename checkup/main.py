import asyncio
import json
import re
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markupsafe import Markup
from starlette.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile as StarletteUpload
from starlette.formparsers import MultiPartParser

from . import db, plancheck, profile, scheduler
from .questions import EVIDENCE_KINDS, NCSC_SUPPLIER_QUESTIONS_URL

HERE = Path(__file__).resolve().parent
MAX_UPLOAD = 10 * 1024 * 1024
EXPIRING_DAYS = 60
KIND_LABELS = dict(EVIDENCE_KINDS)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """The clean-up sweeps run once on start-up (db.init, below) and then daily while the app runs
    (docs/retention.md). SWEEPS_ENABLED=false keeps only the start-up run."""
    task = asyncio.create_task(scheduler.build().run_forever()) if scheduler.sweeps_enabled() else None
    yield
    if task:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Firm Footing", description="IT help for small charities. IT, in plain English.",
              lifespan=lifespan)
app.mount("/static", StaticFiles(directory=HERE / "static"), name="static")
templates = Jinja2Templates(directory=HERE / "templates")
templates.env.globals["ncsc_url"] = NCSC_SUPPLIER_QUESTIONS_URL


def plural(n: int, word: str, many: str | None = None) -> str:
    """'1 question', '3 questions'; many= for irregular words ('charity', 'charities')."""
    return f"{n} {word if n == 1 else (many or word + 's')}"


templates.env.filters["plural"] = plural
db.init()

# Plan check uploads must stay in memory (docs/decisions.md). Starlette spools uploads over
# 1 MB to a temporary file, so raise that threshold above the plan check's 25 MB total.
# Larger requests are refused before the form is read (see plan_check_submit).
MultiPartParser.spool_max_size = plancheck.MAX_TOTAL_BYTES + 1024 * 1024


def render(request: Request, name: str, status_code: int = 200, **ctx):
    with db.connect() as conn:
        ctx["nav_charities"] = conn.execute("SELECT id, name FROM charities ORDER BY id").fetchall()
        ctx["nav_suppliers"] = conn.execute("SELECT id, name FROM suppliers ORDER BY id").fetchall()
    ctx["kind_labels"] = KIND_LABELS
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


def ip(request: Request) -> str | None:
    return request.client.host if request.client else None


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
               COALESCE(ca.id, ba.id) AS answer_id,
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
        d["history"] = answer_history(conn, d["answer_id"]) if d["answer_id"] else []
        # answered before this charity ever asked: the shared-baseline payoff
        d["shared_win"] = bool(d["answer"]) and d["scope"] == "baseline" and (
            not d["requested_at"] or d["answered_at"] < d["requested_at"]
        )
        out.append(d)
    return out


def answer_history(conn, answer_id: int) -> list[dict]:
    """Earlier versions of an answer, newest first, read from the audit log (R2.1).

    The audit entry is the single record of change; there is no separate history table.
    Only the answer the charity can already see is looked up, so tailored answers for
    other charities never leak.
    """
    rows = conn.execute(
        "SELECT at, before FROM audit WHERE record_type = 'answer' AND record_id = ? "
        "AND action = 'update' AND outcome = 'ok' ORDER BY at DESC",
        (str(answer_id),),
    ).fetchall()
    return [{"changed": r["at"][:10], "previous": json.loads(r["before"])["body"]} for r in rows]


def summary(questions: list[dict], evidence: list[dict]) -> dict:
    statuses = [e["status"] for e in evidence]
    kinds = {e["kind"] for e in evidence if e["status"] != "expired"}
    return {
        "answered": sum(q["state"] == "answered" for q in questions),
        "waiting": sum(q["state"] == "waiting" for q in questions),
        "total": len(questions),
        "concerns": sum(q["verdict"] == "concern" for q in questions),
        "review": sum(q["state"] == "answered" and not q["verdict"] for q in questions),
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


@app.get("/talking-it")
def talking_it(request: Request):
    return render(request, "talking_it.html")


@app.get("/how-it-works")
def how_it_works(request: Request):
    # Diagrams are generated by tools/diagrams.py and inlined so they follow the page's light/dark colours.
    folder = HERE / "static" / "diagrams"
    diagrams = {p.stem: Markup(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.svg"))}
    # each wireframe's numbered callouts, written by tools/diagrams.py beside the SVGs
    wireframes = json.loads((folder / "wireframes.json").read_text(encoding="utf-8"))
    return render(request, "how.html", d=diagrams, wf=wireframes)


@app.post("/reset")
def reset():
    # deletes the database AND data/uploads (R1.3); the new audit log records the reset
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
        checks = plan_check_list(conn, cid)
        has_profile = profile.load(conn, cid)[0] is not None
    stage = charity_stage(cid, checks, suppliers)
    return render(request, "charity.html", charity=charity, suppliers=suppliers, others=others, checks=checks,
                  stage=stage, has_profile=has_profile)


CHARITY_STAGES = ["Check your plans", "Add your suppliers", "Ask your questions", "Review answers",
                  "Share with trustees"]


def charity_stage(cid: int, checks: list, suppliers: list[dict]) -> dict:
    """Where a charity is in the five stages, and the one thing to do next, worked out
    from its own data:

    1. no Plan Check yet                       -> Check your plans
    2. no suppliers                            -> Add a supplier
    4. answers it hasn't given a verdict on    -> Review answers
    3. questions still waiting for an answer   -> waiting (ask more meanwhile)
    5. otherwise                               -> Print board report

    Review comes before waiting: when a charity has answers in front of it, checking them
    is something it can do now, while waiting is not.
    """
    waiting = [(i["s"], i["sum"]["waiting"]) for i in suppliers if i["sum"]["waiting"]]
    review = [(i["s"], i["sum"]["review"]) for i in suppliers if i["sum"]["review"]]
    n_wait, n_review = sum(n for _, n in waiting), sum(n for _, n in review)
    done = [bool(checks), bool(suppliers), bool(suppliers) and not waiting, bool(suppliers) and not review, False]
    report = {"label": "Print board report", "href": f"/c/{cid}/report"}
    if not checks:
        now, cta = 0, {"label": "Check your plans", "href": f"/c/{cid}/plan-check"}
        head, line = "Start with your plans", "Upload a plan or policy you already have, and we'll tell you what IT help you need."
        how = "plan-check"
    elif not suppliers:
        now, cta = 1, {"label": "Add a supplier", "href": "#add-supplier"}
        head, line = "Add your IT suppliers", "Tell us who looks after your IT, email or website."
        how = "supplier-check-up"
    elif review:
        s_, n = review[0]
        now, cta = 3, {"label": f"Review {plural(n, 'answer')}", "href": f"/c/{cid}/s/{s_['id']}#to-review"}
        head = f"{plural(n_review, 'answer')} to review"
        line = f"{s_['name']} has answered {plural(n, 'question')} you haven't checked yet."
        how = "supplier-check-up"
    elif waiting:
        s_, n = waiting[0]
        now, cta = 2, {"label": f"See {plural(n, 'waiting question')}", "href": f"/c/{cid}/s/{s_['id']}#waiting"}
        head = "Waiting for answers"
        line = f"{s_['name']} has {plural(n, 'question')} to answer. You can ask more while you wait."
        how = "supplier-check-up"
    else:
        now, cta = 4, report
        head, line = "Ready for your trustees", "Every answer is in and checked. Take the one-page report to your next board meeting."
        how = "board-report"
    steps = [{"name": name, "state": "now" if i == now else ("done" if done[i] else "todo")}
             for i, name in enumerate(CHARITY_STAGES)]
    secondary = []
    if now != 0 and not checks:
        secondary.append({"label": "Check your plans", "href": f"/c/{cid}/plan-check"})
    if now != 3 and review:
        secondary.append({"label": f"Review {plural(n_review, 'answer')}", "href": f"/c/{cid}/s/{review[0][0]['id']}#to-review"})
    if suppliers and now != 4:
        secondary.append(report)
    if suppliers:
        secondary.append({"label": "Add a supplier", "href": "#add-supplier"})
    # One secondary action at most, so the main button stands out. The rest are further down the page.
    return {"steps": steps, "now": now, "head": head, "line": line, "cta": cta, "secondary": secondary[:1],
            "how": how, "waiting": n_wait}


def lc(label: str) -> str:
    """Lower-case a label mid-sentence, but leave acronyms such as ISO alone."""
    return label if label[:2].isupper() else label[:1].lower() + label[1:]


@app.get("/c/{cid}/report")
def board_report(request: Request, cid: int):
    """One page for trustees' papers. Includes the charity's private verdicts, so it is
    only ever built for that charity, and generating it is audited as an export (R2.1)."""
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        links = conn.execute(
            "SELECT s.*, l.services AS used_for FROM links l JOIN suppliers s ON s.id = l.supplier_id "
            "WHERE l.charity_id = ? ORDER BY s.name", (cid,),
        ).fetchall()
        rows, actions = [], []
        for s_ in links:
            ev = supplier_evidence(conn, s_["id"])
            qs = charity_questions(conn, cid, s_["id"])
            m = summary(qs, ev)
            concerns = [q for q in qs if q["verdict"] == "concern"]
            unsure = [q for q in qs if q["verdict"] == "unsure"]
            waiting = sorted((q for q in qs if q["state"] == "waiting"), key=lambda q: q["requested_at"])
            changed = [q for q in qs if q["history"]]
            name = s_["name"]
            for e in ev:
                if e["status"] == "expired":
                    actions.append(("bad", f"Ask {name} for a current {lc(e['label'])}: it expired on {e['expires']}."))
                elif e["status"] == "expiring":
                    actions.append(("warn", f"{name}'s {lc(e['label'])} expires on {e['expires']}. Check a renewal is booked."))
            if not m["has_cyber_essentials"]:
                actions.append(("warn", f"{name} has no current Cyber Essentials certificate on file. Ask whether they hold one."))
            for q in concerns:
                actions.append(("bad", f"Follow up with {name}: {q['text']}" + (f" (your note: {q['note']})" if q["note"] else "")))
            if waiting:
                actions.append(("warn", f"{len(waiting)} question(s) to {name} still unanswered, the oldest asked on {waiting[0]['requested_at'][:10]}."))
            rows.append({"s": s_, "sum": m, "evidence": ev, "concerns": concerns, "unsure": unsure,
                         "waiting": waiting, "changed": changed})
        actions.sort(key=lambda a: a[0] != "bad")  # most serious first, otherwise in supplier order
        db.audit(conn, f"charity:{cid}", "export", "board_report", cid,
                 after={"suppliers": len(rows), "actions": len(actions)}, ip=ip(request))
    return render(request, "report.html", charity=charity, rows=rows, actions=actions,
                  generated=date.today().strftime("%-d %B %Y"))


@app.post("/c/{cid}/suppliers")
def add_supplier(
    request: Request,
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
            row = {"name": name.strip(), "services": services.strip(), "contact_email": contact_email.strip()}
            sid = conn.execute(
                "INSERT INTO suppliers (name, services, contact_email) VALUES (:name,:services,:contact_email)", row
            ).lastrowid
            db.audit(conn, f"charity:{cid}", "create", "supplier", sid, after=row, ip=ip(request))
        else:
            sid = one(conn, "SELECT id FROM suppliers WHERE id = ?", supplier_id)["id"]
        added = conn.execute(
            "INSERT OR IGNORE INTO links VALUES (?,?,?,?)", (cid, sid, services.strip(), db.now())
        ).rowcount
        if added:
            db.audit(conn, f"charity:{cid}", "create", "link", f"{cid}:{sid}",
                     after={"charity_id": cid, "supplier_id": sid, "services": services.strip()}, ip=ip(request))
        request_baseline(conn, cid, sid)
    return back(f"/c/{cid}/s/{sid}")


@app.get("/c/{cid}/s/{sid}")
def charity_supplier(request: Request, cid: int, sid: int):
    return supplier_page(request, cid, sid, reveal=False)


def supplier_page(request: Request, cid: int, sid: int, reveal: bool):
    # reveal is never taken from the URL: only the audited POST below sets it
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        supplier = one(conn, "SELECT * FROM suppliers WHERE id = ?", sid)
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        ev = supplier_evidence(conn, sid)
        qs = charity_questions(conn, cid, sid)
        topics = sorted({q["topic"] for q in qs})
    email = supplier["contact_email"]
    return render(
        request, "charity_supplier.html",
        charity=charity, supplier=supplier, evidence=ev, questions=qs,
        sum=summary(qs, ev), topics=topics,
        contact=email if reveal else db.mask_email(email), revealed=reveal,
    )


@app.post("/c/{cid}/s/{sid}/reveal-contact")
def reveal_contact(request: Request, cid: int, sid: int):
    """R1.4: personal data is masked by default; showing it in full is a deliberate
    action by a connected charity, and it is recorded in the audit log."""
    with db.connect() as conn:
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        db.audit(conn, f"charity:{cid}", "unmask", "supplier", sid,
                 after={"field": "contact_email"}, ip=ip(request))
    return supplier_page(request, cid, sid, reveal=True)


def ask_question(conn, request: Request, cid: int, sid: int, question_id: int) -> bool:
    """Ask a linked supplier a question from the bank. Returns True if this is a new request."""
    one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
    one(conn, "SELECT id FROM questions WHERE id = ?", question_id)
    if conn.execute(
        "INSERT OR IGNORE INTO requests VALUES (?,?,?,?)", (cid, sid, question_id, db.now())
    ).rowcount:
        db.audit(conn, f"charity:{cid}", "create", "request", f"{cid}:{sid}:{question_id}",
                 after={"question_id": question_id, "supplier_id": sid}, ip=ip(request))
        return True
    return False


def add_charity_question(conn, request: Request, cid: int, text: str, topic: str = "Other") -> int:
    """A new question raised by a charity joins the shared bank. If this charity already
    raised the same wording, that question is reused rather than duplicated."""
    text, topic = text.strip(), topic.strip() or "Other"
    if not text:
        raise HTTPException(400, "Question text required")
    row = conn.execute("SELECT id FROM questions WHERE raised_by = ? AND text = ?", (cid, text)).fetchone()
    if row:
        return row["id"]
    qid = conn.execute(
        "INSERT INTO questions (topic, text, raised_by, created_at) VALUES (?,?,?,?)",
        (topic, text, cid, db.now()),
    ).lastrowid
    db.audit(conn, f"charity:{cid}", "create", "question", qid,
             after={"topic": topic, "text": text}, ip=ip(request))
    return qid


@app.post("/c/{cid}/s/{sid}/ask")
def ask_existing(request: Request, cid: int, sid: int, question_id: int = Form(...)):
    with db.connect() as conn:
        ask_question(conn, request, cid, sid, question_id)
    return back(f"/c/{cid}/s/{sid}#q{question_id}")


@app.post("/c/{cid}/s/{sid}/ask-new")
def ask_new(request: Request, cid: int, sid: int, text: str = Form(...), topic: str = Form("Other")):
    if not text.strip():
        raise HTTPException(400, "Question text required")
    with db.connect() as conn:
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        qid = add_charity_question(conn, request, cid, text, topic)
        ask_question(conn, request, cid, sid, qid)
    return back(f"/c/{cid}/s/{sid}#q{qid}")


@app.post("/c/{cid}/s/{sid}/assess")
def assess(request: Request, cid: int, sid: int, question_id: int = Form(...), verdict: str = Form(...), note: str = Form("")):
    if verdict not in ("good", "unsure", "concern"):
        raise HTTPException(400)
    with db.connect() as conn:
        one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", cid, sid)
        old = conn.execute(
            "SELECT verdict, note FROM assessments WHERE charity_id = ? AND supplier_id = ? AND question_id = ?",
            (cid, sid, question_id),
        ).fetchone()
        new = {"verdict": verdict, "note": note.strip() or None}
        conn.execute(
            "INSERT OR REPLACE INTO assessments VALUES (?,?,?,?,?)", (cid, sid, question_id, *new.values())
        )
        # a private verdict: the audit entry is visible to the charity's own admins only (planned)
        db.audit(conn, f"charity:{cid}", "update" if old else "create", "assessment",
                 f"{cid}:{sid}:{question_id}", before=dict(old) if old else None, after=new, ip=ip(request))
    return back(f"/c/{cid}/s/{sid}#q{question_id}")


# ---------- check your plans (checkup/plancheck.py) ----------
# Documents are read into memory, sent to Claude, and dropped when the request ends.
# Only the report and file metadata (name, type, size) are stored. Never document text.

def plan_check_list(conn, cid: int) -> list[dict]:
    rows = conn.execute("SELECT * FROM plan_checks WHERE charity_id = ? ORDER BY created_at DESC, id DESC",
                        (cid,)).fetchall()
    out = []
    for r in rows:
        report = json.loads(r["report_json"])
        out.append({"id": r["id"], "created": r["created_at"][:10], "delete_after": r["delete_after"][:10],
                    "example": r["model"] == plancheck.EXAMPLE_MODEL, "files": len(json.loads(r["files_json"])),
                    "gaps": len(report["gaps"])})
    return out


def plan_check_form(request: Request, charity, error: str | None = None, status_code: int = 200, pasted: str = ""):
    with db.connect() as conn:
        checks = plan_check_list(conn, charity["id"])
        prof, confirmed = profile.load(conn, charity["id"])
    return render(request, "plan_check.html", status_code=status_code, charity=charity, checks=checks,
                  profile_rows=profile.summary(prof) if prof else None, confirmed=nice_date(confirmed),
                  error=error, pasted=pasted, samples=charity["id"] == plancheck.SAMPLE_CHARITY_ID,
                  limits={"files": plancheck.MAX_FILES, "file_mb": plancheck.MAX_FILE_BYTES // 2**20,
                          "total_mb": plancheck.MAX_TOTAL_BYTES // 2**20})


@app.get("/c/{cid}/plan-check")
def plan_check_page(request: Request, cid: int):
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
    return plan_check_form(request, charity)


@app.post("/c/{cid}/plan-check")
async def plan_check_submit(request: Request, cid: int):
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)

    def fail(msg: str, code: int = 400, pasted: str = ""):
        return plan_check_form(request, charity, error=msg, status_code=code, pasted=pasted)

    too_big = (f"That's too much to upload at once. The limit is {plancheck.MAX_TOTAL_BYTES // 2**20} MB "
               f"in total and {plancheck.MAX_FILE_BYTES // 2**20} MB for each file.")
    if int(request.headers.get("content-length") or 0) > plancheck.MAX_TOTAL_BYTES + 2 * 2**20:
        return fail(too_big, 413)
    try:
        form = await request.form(max_files=plancheck.MAX_FILES + 5, max_part_size=2 * 2**20)
    except Exception:
        return fail("We couldn't read that upload. Please try again with fewer or smaller files.")
    pasted = str(form.get("pasted") or "")
    use_samples = bool(form.get("use_samples"))
    uploads = [f for f in form.getlist("files") if isinstance(f, StarletteUpload) and f.filename]
    with db.connect() as conn:
        prof, confirmed = profile.load(conn, cid)
    try:
        if prof is None:
            return fail("Please tell us about your charity first. Plan Check uses it to give advice that fits "
                        "a charity like yours.", pasted=pasted)
        if not form.get("consent"):
            return fail("Please tick the box to say you agree to your documents being sent to Claude for analysis.",
                        pasted=pasted)
        if use_samples:
            if cid != plancheck.SAMPLE_CHARITY_ID:
                return fail("The sample documents belong to the demo food bank, so they're only offered there.")
            docs, pasted = plancheck.sample_files(), ""
        else:
            if len(uploads) > plancheck.MAX_FILES:
                return fail(f"Please choose up to {plancheck.MAX_FILES} files.", pasted=pasted)
            for f in uploads:  # check every type before reading anything
                plancheck.kind_of(f.filename)
            docs, total = [], len(pasted.encode())
            for f in uploads:
                data = await f.read(plancheck.MAX_FILE_BYTES + 1)
                if len(data) > plancheck.MAX_FILE_BYTES:
                    return fail(f"“{plancheck.clean_name(f.filename)}” is over "
                                f"{plancheck.MAX_FILE_BYTES // 2**20} MB.", 413, pasted)
                total += len(data)
                if total > plancheck.MAX_TOTAL_BYTES:
                    return fail(too_big, 413, pasted)
                docs.append((f.filename, data))
        blocks = [plancheck.to_block(name, data) for name, data in docs]
        meta = [{"name": plancheck.clean_name(name), "kind": plancheck.kind_of(name), "bytes": len(data)}
                for name, data in docs]
        if pasted.strip():
            blocks.append(plancheck.text_block("Pasted text", pasted))
            meta.append({"name": "Pasted text", "kind": "text", "bytes": len(pasted.encode())})
        if not blocks:
            return fail("Please choose at least one document, paste some text, or use the sample documents.")
    except plancheck.PlanCheckError as e:
        return fail(str(e), pasted=pasted)
    finally:
        for f in uploads:
            await f.close()

    try:
        report, model = await run_in_threadpool(plancheck.analyse, blocks,
                                                profile.as_prompt_text(prof, confirmed[:10])), plancheck.MODEL
    except plancheck.NotSwitchedOn as e:
        if not use_samples:
            return fail(str(e), 503, pasted)
        report, model = plancheck.example_report(), plancheck.EXAMPLE_MODEL
    except plancheck.PlanCheckError as e:
        return fail(str(e), 502, pasted)
    finally:
        del blocks, docs  # the documents go no further than this request

    created = datetime.now(timezone.utc)
    with db.connect() as conn:
        pid = conn.execute(
            "INSERT INTO plan_checks (charity_id, created_at, delete_after, files_json, report_json, model, "
            "profile_json) VALUES (?,?,?,?,?,?,?)",
            (cid, created.isoformat(timespec="seconds"),
             (created + timedelta(days=db.PLAN_CHECK_DAYS)).isoformat(timespec="seconds"),
             json.dumps(meta), json.dumps(report), model,
             json.dumps({"profile": prof, "confirmed": confirmed})),
        ).lastrowid
        # counts only: the audit log never holds document content or report text
        db.audit(conn, f"charity:{cid}", "create", "plan_check", pid,
                 after={"files": len(meta), "gaps": len(report["gaps"]), "needs": len(report["needs"]),
                        "model": model, "profile": True}, ip=ip(request))
    return back(f"/c/{cid}/plan-check/{pid}")


def load_plan_check(conn, cid: int, pid: int):
    # scoped to the charity: another charity's id gives a 404, not someone else's report
    return one(conn, "SELECT * FROM plan_checks WHERE id = ? AND charity_id = ?", pid, cid)


@app.get("/c/{cid}/plan-check/{pid}")
def plan_check_report(request: Request, cid: int, pid: int):
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        row = load_plan_check(conn, cid, pid)
        suppliers = conn.execute(
            "SELECT s.id, s.name FROM links l JOIN suppliers s ON s.id = l.supplier_id WHERE l.charity_id = ? "
            "ORDER BY s.name", (cid,)).fetchall()
        bank = {r["key"]: r["text"] for r in conn.execute("SELECT key, text FROM questions WHERE key IS NOT NULL")}
    report = json.loads(row["report_json"])
    needs = {p: [n for n in report["needs"] if n["priority"] == p] for p in plancheck.LEVELS}
    snap = json.loads(row["profile_json"]) if row["profile_json"] else None  # checks from before profiles: none
    return render(
        request, "plan_check_report.html", charity=charity, check=row, r=report, needs=needs,
        files=json.loads(row["files_json"]), suppliers=suppliers, bank=bank,
        resources=[plancheck.RESOURCES[k] for k in report["resources"] if k in plancheck.RESOURCES],
        areas=plancheck.NEED_AREAS, doc_kinds=plancheck.DOC_KIND_LABELS, not_mentioned=plancheck.NOT_MENTIONED,
        example=row["model"] == plancheck.EXAMPLE_MODEL,
        created=date.fromisoformat(row["created_at"][:10]).strftime("%-d %B %Y"),
        delete_after=date.fromisoformat(row["delete_after"][:10]).strftime("%-d %B %Y"),
        asked=request.query_params.get("asked"), asked_q=request.query_params.get("q"),
        profile_rows=profile.summary(snap["profile"]) if snap else None,
        profile_confirmed=nice_date(snap["confirmed"]) if snap else None,
    )


def nice_date(iso: str | None) -> str | None:
    return date.fromisoformat(iso[:10]).strftime("%-d %B %Y") if iso else None


# ---------- organisation profile (checkup/profile.py) ----------

def profile_page(request: Request, charity, answers: dict, errors: dict | None = None, status_code: int = 200,
                 confirmed: str | None = None):
    return render(request, "profile.html", status_code=status_code, charity=charity, fields=profile.FIELDS,
                  a=answers, errors=errors or {}, confirmed=nice_date(confirmed), max_text=profile.MAX_TEXT,
                  then=request.query_params.get("then") == "plan-check")


@app.get("/c/{cid}/profile")
def profile_get(request: Request, cid: int):
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        prof, confirmed = profile.load(conn, cid)
    return profile_page(request, charity, prof or {}, confirmed=confirmed)


@app.post("/c/{cid}/profile")
async def profile_post(request: Request, cid: int):
    form = await request.form()
    with db.connect() as conn:
        charity = one(conn, "SELECT * FROM charities WHERE id = ?", cid)
        before, _ = profile.load(conn, cid)
        try:
            prof = profile.from_form(form)
        except profile.ProfileError as e:
            answers = {k: (form.getlist(k) if kind == profile.MULTI else form.get(k))
                       for k, kind, *_ in profile.FIELDS}
            return profile_page(request, charity, answers, e.errors, 400)
        conn.execute("INSERT INTO org_profiles (charity_id, profile_json, updated_at) VALUES (?,?,?) "
                     "ON CONFLICT(charity_id) DO UPDATE SET profile_json = excluded.profile_json, "
                     "updated_at = excluded.updated_at", (cid, json.dumps(prof), db.utcnow()))
        if before is None:
            db.audit(conn, f"charity:{cid}", "create", "org_profile", cid, after=prof, ip=ip(request))
        else:  # field by field: only what changed
            changed = [k for k in prof if prof[k] != before.get(k)]
            db.audit(conn, f"charity:{cid}", "update", "org_profile", cid,
                     before={k: before.get(k) for k in changed}, after={k: prof[k] for k in changed},
                     ip=ip(request))
    nxt = f"/c/{cid}/plan-check#documents" if form.get("then") == "plan-check" else f"/c/{cid}#plan-checks"
    return back(nxt)


@app.post("/c/{cid}/plan-check/{pid}/delete")
def plan_check_delete(request: Request, cid: int, pid: int):
    with db.connect() as conn:
        row = load_plan_check(conn, cid, pid)
        report = json.loads(row["report_json"])
        conn.execute("DELETE FROM plan_checks WHERE id = ?", (pid,))
        db.audit(conn, f"charity:{cid}", "delete", "plan_check", pid,
                 before={"files": len(json.loads(row["files_json"])), "gaps": len(report["gaps"]),
                         "needs": len(report["needs"]), "model": row["model"]},
                 after={"reason": "deleted by charity"}, ip=ip(request))
    return back(f"/c/{cid}#plan-checks")


@app.post("/c/{cid}/plan-check/{pid}/ask")
def plan_check_ask(request: Request, cid: int, pid: int, index: int = Form(...)):
    """Ask every linked supplier one of the report's questions, through the same helpers
    as the supplier page's ask and ask-new routes."""
    with db.connect() as conn:
        row = load_plan_check(conn, cid, pid)
        questions = json.loads(row["report_json"])["supplier_questions"]
        if not 0 <= index < len(questions):
            raise HTTPException(400, "Unknown question")
        sq = questions[index]
        sids = [r["supplier_id"] for r in conn.execute("SELECT supplier_id FROM links WHERE charity_id = ?", (cid,))]
        asked = 0
        if sids:
            bank = conn.execute("SELECT id FROM questions WHERE key = ?", (sq["question_key"],)).fetchone() \
                if sq["question_key"] else None
            qid = bank["id"] if bank else add_charity_question(conn, request, cid, sq["question"])
            asked = sum(ask_question(conn, request, cid, sid, qid) for sid in sids)
    return back(f"/c/{cid}/plan-check/{pid}?asked={asked}&q={index}#sq{index}")


# ---------- supplier side ----------

@app.get("/s/{sid}")
def supplier_home(request: Request, sid: int):
    return supplier_inbox(request, sid)


def supplier_inbox(request: Request, sid: int, evidence_error: str | None = None, status_code: int = 200):
    """The supplier inbox. evidence_error sends the supplier back to the evidence form with a message."""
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
        # the shared pool: baseline questions this supplier hasn't answered yet, asked or not
        pool = conn.execute(
            "SELECT q.* FROM questions q WHERE q.raised_by IS NULL AND NOT EXISTS (SELECT 1 FROM answers a "
            "WHERE a.supplier_id = ? AND a.question_id = q.id AND a.charity_id IS NULL) "
            "AND q.id NOT IN (SELECT question_id FROM requests WHERE supplier_id = ?) ORDER BY q.id", (sid, sid),
        ).fetchall()
    inbox = list(inbox.values())
    return render(
        request, "supplier.html", status_code=status_code, evidence_error=evidence_error,
        supplier=supplier, inbox=inbox, answered=answered,
        charities=charities, evidence=ev, kinds=EVIDENCE_KINDS, pool=pool,
        welcome=request.query_params.get("welcome") == "1", licence=LICENCE,
        stage=supplier_stage(supplier, inbox, ev, pool),
    )


SUPPLIER_STAGES = ["Answer waiting questions", "Add or renew evidence", "Publish your profile"]


def supplier_stage(supplier, inbox: list, evidence: list[dict], pool: list) -> dict:
    """The supplier inbox's three stages, worked out from its data:

    1. questions charities have asked and it hasn't answered -> Answer N questions
    2. no evidence, or any expired or expiring               -> Add / renew evidence
    3. profile not published                                 -> Publish your profile
    otherwise all done                                       -> answer the shared pool, or view the profile
    """
    stale = [e for e in evidence if e["status"] != "valid"]
    done = [not inbox, bool(evidence) and not stale, bool(supplier["published_at"])]
    sid = supplier["id"]
    if inbox:
        now = 0
        cta = {"label": f"Answer {plural(len(inbox), 'question')}", "href": f"#q{inbox[0]['q']['id']}"}
        head = f"{plural(len(inbox), 'question')} waiting for you"
        line = "Answer once, and every charity you work with sees it."
    elif not evidence:
        now, cta = 1, {"label": "Add your first evidence", "href": "#add-evidence"}
        head, line = "Add your evidence", "A Cyber Essentials certificate or a backup restore test, uploaded once for every charity."
    elif stale:
        now, cta = 1, {"label": f"Renew {plural(len(stale), 'evidence item')}", "href": "#add-evidence"}
        head = "Some evidence needs renewing"
        when = {"expired": "has expired", "expiring": "expires soon"}[stale[0]["status"]]
        line = f"{stale[0]['title'] or stale[0]['label']} {when}. Upload the new one and choose what it replaces."
    elif not supplier["published_at"]:
        now, cta = 2, {"label": "Publish your profile", "href": "#publish"}
        head, line = "Get listed in the directory", "Charities looking for a supplier can find you. You choose what is public."
    else:
        now = 3
        cta = ({"label": f"Answer {plural(len(pool), 'shared question')}", "href": "#pool"} if pool
               else {"label": "See your public profile", "href": f"/suppliers/{sid}"})
        head, line = "You're up to date", "Nothing waiting. Every charity you work with can see your answers."
    steps = [{"name": name, "state": "now" if i == now else ("done" if done[i] else "todo")}
             for i, name in enumerate(SUPPLIER_STAGES)]
    return {"steps": steps, "now": now, "head": head, "line": line, "cta": cta}


@app.post("/s/{sid}/answer")
def answer(request: Request, sid: int, question_id: int = Form(...), body: str = Form(...), scope: str = Form("baseline")):
    """scope is 'baseline' (shared with every connected charity) or a charity id."""
    if not body.strip():
        raise HTTPException(400, "Answer required")
    charity_id = None if scope == "baseline" else int(scope)
    with db.connect() as conn:
        one(conn, "SELECT id FROM suppliers WHERE id = ?", sid)
        one(conn, "SELECT id FROM questions WHERE id = ?", question_id)
        if charity_id is not None:
            one(conn, "SELECT 1 FROM links WHERE charity_id = ? AND supplier_id = ?", charity_id, sid)
        old = conn.execute(
            "SELECT id, body FROM answers WHERE supplier_id = ? AND question_id = ? AND charity_id IS ?",
            (sid, question_id, charity_id),
        ).fetchone()
        body = body.strip()
        if old and old["body"] == body:
            return back(f"/s/{sid}")
        if old:
            # update in place, so the answer keeps its id and its history (R2.1)
            conn.execute("UPDATE answers SET body = ?, answered_at = ? WHERE id = ?", (body, db.now(), old["id"]))
            db.audit(conn, f"supplier:{sid}", "update", "answer", old["id"],
                     before={"body": old["body"]}, after={"body": body}, ip=ip(request),
                     on_behalf_of=None if charity_id is None else f"charity:{charity_id}")
        else:
            aid = conn.execute(
                "INSERT INTO answers (supplier_id, question_id, charity_id, body, answered_at) VALUES (?,?,?,?,?)",
                (sid, question_id, charity_id, body, db.now()),
            ).lastrowid
            db.audit(conn, f"supplier:{sid}", "create", "answer", aid,
                     after={"body": body, "question_id": question_id,
                            "scope": "baseline" if charity_id is None else f"charity:{charity_id}"}, ip=ip(request))
    return back(f"/s/{sid}")


# Evidence files: PDF, PNG and JPEG only, recognised by their first bytes (docs/decisions.md, 12 Dec 2026)
EVIDENCE_TYPES = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}
EVIDENCE_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg"}


def evidence_type(data: bytes) -> str | None:
    """The file's real type from its first bytes: 'pdf', 'png' or 'jpg', or None for anything else."""
    if data.lstrip()[:5] == b"%PDF-":
        return "pdf"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    return None


@app.post("/s/{sid}/evidence")
async def upload_evidence(
    request: Request,
    sid: int,
    kind: str = Form(...),
    title: str = Form(""),
    ref: str = Form(""),
    issued: str = Form(""),
    expires: str = Form(""),
    file: UploadFile | None = File(None),
    replaces: int | None = Form(None),
):
    if kind not in KIND_LABELS:
        raise HTTPException(400, "Unknown evidence type")
    filename = stored = None
    if file is not None and file.filename:
        data = await file.read(MAX_UPLOAD + 1)
        name = re.sub(r"[^A-Za-z0-9._-]", "_", Path(file.filename).name)[:100]
        if len(data) > MAX_UPLOAD:
            return supplier_inbox(request, sid, status_code=413, evidence_error=(
                f"“{name}” is too big. The limit is {MAX_UPLOAD // 2**20} MB for each file."))
        ext = evidence_type(data)
        if not ext:
            return supplier_inbox(request, sid, status_code=400, evidence_error=(
                f"“{name}” isn't a type we accept. Please upload a PDF, or a picture saved as PNG or JPEG."))
        # the extension follows what the file is, not what it was called
        stem = Path(name).stem if Path(name).suffix.lower() in EVIDENCE_EXTENSIONS else name
        filename = f"{stem[:95] or 'evidence'}.{ext}"
        stored = f"{uuid.uuid4().hex}.{ext}"
        (db.UPLOAD_DIR / stored).write_bytes(data)
    row = {"kind": kind, "title": title.strip() or KIND_LABELS[kind], "ref": ref.strip() or None,
           "issued": issued or None, "expires": expires or None, "filename": filename}
    old_file = None
    try:
        with db.connect() as conn:
            one(conn, "SELECT id FROM suppliers WHERE id = ?", sid)
            eid = conn.execute(
                "INSERT INTO evidence (supplier_id, kind, title, ref, issued, expires, filename, stored_name, uploaded_at) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (sid, *row.values(), stored, db.now()),
            ).lastrowid
            db.audit(conn, f"supplier:{sid}", "create", "evidence", eid, after=row, ip=ip(request))
            if replaces:
                old_file = remove_evidence(conn, request, sid, replaces, reason=f"replaced by {eid}")
    except Exception:
        if stored:  # the row never committed, so its file must not linger (R1.3)
            (db.UPLOAD_DIR / stored).unlink(missing_ok=True)
        raise
    if old_file:  # only after the commit: a failed transaction keeps the old file
        (db.UPLOAD_DIR / old_file).unlink(missing_ok=True)
    return back(f"/s/{sid}#evidence")


def remove_evidence(conn, request: Request, sid: int, eid: int, reason: str) -> str | None:
    """Delete an evidence row with an audit entry; returns the file to delete after commit."""
    old = one(conn, "SELECT * FROM evidence WHERE id = ? AND supplier_id = ?", eid, sid)
    conn.execute("DELETE FROM evidence WHERE id = ?", (eid,))
    before = {k: old[k] for k in ("kind", "title", "ref", "issued", "expires", "filename")}
    db.audit(conn, f"supplier:{sid}", "delete", "evidence", eid, before=before,
             after={"reason": reason, "file_deleted": bool(old["stored_name"])}, ip=ip(request))
    return old["stored_name"]


@app.post("/s/{sid}/evidence/{eid}/delete")
def delete_evidence(request: Request, sid: int, eid: int):
    with db.connect() as conn:
        stored = remove_evidence(conn, request, sid, eid, reason="removed by supplier")
    if stored:
        (db.UPLOAD_DIR / stored).unlink(missing_ok=True)
    return back(f"/s/{sid}#evidence")


@app.get("/audit")
def audit_log(request: Request, actor: str = "", type: str = ""):
    """The demo's admin view of the audit log (R2.1). With sign-in, this is admin-only
    and scoped to the viewer's own organisation."""
    sql, args = "SELECT * FROM audit WHERE 1=1", []
    if actor:
        sql += " AND actor = ?"; args.append(actor)
    if type:
        sql += " AND record_type = ?"; args.append(type)
    with db.connect() as conn:
        rows = conn.execute(sql + " ORDER BY at DESC, id DESC LIMIT 200", args).fetchall()
        actors = [r[0] for r in conn.execute("SELECT DISTINCT actor FROM audit ORDER BY actor")]
        types = [r[0] for r in conn.execute("SELECT DISTINCT record_type FROM audit ORDER BY record_type")]
        names = {f"charity:{r['id']}": r["name"] for r in conn.execute("SELECT id, name FROM charities")}
        names |= {f"supplier:{r['id']}": r["name"] for r in conn.execute("SELECT id, name FROM suppliers")}
    entries = [dict(r, before=json.loads(r["before"]) if r["before"] else None,
                    after=json.loads(r["after"]) if r["after"] else None) for r in rows]
    return render(request, "audit.html", entries=entries, actors=actors, types=types,
                  actor=actor, type=type, names=names)


@app.get("/evidence/{eid}/file")
def evidence_file(eid: int):
    with db.connect() as conn:
        row = one(conn, "SELECT filename, stored_name FROM evidence WHERE id = ?", eid)
    if not row["stored_name"]:
        raise HTTPException(404)
    # always a download, never shown in the browser, and never sniffed into another type
    media = EVIDENCE_TYPES.get(Path(row["stored_name"]).suffix.lstrip("."), "application/octet-stream")
    return FileResponse(db.UPLOAD_DIR / row["stored_name"], filename=row["filename"], media_type=media,
                        content_disposition_type="attachment", headers={"X-Content-Type-Options": "nosniff"})


# ---------- open trust layer (docs/open-trust.md) ----------
# Everything below is public. It only ever reads what an organisation chose to
# publish, and never: private verdicts or notes, tailored answers, which charity
# asked what, contact details, or evidence files.

LICENCE = {
    "name": "Creative Commons Attribution-ShareAlike 4.0 International (CC BY-SA 4.0)",
    "url": "https://creativecommons.org/licenses/by-sa/4.0/",
    "attribution": "Firm Footing open trust data, contributed by the suppliers and charities listed",
}


def public_supplier(conn, s) -> dict:
    """The public facts about a published supplier: evidence status, not documents."""
    ev = supplier_evidence(conn, s["id"])
    kinds = {e["kind"] for e in ev if e["status"] != "expired"}
    answers = conn.execute(
        "SELECT q.key, q.topic, q.text, a.body, a.answered_at FROM answers a JOIN questions q ON q.id = a.question_id "
        "WHERE a.supplier_id = ? AND a.charity_id IS NULL AND q.raised_by IS NULL ORDER BY q.id", (s["id"],),
    ).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM questions WHERE raised_by IS NULL").fetchone()[0]
    return {
        "id": s["id"], "name": s["name"], "services": s["services"], "regions": s["regions"],
        "published_at": s["published_at"][:10], "self_signed_up": bool(s["self_signed_up"]),
        "verification": "self-declared",  # domain / company-number checks are planned
        "evidence": [{"type": e["label"], "status": e["status"], "issued": e["issued"], "expires": e["expires"],
                      "reference": e["ref"]} for e in ev],
        "cyber_essentials": bool(kinds & {"cyber_essentials", "cyber_essentials_plus"}),
        "cyber_essentials_plus": "cyber_essentials_plus" in kinds,
        "backup_test": "backup_test" in kinds,
        "answers": [dict(a) for a in answers], "answered": len(answers), "questions": total,
    }


def published_suppliers(conn) -> list[dict]:
    rows = conn.execute("SELECT * FROM suppliers WHERE published_at IS NOT NULL ORDER BY name").fetchall()
    return [public_supplier(conn, s) for s in rows]


@app.get("/directory")
def directory(request: Request, service: str = "", region: str = "", ce: str = ""):
    with db.connect() as conn:
        rows = published_suppliers(conn)
    def match(s):
        return ((not service or service.lower() in (s["services"] or "").lower())
                and (not region or region.lower() in (s["regions"] or "").lower())
                and (ce != "any" or s["cyber_essentials"]) and (ce != "plus" or s["cyber_essentials_plus"]))
    # transparent order: most complete first (answers + current evidence), then name. Nobody can pay to rank.
    results = sorted(filter(match, rows), key=lambda s: (-(s["answered"] + 2 * len([e for e in s["evidence"] if e["status"] != "expired"])), s["name"]))
    return render(request, "directory.html", results=results, service=service, region=region, ce=ce, licence=LICENCE)


@app.get("/suppliers/{sid}")
def supplier_public(request: Request, sid: int):
    with db.connect() as conn:
        s = one(conn, "SELECT * FROM suppliers WHERE id = ? AND published_at IS NOT NULL", sid)
        p = public_supplier(conn, s)
    return render(request, "supplier_public.html", p=p, licence=LICENCE)


def trust_centre(conn, charity) -> dict:
    links = conn.execute(
        "SELECT s.* FROM links l JOIN suppliers s ON s.id = l.supplier_id WHERE l.charity_id = ? ORDER BY s.name",
        (charity["id"],)).fetchall()
    items = []
    for s in links:
        ev = supplier_evidence(conn, s["id"])
        current = {e["kind"] for e in ev if e["status"] != "expired"}
        items.append({
            # a supplier is named only if the charity chose to AND the supplier has published its profile
            "name": s["name"] if charity["trust_names_suppliers"] and s["published_at"] else None,
            "id": s["id"] if charity["trust_names_suppliers"] and s["published_at"] else None,
            "cyber_essentials": bool(current & {"cyber_essentials", "cyber_essentials_plus"}),
            "backup_test": "backup_test" in current,
            "expires": min((e["expires"] for e in ev if e["kind"] in ("cyber_essentials", "cyber_essentials_plus")
                            and e["status"] != "expired" and e["expires"]), default=None),
        })
    return {"charity": charity["name"], "published_at": charity["trust_published_at"][:10],
            "suppliers": items, "certified": sum(i["cyber_essentials"] for i in items),
            "backups": sum(i["backup_test"] for i in items)}


@app.get("/trust/{cid}")
def trust_public(request: Request, cid: int):
    with db.connect() as conn:
        c = one(conn, "SELECT * FROM charities WHERE id = ? AND trust_published_at IS NOT NULL", cid)
        t = trust_centre(conn, c)
    return render(request, "trust.html", t=t, cid=cid, checked=date.today().isoformat(), licence=LICENCE)


@app.post("/c/{cid}/trust")
def trust_settings(request: Request, cid: int, publish: str = Form(""), name_suppliers: str = Form("")):
    with db.connect() as conn:
        old = one(conn, "SELECT trust_published_at, trust_names_suppliers FROM charities WHERE id = ?", cid)
        new_pub = (old["trust_published_at"] or db.now()) if publish else None
        conn.execute("UPDATE charities SET trust_published_at = ?, trust_names_suppliers = ? WHERE id = ?",
                     (new_pub, 1 if name_suppliers else 0, cid))
        db.audit(conn, f"charity:{cid}", "update", "trust_centre", cid,
                 before={"published": bool(old["trust_published_at"]), "names_suppliers": bool(old["trust_names_suppliers"])},
                 after={"published": bool(new_pub), "names_suppliers": bool(name_suppliers)}, ip=ip(request))
    return back(f"/c/{cid}#trust")


@app.post("/s/{sid}/publish")
def supplier_publish(request: Request, sid: int, publish: str = Form(""), agree: str = Form(""), regions: str = Form("")):
    with db.connect() as conn:
        old = one(conn, "SELECT published_at, regions FROM suppliers WHERE id = ?", sid)
        if publish and not agree:
            raise HTTPException(400, "Publishing needs your agreement to the CC BY-SA 4.0 licence")
        pub = (old["published_at"] or db.now()) if publish else None
        conn.execute("UPDATE suppliers SET published_at = ?, regions = ?, licence_accepted_at = COALESCE(licence_accepted_at, ?) WHERE id = ?",
                     (pub, regions.strip() or old["regions"], db.now() if publish else None, sid))
        db.audit(conn, f"supplier:{sid}", "update", "supplier_profile", sid,
                 before={"published": bool(old["published_at"]), "regions": old["regions"]},
                 after={"published": bool(pub), "regions": regions.strip() or old["regions"],
                        "licence": "CC BY-SA 4.0" if pub else None}, ip=ip(request))
    return back(f"/s/{sid}#publish")


@app.get("/join")
def join_form(request: Request):
    return render(request, "join.html")


@app.post("/join")
def join(request: Request, name: str = Form(...), services: str = Form(""), regions: str = Form(""),
         contact_email: str = Form("")):
    if not name.strip():
        raise HTTPException(400, "Company name required")
    row = {"name": name.strip()[:120], "services": services.strip()[:200], "regions": regions.strip()[:120],
           "contact_email": contact_email.strip()[:200]}
    with db.connect() as conn:
        sid = conn.execute(
            "INSERT INTO suppliers (name, services, regions, contact_email, self_signed_up) "
            "VALUES (:name, :services, :regions, :contact_email, 1)", row).lastrowid
        db.audit(conn, f"supplier:{sid}", "create", "supplier", sid, after={**row, "self_signed_up": True}, ip=ip(request))
    return back(f"/s/{sid}?welcome=1")


@app.get("/open-data.json")
def open_data():
    """The open trust layer as one dated, licensed download."""
    with db.connect() as conn:
        suppliers = published_suppliers(conn)
        questions = [dict(r) for r in conn.execute(
            "SELECT key, topic, text, why, good, red, ncsc FROM questions WHERE raised_by IS NULL ORDER BY id")]
        trusts = [trust_centre(conn, c) for c in conn.execute(
            "SELECT * FROM charities WHERE trust_published_at IS NOT NULL ORDER BY name").fetchall()]
    for t in trusts:  # unnamed suppliers stay unnamed in the data too
        t["suppliers"] = [{k: v for k, v in i.items() if v is not None or k not in ("name", "id")} for i in t["suppliers"]]
    return {"licence": LICENCE, "generated": db.utcnow(), "note": "Demo data: every organisation here is fictional.",
            "verification": "Supplier facts are self-declared unless marked verified. Verification is planned.",
            "suppliers": suppliers, "question_bank": questions, "trust_centres": trusts}

