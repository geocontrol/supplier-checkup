"""The rules that matter most: nothing leaks between charities, every change is
audited, files don't outlive their records, and personal data is masked."""
import sqlite3

import pytest

from checkup import db


def answer(client, sid, qid, body, scope="baseline"):
    return client.post(f"/s/{sid}/answer", data={"question_id": qid, "body": body, "scope": scope})


# ---------- sharing: no leaks between charities

def test_tailored_answer_only_reaches_its_charity(client):
    answer(client, 1, 3, "Only for Hollybrook, version 1", scope="2")
    answer(client, 1, 3, "Only for Hollybrook, version 2", scope="2")
    assert "Only for Hollybrook" not in client.get("/c/1/s/1").text  # neither the answer nor its history
    hollybrook = client.get("/c/2/s/1").text
    assert "version 2" in hollybrook and "version 1" in hollybrook  # current answer + earlier version


def test_private_verdict_stays_private(client):
    client.post("/c/1/s/1/assess", data={"question_id": 1, "verdict": "concern", "note": "Riverside-only note"})
    for url in ("/c/2/s/1", "/c/2/report", "/s/1"):
        assert "Riverside-only note" not in client.get(url).text, url
    assert "Riverside-only note" in client.get("/c/1/report").text


def test_supplier_cannot_answer_for_a_charity_it_does_not_serve(client, q):
    before = q("SELECT COUNT(*) FROM audit")[0][0]
    r = answer(client, 2, 3, "sneaky", scope="2")  # Copperbeech doesn't work with Hollybrook
    assert r.status_code == 404
    assert q("SELECT COUNT(*) FROM answers WHERE body = 'sneaky'")[0][0] == 0
    assert q("SELECT COUNT(*) FROM audit")[0][0] == before  # nothing changed, nothing logged


def test_charity_cannot_open_an_unlinked_supplier_or_report(client):
    assert client.get("/c/2/s/2").status_code == 404
    assert client.get("/c/99/report").status_code == 404


# ---------- audit log (R2.1)

def test_answer_update_keeps_id_and_writes_before_and_after(client, q):
    (aid, old), = q("SELECT id, body FROM answers WHERE supplier_id = 1 AND question_id = 2 AND charity_id IS NULL")
    answer(client, 1, 2, "New wording")
    assert q("SELECT id FROM answers WHERE supplier_id = 1 AND question_id = 2 AND charity_id IS NULL")[0][0] == aid
    (actor, before, after), = q("SELECT actor, before, after FROM audit WHERE record_type = 'answer' "
                                "AND record_id = ? AND action = 'update'", str(aid))
    assert actor == "supplier:1" and old in before and "New wording" in after


def test_audit_log_is_append_only(client):
    with db.connect() as conn:
        for sql in ("UPDATE audit SET actor = 'x'", "DELETE FROM audit"):
            with pytest.raises(sqlite3.DatabaseError, match="append-only"):
                conn.execute(sql)


def test_board_report_is_audited_as_an_export(client, q):
    client.get("/c/1/report")
    assert q("SELECT actor FROM audit WHERE action = 'export' AND record_type = 'board_report'") == [("charity:1",)]


# ---------- files (R1.3)

def test_replace_and_remove_delete_files(client, q):
    up = lambda **extra: client.post("/s/1/evidence", data={"kind": "cyber_essentials", **extra},
                                     files={"file": ("ce.pdf", b"%PDF-1.7\nfake", "application/pdf")})
    up()
    first = q("SELECT MAX(id) FROM evidence")[0][0]
    up(replaces=str(first))
    assert len(list(db.UPLOAD_DIR.iterdir())) == 1
    second = q("SELECT MAX(id) FROM evidence")[0][0]
    client.post(f"/s/1/evidence/{second}/delete")
    assert list(db.UPLOAD_DIR.iterdir()) == []


def test_reset_clears_the_file_store(client):
    (db.UPLOAD_DIR / "leftover.pdf").write_bytes(b"x")
    client.post("/reset")
    assert list(db.UPLOAD_DIR.iterdir()) == []


# ---------- masking (R1.4)

def test_contact_email_masked_until_an_audited_reveal(client, q):
    assert "h***@larkspur.example" in client.get("/c/1/s/1").text
    assert "help@larkspur.example" not in client.get("/c/1/s/1?reveal=true").text  # no back door
    assert "help@larkspur.example" in client.post("/c/1/s/1/reveal-contact").text
    assert q("SELECT actor FROM audit WHERE action = 'unmask'") == [("charity:1",)]


def test_audit_entries_mask_emails(client, q):
    client.post("/c/1/suppliers", data={"name": "Test Co", "contact_email": "jo@test.example"})
    (after,), = q("SELECT after FROM audit WHERE record_type = 'supplier' AND action = 'create'")
    assert "j***@test.example" in after and "jo@test.example" not in after


# ---------- open trust layer: only what was published, nothing private

def test_open_data_never_contains_private_data(client):
    client.post("/c/1/s/1/assess", data={"question_id": 1, "verdict": "concern", "note": "PRIVATE-NOTE"})
    answer(client, 1, 3, "TAILORED-SECRET", scope="2")
    for url in ("/open-data.json", "/directory", "/suppliers/1", "/trust/1"):
        body = client.get(url).text
        for secret in ("PRIVATE-NOTE", "TAILORED-SECRET", "help@larkspur.example", "h***@larkspur.example", "concern"):
            assert secret not in body, (url, secret)


def test_unpublished_profiles_and_trust_centres_are_not_public(client):
    assert client.get("/suppliers/2").status_code == 404
    assert client.get("/trust/2").status_code == 404
    data = client.get("/open-data.json").json()
    assert {s["name"] for s in data["suppliers"]} == {"Larkspur IT Support", "Oakfield Digital Co-op"}
    assert "CC BY-SA 4.0" in data["licence"]["name"]


def test_trust_centre_names_suppliers_only_with_both_consents(client):
    assert "Larkspur" not in client.get("/trust/1").text.split("<main>")[1]  # charity hasn't opted in
    client.post("/c/1/trust", data={"publish": "1", "name_suppliers": "1"})
    page = client.get("/trust/1").text.split("<main>")[1]
    assert "Larkspur IT Support" in page          # published its profile
    assert "Copperbeech" not in page              # hasn't, so stays unnamed


def test_publishing_needs_licence_agreement_and_is_audited(client, q):
    assert client.post("/s/2/publish", data={"publish": "1"}).status_code == 400
    assert client.get("/suppliers/2").status_code == 404
    client.post("/s/2/publish", data={"publish": "1", "agree": "1"})
    assert client.get("/suppliers/2").status_code == 200
    assert q("SELECT actor FROM audit WHERE record_type = 'supplier_profile'") == [("supplier:2",)]
    client.post("/s/2/publish", data={})  # unpublish
    assert client.get("/suppliers/2").status_code == 404


def test_self_sign_up_is_private_until_published(client, q):
    r = client.post("/join", data={"name": "New Co", "services": "Websites", "contact_email": "a@new.example"})
    sid = int(r.headers["location"].split("/")[2].split("?")[0])
    assert client.get(f"/suppliers/{sid}").status_code == 404
    assert "New Co" not in client.get("/directory").text.split("<main>")[1]
    assert "Shared question pool" in client.get(f"/s/{sid}").text


# ---------- suppliers get context, not model answers

def test_supplier_page_never_shows_model_answers(client):
    from checkup.questions import BASELINE_QUESTIONS
    for sid in (1, 2, 3):
        r = client.get(f"/s/{sid}")
        if r.status_code != 200:
            continue
        assert "good answer" not in r.text.lower()
        for qn in BASELINE_QUESTIONS:
            assert qn["good"] not in r.text
        head = r.text.split("</title>")[0]
        assert "<form" not in head  # the page title holds only the title


def test_talking_it_guide_renders_and_hands_out_no_model_answers(client):
    from checkup.questions import BASELINE_QUESTIONS
    r = client.get("/talking-it")
    assert r.status_code == 200 and "Phrasebook" in r.text
    for qn in BASELINE_QUESTIONS:
        assert qn["good"] not in r.text


# ---------- the slides stay in the repo but are no longer served

def test_slides_are_not_served(client):
    assert client.get("/slides").status_code == 404
    assert client.get("/static/slides.html").status_code == 404


# ---------- every "How this works" link lands on a real section

def test_how_it_works_links_point_at_real_sections(client):
    import re
    how = client.get("/how-it-works").text
    ids = set(re.findall(r'id="([^"]+)"', how))
    for anchor in ("overview", "plan-check", "supplier-check-up", "board-report", "talking-it", "open", "privacy", "coming"):
        assert anchor in ids, anchor
    pages = ["/", "/c/1", "/c/2", "/c/1/s/1", "/s/1", "/s/2", "/c/1/plan-check", "/c/2/plan-check", "/c/1/profile", "/c/1/report", "/directory", "/join"]
    for url in pages:
        for anchor in re.findall(r'href="/how-it-works#([^"]+)"', client.get(url).text):
            assert anchor in ids, (url, anchor)
