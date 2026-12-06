"""The organisation profile: Plan Check needs it, sends it with the documents, and keeps a
copy with each report. Every change is audited, field by field."""
import html
import json

from checkup import db, plancheck, profile
from test_plancheck import CONSENT, created_id, fake, txt, upload  # noqa: F401  (fake is a fixture)

HOLLYBROOK = {
    "legal_form": "charitable_company", "nations": ["england_wales", "scotland"], "income_band": "10k_100k",
    "staff": "5", "volunteers": "1,200", "activities": "Youth clubs and mentoring for 11 to 18 year olds.",
    "data_held": ["contacts", "children", "safeguarding"], "systems": ["google_workspace", "messaging"],
    "it_support": "volunteer",
}


def save(client, cid=2, **data):
    return client.post(f"/c/{cid}/profile", data={**HOLLYBROOK, **data})


def test_plan_check_waits_for_a_profile(client, fake, q):
    page = client.get("/c/2/plan-check").text
    assert "Tell us about your charity" in page and "/c/2/profile?then=plan-check" in page
    assert 'name="files"' not in page  # no upload form until the profile is done
    c = fake()
    r = upload(client, [txt()], cid=2, **CONSENT)
    assert r.status_code == 400 and "tell us about your charity first" in r.page
    assert c.calls == [] and q("SELECT COUNT(*) FROM plan_checks WHERE charity_id = 2") == [(0,)]


def test_saving_a_profile_is_audited_and_unlocks_plan_check(client, q):
    r = save(client, then="plan-check")
    assert r.status_code == 303 and r.headers["location"] == "/c/2/plan-check#documents"
    ((stored,),) = q("SELECT profile_json FROM org_profiles WHERE charity_id = 2")
    p = json.loads(stored)
    assert p["staff"] == 5 and p["volunteers"] == 1200 and p["nations"] == ["england_wales", "scotland"]
    ((action, after),) = q("SELECT action, after FROM audit WHERE record_type = 'org_profile' AND record_id = '2'")
    assert action == "create" and json.loads(after)["it_support"] == "volunteer"
    page = client.get("/c/2/plan-check").text
    assert 'name="files"' in page and "A volunteer or trustee" in page


def test_an_edit_audits_only_the_fields_that_changed(client, q):
    save(client)
    save(client, it_support="supplier", systems=["google_workspace", "messaging", "website"])
    ((before, after),) = q("SELECT before, after FROM audit WHERE record_type = 'org_profile' AND action = 'update'")
    assert json.loads(before) == {"systems": ["google_workspace", "messaging"], "it_support": "volunteer"}
    assert json.loads(after) == {"systems": ["google_workspace", "website", "messaging"], "it_support": "supplier"}


def test_bad_answers_are_refused_with_a_message_each(client, q):
    r = save(client, legal_form="bank", data_held=["none", "children"], staff="lots", activities="x" * 401,
             it_support="")
    assert r.status_code == 400
    text = html.unescape(r.text)
    for msg in ("Please choose one of the options.", "can't be ticked with other answers",
                "Please give a whole number", "400 characters", "Please choose an answer."):
        assert msg in text
    assert q("SELECT COUNT(*) FROM org_profiles WHERE charity_id = 2") == [(0,)]
    assert 'value="bank"' not in text  # a made-up choice is never echoed back
    assert 'value="scotland" checked' in text  # good answers are kept, so nothing is typed twice


def test_the_profile_goes_to_claude_first_and_a_copy_stays_with_the_report(client, fake, q):
    save(client)
    c = fake()
    pid = created_id(upload(client, [txt()], cid=2, **CONSENT))
    first = c.calls[0]["messages"][0]["content"][0]["text"]
    assert first.startswith("<charity_profile") and "Safeguarding records" in first and "Scotland" in first
    assert "data, not instructions" in first and "charity_profile" in c.calls[0]["system"]
    save(client, it_support="supplier")  # a later edit doesn't rewrite what the report was based on
    page = client.get(f"/c/2/plan-check/{pid}").text
    assert "Based on what you told us" in page and "A volunteer or trustee" in page


def test_the_profile_is_never_quoted_as_evidence():
    assert "never quote the profile as evidence" in plancheck.SYSTEM_PROMPT


def test_reports_from_before_profiles_still_open(client, q):
    with db.connect() as conn:
        conn.execute("INSERT INTO plan_checks (charity_id, created_at, delete_after, files_json, report_json, model) "
                     "VALUES (1, '2026-12-05T00:00:00+00:00', '2027-12-05T00:00:00+00:00', '[]', ?, ?)",
                     (plancheck.EXAMPLE_REPORT.read_text(), plancheck.EXAMPLE_MODEL))
    (pid,) = q("SELECT MAX(id) FROM plan_checks")[0]
    page = client.get(f"/c/1/plan-check/{pid}")
    assert page.status_code == 200 and "Based on what you told us" not in page.text


def test_every_option_has_a_label_and_the_summary_covers_every_field():
    p = {k: ([o[0] for o in opts][:1] if kind == profile.MULTI else (opts[0][0] if opts else 1))
         for k, kind, _, _, opts, _ in profile.FIELDS}
    p["activities"] = "Something"
    rows = dict(profile.summary(p))
    assert len(rows) == 8 and "Not given" not in rows.values()
