"""The three post-quantum readiness questions (issue #14)."""
from checkup import db
from checkup.questions import BASELINE_QUESTIONS

KEYS = ("crypto-where", "crypto-pqc-plan", "crypto-keys")
NEW = [q for q in BASELINE_QUESTIONS if q["key"] in KEYS]


def test_three_questions_each_complete_and_in_an_existing_ncsc_area():
    assert [q["key"] for q in NEW] == list(KEYS)
    older_areas = {q["ncsc"] for q in BASELINE_QUESTIONS if q["key"] not in KEYS}
    for q in NEW:
        assert q["topic"] == "Encryption"
        assert all(q[f].strip() for f in ("text", "why", "good", "red"))
        assert q["ncsc"] in older_areas  # no new NCSC area invented


def test_post_quantum_is_explained_where_it_first_appears():
    first = next(q for q in BASELINE_QUESTIONS if "post-quantum" in q["why"].lower())
    assert first["key"] == "crypto-pqc-plan"
    assert first["why"].startswith("Post-quantum encryption is designed to")


def test_an_existing_database_picks_them_up_without_a_reset(client, q):
    with db.connect() as conn:
        conn.execute(f"DELETE FROM questions WHERE key IN ({','.join('?' * len(KEYS))})", KEYS)
    assert q(f"SELECT COUNT(*) FROM questions WHERE key IN ({','.join('?' * len(KEYS))})", *KEYS) == [(0,)]
    db.init()  # what every start does: no reset
    rows = q(f"SELECT key, topic, ncsc FROM questions WHERE key IN ({','.join('?' * len(KEYS))}) ORDER BY id", *KEYS)
    assert rows == [(x["key"], "Encryption", x["ncsc"]) for x in NEW]
    assert q("SELECT COUNT(*) FROM questions WHERE key IS NOT NULL")[0][0] == len(BASELINE_QUESTIONS)


def test_they_appear_for_charities_with_their_explainers(client):
    guide = client.get("/guide").text
    page = client.get("/c/1/s/1").text
    for x in NEW:
        assert x["text"].replace("'", "&#39;") in guide or x["text"] in guide
        assert x["text"].replace("'", "&#39;") in page or x["text"] in page
