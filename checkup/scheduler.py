"""Housekeeping jobs that run on a timer while the app is up (docs/retention.md).

One asyncio task, started and stopped by the app's lifespan (checkup/main.py). Each job has a
name and a cadence. The task wakes up, runs whatever is due, and sleeps until the next job is due.
Jobs are given "now", so tests move a fake clock instead of sleeping.

The start-up run stays in db.init(), so the daily jobs start their clock at start-up. Last-run
times are kept in memory only: a restart starts the clock again. That's fine for daily jobs that
also run on start-up; a monthly job should either run on start-up too, or pass `last_run` read
from its own latest audit entry.

Off switch: SWEEPS_ENABLED=false (the tests set it). The start-up run in db.init() still happens.
"""
import asyncio
import logging
import os
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Awaitable, Callable

from . import db

DAILY = timedelta(days=1)
MONTHLY = timedelta(days=30)
MAX_SLEEP = timedelta(hours=1)  # wake at least hourly, so a suspended laptop or clock change can't stall a job

log = logging.getLogger(__name__)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def sweeps_enabled() -> bool:
    return os.environ.get("SWEEPS_ENABLED", "true").strip().lower() not in {"false", "0", "no", "off"}


@dataclass
class Job:
    name: str
    every: timedelta
    run: Callable[[datetime], object]  # given "now"; returns a count (or anything) for the log line
    last_run: datetime | None = None   # None: due at once

    def next_run(self) -> datetime | None:
        return None if self.last_run is None else self.last_run + self.every

    def due(self, now: datetime) -> bool:
        return self.last_run is None or now >= self.next_run()


class Scheduler:
    def __init__(self, clock: Callable[[], datetime] = utc_now,
                 sleep: Callable[[float], Awaitable] = asyncio.sleep):
        self.clock = clock
        self.sleep = sleep
        self.jobs: list[Job] = []

    def add(self, name: str, every: timedelta, run: Callable[[datetime], object],
            last_run: datetime | None = None) -> Job:
        if any(j.name == name for j in self.jobs):
            raise ValueError(f"job {name!r} is already registered")
        job = Job(name, every, run, last_run)
        self.jobs.append(job)
        return job

    def run_due(self, now: datetime | None = None) -> list[str]:
        """Run every job that is due at `now`. One failing job doesn't stop the others; it is
        tried again at its next slot rather than in a tight loop. Returns the names that ran."""
        now = now or self.clock()
        ran = []
        for job in self.jobs:
            if not job.due(now):
                continue
            try:
                result = job.run(now)
                print(f"{job.name}: {result}")
            except Exception:
                log.exception("scheduled job %s failed", job.name)
            job.last_run = now
            ran.append(job.name)
        return ran

    def seconds_until_next(self, now: datetime) -> float:
        upcoming = [j.next_run() or now for j in self.jobs]
        wait = min(upcoming, default=now + MAX_SLEEP) - now
        return max(1.0, min(wait, MAX_SLEEP).total_seconds())

    async def run_forever(self) -> None:
        """Until cancelled. The jobs use SQLite and the file system, so they run in a thread
        and never block requests."""
        while True:
            now = self.clock()
            await asyncio.to_thread(self.run_due, now)
            await self.sleep(self.seconds_until_next(self.clock()))


def build(started: datetime | None = None) -> Scheduler:
    """The app's jobs. db.init() has just run the sweeps on start-up, so the daily clock starts now.
    Add a job here with its name and cadence, e.g. the monthly audit prune (#22)."""
    started = started or utc_now()
    s = Scheduler()
    s.add("plan check sweep", DAILY, lambda now: db.run_sweep(db.sweep_plan_checks, now), last_run=started)
    s.add("orphan file sweep", DAILY, lambda now: db.run_sweep(db.sweep_orphans, now), last_run=started)
    return s
