"""Check your plans: documents are analysed but never kept, reports are private to
their charity, and every create and delete is audited with counts only."""
import html
import io
import json
import zipfile
from types import SimpleNamespace

import pytest

from checkup import db, plancheck

SENTENCE = "Our tea urn is serviced by the caretaker every spring."
SAMPLE_SENTENCE = "The Treasurer presented the management accounts to the end of September."  # sample minutes
CONSENT = {"consent": "1"}


class FakeClient:
    """Stands in for anthropic.Anthropic(): records the call, returns a canned final message."""

    def __init__(self, text="", stop_reason="end_turn"):
        self.calls = []
        self.reply = SimpleNamespace(stop_reason=stop_reason, content=[
            SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)])
        self.messages = self

    def stream(self, **kw):
        self.calls.append(kw)
        reply = self.reply

        class _S:
            def __enter__(s):
                return s

            def __exit__(s, *a):
                return False

            def get_final_message(s):
                return reply
        return _S()


def valid_report(**over):
    r = json.loads(plancheck.EXAMPLE_REPORT.read_text())
    r["caveats"] = ["Written by the fake client."]
    r.update(over)
    return r


@pytest.fixture
def fake(monkeypatch):
    def install(report=None, stop_reason="end_turn"):
        c = FakeClient(json.dumps(report if report is not None else valid_report()), stop_reason)
        monkeypatch.setattr(plancheck, "make_client", lambda: c)
        return c
    return install


def upload(client, files=(), cid=1, **data):
    r = client.post(f"/c/{cid}/plan-check", data=data, files=[("files", f) for f in files] or None)
    r.page = html.unescape(r.text)
    return r


def txt(name="plan.txt", body=SENTENCE):
    return (name, body.encode(), "text/plain")


def created_id(r):
    assert r.status_code == 303, r.text[:500]
    return int(r.headers["location"].rsplit("/", 1)[1])


# ---------- the happy path

def test_schema_valid_output_is_stored_and_shown(client, fake, q):
    c = fake()
    pid = created_id(upload(client, [txt()], **CONSENT))
    page = client.get(f"/c/1/plan-check/{pid}").text
    assert "Written by the fake client." in page and "Backups have never been tested" in page
    assert "High priority" in page  # severity badges carry text
    assert "Example report" not in page
    (kw,) = c.calls
    assert kw["model"] == plancheck.MODEL and kw["max_tokens"] == 16000
    assert kw["output_config"]["format"]["type"] == "json_schema" and kw["output_config"]["effort"] == "medium"
    assert "thinking" not in kw
    prof, doc, _ = kw["messages"][0]["content"]
    assert prof["type"] == "text" and prof["text"].startswith("<charity_profile")
    assert doc == {"type": "document", "title": "plan.txt",
                   "source": {"type": "text", "media_type": "text/plain", "data": SENTENCE}}
    ((files, model),) = q("SELECT files_json, model FROM plan_checks")
    assert json.loads(files) == [{"name": "plan.txt", "kind": "text", "bytes": len(SENTENCE)}]
    assert model == plancheck.MODEL
    ((after,),) = q("SELECT after FROM audit WHERE record_type = 'plan_check' AND action = 'create'")
    assert json.loads(after) == {"files": 1, "gaps": 8, "needs": 8, "model": plancheck.MODEL, "profile": True}


def test_pdf_goes_as_a_native_document_and_docx_as_text(client, fake):
    c = fake()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml",
                   '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                   '<w:p><w:r><w:t>First paragraph</w:t></w:r></w:p><w:p><w:r><w:t>Second</w:t></w:r></w:p>'
                   '</w:body></w:document>')
    created_id(upload(client, [("plan.pdf", b"%PDF-1.7 fake", "application/pdf"),
                               ("policy.docx", buf.getvalue(), "application/octet-stream")], **CONSENT))
    _, pdf, docx, _ = c.calls[0]["messages"][0]["content"]
    assert pdf["source"]["type"] == "base64" and pdf["source"]["media_type"] == "application/pdf"
    assert docx["source"]["data"] == "First paragraph\nSecond"


# ---------- privacy

def test_document_text_is_never_stored_or_written_to_disk(client, fake):
    fake()
    created_id(upload(client, [txt()], pasted="Pasted secret about the risk register", **CONSENT))
    created_id(upload(client, use_samples="1", **CONSENT))
    for f in db.DATA_DIR.rglob("*"):
        if f.is_file():
            data = f.read_bytes()
            assert SENTENCE.encode() not in data, f
            assert b"Pasted secret" not in data, f
            assert SAMPLE_SENTENCE.encode() not in data, f
    assert list(db.UPLOAD_DIR.iterdir()) == []


def test_consent_box_is_required(client, fake, q):
    c = fake()
    r = upload(client, [txt()])
    assert r.status_code == 400 and "tick the box" in r.text
    assert c.calls == [] and q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


def test_other_file_types_are_rejected(client, fake, q):
    c = fake()
    r = upload(client, [txt(), ("budget.xlsx", b"PK\x03\x04", "application/octet-stream")], **CONSENT)
    assert r.status_code == 400 and "budget.xlsx" in r.text and "PDF, Word" in r.text
    assert c.calls == [] and q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


def test_too_many_files_are_rejected(client, fake):
    fake()
    r = upload(client, [txt(f"f{i}.txt") for i in range(6)], **CONSENT)
    assert r.status_code == 400 and "up to 5 files" in r.text


def test_one_charity_cannot_see_another_charitys_plan_check(client, fake):
    fake()
    pid = created_id(upload(client, [txt()], **CONSENT))
    assert client.get(f"/c/2/plan-check/{pid}").status_code == 404
    assert client.post(f"/c/2/plan-check/{pid}/delete").status_code == 404
    assert client.post(f"/c/2/plan-check/{pid}/ask", data={"index": 0}).status_code == 404
    assert client.get(f"/c/1/plan-check/{pid}").status_code == 200


# ---------- retention

def test_delete_removes_the_record_and_is_audited(client, fake, q):
    fake()
    pid = created_id(upload(client, [txt()], **CONSENT))
    assert client.post(f"/c/1/plan-check/{pid}/delete").status_code == 303
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]
    ((actor, before, after),) = q("SELECT actor, before, after FROM audit WHERE record_type = 'plan_check' "
                                  "AND action = 'delete'")
    assert actor == "charity:1" and json.loads(before)["gaps"] == 8 and "deleted by charity" in after
    assert client.get(f"/c/1/plan-check/{pid}").status_code == 404


def test_expired_checks_are_swept(client, fake, q):
    fake()
    old = created_id(upload(client, [txt()], **CONSENT))
    keep = created_id(upload(client, [txt()], **CONSENT))
    with db.connect() as conn:
        conn.execute("UPDATE plan_checks SET delete_after = '2000-01-01T00:00:00+00:00' WHERE id = ?", (old,))
    db.init()  # the start-up sweep
    assert q("SELECT id FROM plan_checks") == [(keep,)]
    ((after,),) = q("SELECT after FROM audit WHERE actor = 'system' AND record_type = 'plan_check'")
    assert json.loads(after)["expired_deleted"] == 1
    db.init()  # safe to run twice
    assert q("SELECT COUNT(*) FROM audit WHERE actor = 'system'") == [(1,)]


def test_reset_clears_plan_checks(client, fake, q):
    fake()
    created_id(upload(client, [txt()], **CONSENT))
    client.post("/reset")
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


# ---------- friendly errors

@pytest.mark.parametrize("stop, words", [("refusal", "declined"), ("max_tokens", "ran out of room")])
def test_refusal_or_max_tokens_gives_a_friendly_error(client, fake, q, stop, words):
    fake(stop_reason=stop)
    r = upload(client, [txt()], **CONSENT)
    assert r.status_code == 502 and words in r.page and "nothing was saved" in r.page.lower()
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


def test_not_switched_on_explains_how_for_real_uploads(client, q):
    r = upload(client, [txt()], **CONSENT)
    assert r.status_code == 503 and "isn't switched on" in r.page and "ant auth login" in r.page
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


def test_missing_credentials_in_the_sdk_count_as_not_switched_on(monkeypatch):
    class NoCreds:
        class messages:
            @staticmethod
            def stream(**kw):
                raise TypeError("Could not resolve authentication method. Expected one of api_key ...")
    monkeypatch.setattr(plancheck, "make_client", lambda: NoCreds)
    with pytest.raises(plancheck.NotSwitchedOn):
        plancheck.analyse([plancheck.text_block("a.txt", "hello")], "<charity_profile></charity_profile>")


def test_example_report_path_works_with_no_credentials(client, q):
    pid = created_id(upload(client, use_samples="1", **CONSENT))
    page = html.unescape(client.get(f"/c/1/plan-check/{pid}").text)
    assert "Example report, written by hand to show the format. Live analysis isn't switched on here." in page
    assert "Nothing was sent anywhere" in page
    assert q("SELECT model FROM plan_checks") == [(plancheck.EXAMPLE_MODEL,)]
    files = json.loads(q("SELECT files_json FROM plan_checks")[0][0])
    assert [f["name"] for f in files] == [p.name for p in sorted(plancheck.SAMPLES_DIR.glob("*.md"))]
    assert upload(client, cid=2, use_samples="1", **CONSENT).status_code == 400  # samples are Riverside's


# ---------- the model's output is checked, not trusted

def test_unknown_bank_keys_and_resource_ids_are_dropped(client, fake):
    report = valid_report()
    report["supplier_questions"] = [
        {"question_key": "made-up-key", "question": "Do you test restores?", "why": "Because."},
        {"question_key": "mfa", "question": "Is MFA on?", "why": "Because."}]
    report["resources"] = ["ncsc_small_orgs", "https://evil.example"]
    fake(report)
    pid = created_id(upload(client, [txt()], **CONSENT))
    with db.connect() as conn:
        stored = json.loads(conn.execute("SELECT report_json FROM plan_checks WHERE id = ?", (pid,)).fetchone()[0])
    assert [sq["question_key"] for sq in stored["supplier_questions"]] == ["", "mfa"]
    assert stored["resources"] == ["ncsc_small_orgs"]
    assert "evil.example" not in client.get(f"/c/1/plan-check/{pid}").text


def test_gaps_are_capped_and_sorted_by_severity():
    gap = {"title": "t", "what_we_found": "w", "evidence": plancheck.NOT_MENTIONED, "why_it_matters": "m",
           "first_step": "f"}
    r = valid_report(gaps=[dict(gap, severity="low")] * 5 + [dict(gap, severity="high")] * 5)
    out = plancheck.validate(r)
    assert len(out["gaps"]) == 8 and [g["severity"] for g in out["gaps"][:5]] == ["high"] * 5


def test_a_wrong_shape_is_an_error_not_a_crash(client, fake, q):
    fake({"organisation_summary": "x", "gaps": "not a list"})
    r = upload(client, [txt()], **CONSENT)
    assert r.status_code == 502 and "unexpected shape" in r.text
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


def test_schema_is_strict_on_every_object():
    def walk(s):
        if s.get("type") == "object":
            assert s["additionalProperties"] is False and set(s["required"]) == set(s["properties"])
            for p in s["properties"].values():
                walk(p)
        if s.get("type") == "array":
            walk(s["items"])
    walk(plancheck.SCHEMA)


# ---------- asking suppliers reuses the existing ask flow

def test_ask_my_suppliers_reaches_every_linked_supplier(client, fake, q):
    fake()
    pid = created_id(upload(client, [txt()], **CONSENT))
    report = json.loads(q("SELECT report_json FROM plan_checks")[0][0])
    i_bank = next(i for i, s in enumerate(report["supplier_questions"]) if s["question_key"] == "devices")
    i_new = next(i for i, s in enumerate(report["supplier_questions"]) if not s["question_key"])
    devices = q("SELECT id FROM questions WHERE key = 'devices'")[0][0]
    client.post(f"/c/1/plan-check/{pid}/ask", data={"index": i_bank})
    assert sorted(q("SELECT supplier_id FROM requests WHERE charity_id = 1 AND question_id = ?", devices)) == [(1,), (2,)]
    for _ in range(2):  # pressing twice doesn't duplicate the new question
        client.post(f"/c/1/plan-check/{pid}/ask", data={"index": i_new})
    new = q("SELECT id FROM questions WHERE raised_by = 1")
    assert len(new) == 1
    assert len(q("SELECT 1 FROM requests WHERE question_id = ?", new[0][0])) == 2
    assert q("SELECT COUNT(*) FROM audit WHERE record_type = 'question' AND action = 'create'") == [(1,)]
