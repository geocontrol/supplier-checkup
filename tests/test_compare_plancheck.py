"""tools/compare_plancheck.py and the Riverside expected findings (issue #11). All offline."""
import json
import socket
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import compare_plancheck as cmp  # noqa: E402
from checkup import plancheck  # noqa: E402


def gap(title, found="", evidence="minutes", severity="high"):
    return {"title": title, "what_we_found": found, "evidence": evidence, "why_it_matters": "x",
            "first_step": "y", "severity": severity}


def report(gaps, keys=(), resources=()):
    return {"gaps": gaps, "supplier_questions": [{"question_key": k, "question": "q", "why": "w"} for k in keys],
            "resources": list(resources)}


# ---------- the expected-findings file

def test_expected_findings_load_and_point_at_real_documents():
    e = cmp.load_expected()
    assert len(e["gaps"]) >= 8 and e["false_findings"]
    names = {n for n, _ in plancheck.sample_files()}
    assert set(e["documents"]) == names  # every sample document is covered, and nothing else
    for g in e["gaps"]:
        assert set(g["sources"]) <= names


def test_a_malformed_expected_file_is_refused(tmp_path):
    good = json.loads(cmp.EXPECTED.read_text())
    for doc in good["documents"]:
        (tmp_path / doc).write_text("x")
    bad = dict(good, gaps=[dict(good["gaps"][0], sources=["missing.md"])])
    (tmp_path / "e.json").write_text(json.dumps(bad))
    with pytest.raises(ValueError):
        cmp.load_expected(tmp_path / "e.json")


# ---------- scoring

def test_the_example_report_scores_the_same_every_time():
    s = cmp.score(plancheck.example_report(), cmp.load_expected())
    assert s == cmp.score(plancheck.example_report(), cmp.load_expected())
    assert (s["gaps_found"], s["gaps_expected"], s["report_gaps"]) == (8, 9, 8)
    assert s["missed"] == ["retention-indefinite"]  # folded into the policy gap: one finding, not two
    assert s["unmatched_gaps"] == [] and s["false_findings"] == []
    assert s["question_keys_fit"] == 1.0 and s["resources_fit"] == 1.0


def test_one_report_gap_counts_towards_one_expected_gap():
    e = cmp.load_expected()
    s = cmp.score(report([gap("Backups never restored, and the spreadsheet is on a shared laptop")]), e)
    assert s["gaps_found"] == 1


def test_unsupported_claims_and_unknown_gaps_are_counted():
    e = cmp.load_expected()
    s = cmp.score(report([gap("No two-step sign-in on email"), gap("The café needs a new fridge")],
                         keys=["exit", "monitoring"], resources=["ncsc_backups", "charity_digital_code"]), e)
    assert s["false_findings"] == ["no-two-step"]
    assert s["unmatched_gaps"] == ["The café needs a new fridge"]
    assert s["question_keys_fit"] == 0.5 and s["resources_fit"] == 0.5


# ---------- running

@pytest.fixture
def no_network(monkeypatch):
    def refuse(*a, **k):
        raise AssertionError("tried to use the network")
    monkeypatch.setattr(socket, "create_connection", refuse)
    monkeypatch.setattr(socket.socket, "connect", refuse)
    monkeypatch.setattr(plancheck, "make_client", refuse)  # the real client must never be made


def test_without_live_it_runs_both_arms_with_the_fake_and_no_network(no_network, tmp_path, capsys):
    assert cmp.main(["--runs", "2", "--out", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "| docs-only |" in out and "| docs+profile |" in out and "fake (example report)" in out
    [saved] = tmp_path.glob("*-fake.json")
    data = json.loads(saved.read_text())
    assert data["live"] is False and set(data["arms"]) == {"docs-only", "docs+profile"}
    assert all(len(a["runs"]) == 2 and a["summary"]["failed"] == 0 for a in data["arms"].values())


def test_each_arm_sends_its_own_profile_block(no_network):
    calls = []

    class Recorder(cmp.FakeClient):
        def stream(self, **kw):
            calls.append(kw["messages"][0]["content"][0]["text"])
            return super().stream(**kw)
    cmp.run(runs=1, make_client=Recorder)
    no_profile, with_profile = calls
    assert no_profile == cmp.NO_PROFILE and no_profile.strip()  # never empty: the API rejects empty text
    assert with_profile.startswith('<charity_profile confirmed="')


def test_a_bad_reply_is_a_failed_run_not_a_crash(no_network):
    class Broken(cmp.FakeClient):
        def stream(self, **kw):
            cm = super().stream(**kw)
            cm.get_final_message().content[0].text = "not json"
            return cm
    original = plancheck.make_client
    res = cmp.run(arms=["docs-only"], runs=1, make_client=Broken)
    row = res["arms"]["docs-only"]["runs"][0]
    assert row["ok"] is False and "unexpected shape" in row["error"]
    assert res["arms"]["docs-only"]["summary"]["failed"] == 1
    assert plancheck.make_client is original  # put back after the run


def test_bad_arguments_are_refused():
    with pytest.raises(SystemExit):
        cmp.main(["--arms", "docs+magic"])
    with pytest.raises(SystemExit):
        cmp.main(["--runs", "0"])
