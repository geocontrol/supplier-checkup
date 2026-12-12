"""Run every test against a throwaway database and file store, never data/."""
import os
import sys
import tempfile
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from checkup import db  # noqa: E402

os.environ["SWEEPS_ENABLED"] = "false"  # no background loop unless a test turns it on

_tmp = Path(tempfile.mkdtemp(prefix="checkup-test-"))
db.DATA_DIR = _tmp
db.DB_PATH = _tmp / "checkup.db"
db.UPLOAD_DIR = _tmp / "uploads"

from fastapi.testclient import TestClient  # noqa: E402
from checkup.main import app  # noqa: E402  (imports after the paths are patched)


@pytest.fixture
def client():
    db.init(reset=True)  # fresh seeded demo data for every test
    return TestClient(app, follow_redirects=False)


@pytest.fixture
def q(client):
    def query(sql, *args):
        with db.connect() as conn:
            return [tuple(r) for r in conn.execute(sql, args).fetchall()]
    return query


@pytest.fixture(autouse=True)
def no_claude(monkeypatch):
    """No test ever reaches the network: by default analysis behaves as if it isn't switched on.
    Tests that need a reply put a fake client in place of plancheck.make_client."""
    from checkup import plancheck

    def off():
        raise plancheck.NotSwitchedOn()
    monkeypatch.setattr(plancheck, "make_client", off)
