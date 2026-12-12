"""The daily clean-up schedule (#21): when jobs are due, the "now" each sweep is given, and the
background task's start and stop. Nothing here sleeps: the clock is moved by hand."""
import asyncio
import json
import os
import threading
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from checkup import db, scheduler
from checkup.main import app
from checkup.scheduler import DAILY, MAX_SLEEP, MONTHLY, Scheduler

T0 = datetime(2026, 12, 12, 3, 0, tzinfo=timezone.utc)


def recorder():
    calls = []
    return calls, lambda now: calls.append(now) or len(calls)


# ---------- when jobs are due

def test_daily_job_runs_once_a_day_from_its_last_run():
    calls, job = recorder()
    s = Scheduler()
    s.add("daily", DAILY, job, last_run=T0)  # the start-up run has just happened
    assert s.run_due(T0) == []
    assert s.run_due(T0 + timedelta(hours=23, minutes=59)) == []
    assert s.run_due(T0 + DAILY) == ["daily"]
    assert s.run_due(T0 + DAILY + timedelta(hours=1)) == []
    assert s.run_due(T0 + 2 * DAILY) == ["daily"]
    assert calls == [T0 + DAILY, T0 + 2 * DAILY]  # each run is given "now"


def test_a_job_with_no_last_run_is_due_at_once():
    calls, job = recorder()
    s = Scheduler()
    s.add("fresh", DAILY, job)
    assert s.run_due(T0) == ["fresh"] and calls == [T0]


def test_a_monthly_job_sits_beside_the_daily_ones():
    s = Scheduler()
    s.add("daily", DAILY, lambda now: 0, last_run=T0)
    s.add("monthly", MONTHLY, lambda now: 0, last_run=T0)
    ran = [name for day in range(1, 61) for name in s.run_due(T0 + day * DAILY)]
    assert ran.count("daily") == 60 and ran.count("monthly") == 2


def test_a_failing_job_does_not_stop_the_others_and_waits_for_its_next_slot():
    calls, job = recorder()
    s = Scheduler()

    def broken(now):
        raise RuntimeError("disk full")
    s.add("broken", DAILY, broken, last_run=T0)
    s.add("fine", DAILY, job, last_run=T0)
    assert s.run_due(T0 + DAILY) == ["broken", "fine"] and len(calls) == 1
    assert s.run_due(T0 + DAILY + timedelta(minutes=1)) == []  # no tight retry loop


def test_job_names_are_unique():
    s = Scheduler()
    s.add("sweep", DAILY, lambda now: 0)
    with pytest.raises(ValueError):
        s.add("sweep", DAILY, lambda now: 0)


def test_sleeps_until_the_next_job_but_wakes_at_least_hourly():
    s = Scheduler()
    s.add("daily", DAILY, lambda now: 0, last_run=T0)
    assert s.seconds_until_next(T0) == MAX_SLEEP.total_seconds()
    assert s.seconds_until_next(T0 + DAILY - timedelta(minutes=5)) == 300
    assert s.seconds_until_next(T0 + 2 * DAILY) == 1.0  # overdue: run straight away, never a negative sleep


def test_the_loop_runs_the_daily_job_each_day_without_sleeping():
    clock = {"now": T0}
    calls, job = recorder()

    async def fake_sleep(seconds):
        clock["now"] += timedelta(seconds=seconds)
        if clock["now"] > T0 + 3 * DAILY + timedelta(hours=1):
            raise asyncio.CancelledError

    s = Scheduler(clock=lambda: clock["now"], sleep=fake_sleep)
    s.add("daily", DAILY, job, last_run=T0)
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(s.run_forever())
    assert calls == [T0 + DAILY, T0 + 2 * DAILY, T0 + 3 * DAILY]


@pytest.mark.parametrize("value, on", [(None, True), ("true", True), ("1", True),
                                       ("false", False), ("False", False), ("0", False), ("off", False)])
def test_off_switch(monkeypatch, value, on):
    if value is None:
        monkeypatch.delenv("SWEEPS_ENABLED", raising=False)
    else:
        monkeypatch.setenv("SWEEPS_ENABLED", value)
    assert scheduler.sweeps_enabled() is on


# ---------- the sweeps use the "now" they are given

def add_plan_check(delete_after: datetime) -> int:
    with db.connect() as conn:
        return conn.execute(
            "INSERT INTO plan_checks (charity_id, created_at, delete_after, files_json, report_json, model) "
            "VALUES (1, ?, ?, '[]', '{}', 'test')",
            ((delete_after - timedelta(days=365)).isoformat(timespec="seconds"),
             delete_after.isoformat(timespec="seconds"))).lastrowid


def system_audit(q, record_type):
    return q("SELECT at, after FROM audit WHERE actor = 'system' AND record_type = ?", record_type)


def test_plan_check_sweep_deletes_by_the_given_now(client, q):
    expires = T0 + timedelta(days=10)
    pid = add_plan_check(expires)
    assert db.run_sweep(db.sweep_plan_checks, expires - timedelta(seconds=1)) == 0
    assert q("SELECT id FROM plan_checks") == [(pid,)] and system_audit(q, "plan_check") == []
    later = expires + timedelta(days=1)
    assert db.run_sweep(db.sweep_plan_checks, later) == 1
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]
    ((at, after),) = system_audit(q, "plan_check")
    assert at == later.isoformat(timespec="seconds") and json.loads(after)["expired_deleted"] == 1
    assert db.run_sweep(db.sweep_plan_checks, later) == 0  # safe to run twice
    assert len(system_audit(q, "plan_check")) == 1


def test_plan_check_sweep_handles_a_now_in_another_time_zone(client, q):
    add_plan_check(T0)
    an_hour_before_in_utc_plus_2 = (T0 - timedelta(hours=1)).astimezone(timezone(timedelta(hours=2)))
    assert db.run_sweep(db.sweep_plan_checks, an_hour_before_in_utc_plus_2) == 0


def test_orphan_sweep_waits_24_hours_from_the_given_now(client, q):
    orphan = db.UPLOAD_DIR / "orphan.pdf"
    orphan.write_bytes(b"%PDF-")
    made = datetime(2026, 12, 1, tzinfo=timezone.utc)
    os.utime(orphan, (made.timestamp(), made.timestamp()))
    assert db.run_sweep(db.sweep_orphans, made + timedelta(hours=23)) == 0 and orphan.exists()
    assert db.run_sweep(db.sweep_orphans, made + timedelta(hours=25)) == 1 and not orphan.exists()
    ((at, after),) = system_audit(q, "upload_file")
    assert json.loads(after) == {"orphans_deleted": 1, "reason": "orphan: 24 hours"}  # a count, never a name
    assert db.run_sweep(db.sweep_orphans, made + timedelta(hours=26)) == 0  # safe to run twice


def test_the_app_schedule_sweeps_a_day_after_start_up(client, q):
    s = scheduler.build(started=T0)
    assert sorted(j.name for j in s.jobs) == ["orphan file sweep", "plan check sweep"]
    add_plan_check(T0 + timedelta(hours=1))
    assert s.run_due(T0 + timedelta(hours=2)) == []  # the start-up run counts as today's
    assert q("SELECT COUNT(*) FROM plan_checks") == [(1,)]
    assert s.run_due(T0 + DAILY) == ["plan check sweep", "orphan file sweep"]
    assert q("SELECT COUNT(*) FROM plan_checks") == [(0,)]


# ---------- the background task starts with the app and stops with it

def test_lifespan_starts_and_stops_the_loop_when_switched_on(monkeypatch):
    ran = threading.Event()
    s = Scheduler()
    s.add("probe", DAILY, lambda now: ran.set())
    monkeypatch.setenv("SWEEPS_ENABLED", "true")
    monkeypatch.setattr(scheduler, "build", lambda: s)
    with TestClient(app):
        assert ran.wait(5), "the scheduled job never ran"
    # leaving the block shuts the app down; the task is cancelled without an error


def test_lifespan_starts_nothing_when_switched_off(monkeypatch):
    def must_not_build():
        raise AssertionError("scheduler built while switched off")
    monkeypatch.setattr(scheduler, "build", must_not_build)
    with TestClient(app):
        pass
