"""Compare Plan Check with and without the organisation profile, on the Riverside samples.

    uv run python tools/compare_plancheck.py                 # fake client: free, no network
    uv run python tools/compare_plancheck.py --live --runs 3 # real Claude API: costs money (#8)

Two arms, each run N times (default 3) over the three fictional sample documents:
  docs-only      the documents, with a one-line "no profile was given" block where the profile goes
  docs+profile   the documents, with Riverside's seeded profile, as Plan Check sends it today

Each report is checked by plancheck.validate() (a failure counts as a failed run, not a crash), then
scored against samples/riverside/expected-findings.json: expected gaps found, report gaps that match
nothing expected, claims the documents don't support, question-bank keys and resources that fit,
tokens and wall time. Results go to data/comparisons/<timestamp>.json (data/ is git-ignored), and a
short Markdown table is printed.

Without --live the Anthropic client is never created: every call goes to a fake that returns the
hand-written example report. With --live it prints how many API calls it will make before starting.
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from checkup import plancheck, profile  # noqa: E402
from checkup.db import RIVERSIDE_PROFILE  # noqa: E402

EXPECTED = ROOT / "samples" / "riverside" / "expected-findings.json"
OUT_DIR = ROOT / "data" / "comparisons"
ARMS = ("docs-only", "docs+profile")
NO_PROFILE = ("<charity_profile>\nNo profile was given. Judge the charity from its documents alone.\n"
              "</charity_profile>")


# ---------- expected findings ----------

def load_expected(path: Path = EXPECTED) -> dict:
    """Load and check the expected-findings file. Raises ValueError on a malformed file."""
    data = json.loads(path.read_text(encoding="utf-8"))
    docs = set(data.get("documents") or [])
    if not docs or not all((path.parent / d).is_file() for d in docs):
        raise ValueError("expected findings: every listed document must exist beside the file")
    ids = set()
    for kind in ("gaps", "false_findings"):
        for e in data.get(kind) or []:
            if not e.get("id") or e["id"] in ids:
                raise ValueError(f"expected findings: missing or repeated id in {kind}")
            ids.add(e["id"])
            m = e.get("match")
            if not m or not all(isinstance(s, list) and s and all(isinstance(w, str) and w for w in s) for s in m):
                raise ValueError(f"expected findings: {e['id']} needs non-empty match sets")
            if kind == "gaps":
                if e.get("area") not in plancheck.NEED_AREAS:
                    raise ValueError(f"expected findings: {e['id']} has an unknown area")
                if not set(e.get("sources") or []) <= docs or not e.get("sources"):
                    raise ValueError(f"expected findings: {e['id']} cites a document that isn't listed")
                if not set(e.get("question_keys") or []) <= set(plancheck.BANK):
                    raise ValueError(f"expected findings: {e['id']} names an unknown question key")
    if not data.get("gaps"):
        raise ValueError("expected findings: no gaps listed")
    if not set(data.get("fitting_resources") or []) <= set(plancheck.RESOURCES):
        raise ValueError("expected findings: unknown resource id")
    return data


def _matches(text: str, sets: list[list[str]]) -> bool:
    t = text.lower()
    return any(all(w.lower() in t for w in s) for s in sets)


def _assign(candidates: list[list[str]]) -> dict[int, str]:
    """Maximum one-to-one matching of report gaps to expected gap ids (augmenting paths).
    Deterministic: report gaps and their candidates are tried in order."""
    owner: dict[str, int] = {}

    def place(i: int, seen: set) -> bool:
        for eid in candidates[i]:
            if eid in seen:
                continue
            seen.add(eid)
            if eid not in owner or place(owner[eid], seen):
                owner[eid] = i
                return True
        return False
    for i in range(len(candidates)):
        place(i, set())
    return {i: eid for eid, i in owner.items()}


def score(report: dict, expected: dict) -> dict:
    """Score one validated report. Deterministic: same report, same numbers.
    Each report gap counts towards at most one expected gap."""
    unmatched, false_hits, candidates, flagged = [], set(), [], []
    for g in report["gaps"]:
        text = " ".join((g["title"], g["what_we_found"], g["evidence"]))
        bad = [f["id"] for f in expected["false_findings"] if _matches(text, f["match"])]
        false_hits.update(bad)
        flagged.append(bool(bad))
        candidates.append([e["id"] for e in expected["gaps"] if _matches(text, e["match"])])
    assigned = _assign(candidates)
    found = set(assigned.values())
    for i, g in enumerate(report["gaps"]):
        if i not in assigned and not flagged[i]:
            unmatched.append(g["title"])
    keys = [q["question_key"] for q in report["supplier_questions"] if q["question_key"]]
    expected_keys = {k for e in expected["gaps"] for k in e.get("question_keys") or []}
    res = report["resources"]
    fitting = set(expected["fitting_resources"])
    return {
        "gaps_expected": len(expected["gaps"]),
        "gaps_found": len(found),
        "found": sorted(found),
        "missed": sorted({e["id"] for e in expected["gaps"]} - found),
        "report_gaps": len(report["gaps"]),
        "unmatched_gaps": unmatched,
        "false_findings": sorted(false_hits),
        "question_keys_fit": round(sum(k in expected_keys for k in keys) / len(keys), 2) if keys else None,
        "resources_fit": round(sum(r in fitting for r in res) / len(res), 2) if res else None,
    }


# ---------- clients ----------

class FakeClient:
    """Stands in for anthropic.Anthropic() when --live isn't given: returns the example report."""

    def __init__(self):
        self.messages = self
        self.calls = 0

    def stream(self, **kw):
        self.calls += 1
        text = plancheck.EXAMPLE_REPORT.read_text(encoding="utf-8")
        msg = SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(type="text", text=text)],
                              usage=SimpleNamespace(input_tokens=0, output_tokens=0))

        class _S:
            def __enter__(s):
                return s

            def __exit__(s, *a):
                return False

            def get_final_message(s):
                return msg
        return _S()


class Metered:
    """Wraps a client so each run's token usage is recorded, without changing analyse()."""

    def __init__(self, inner):
        self.inner, self.messages, self.last = inner, self, None

    def stream(self, **kw):
        cm = self.inner.messages.stream(**kw)
        outer = self

        class _S:
            def __enter__(s):
                s.stream = cm.__enter__()
                return s

            def __exit__(s, *a):
                return cm.__exit__(*a)

            def get_final_message(s):
                msg = s.stream.get_final_message()
                outer.last = getattr(msg, "usage", None)
                return msg
        return _S()


# ---------- running ----------

def sample_blocks() -> list[dict]:
    return [plancheck.to_block(name, data) for name, data in plancheck.sample_files()]


def profile_text(arm: str) -> str:
    if arm == "docs+profile":
        return profile.as_prompt_text(RIVERSIDE_PROFILE, date.today().isoformat())
    return NO_PROFILE


def run(arms=ARMS, runs: int = 3, live: bool = False, expected: dict | None = None, make_client=None) -> dict:
    """Run every arm `runs` times and score each report. Returns the full results."""
    expected = expected or load_expected()
    base = make_client or (plancheck.make_client if live else FakeClient)
    blocks = sample_blocks()
    original = plancheck.make_client
    results = {"started": datetime.now(timezone.utc).isoformat(timespec="seconds"), "live": live,
               "model": plancheck.MODEL if live else "fake (example report)", "runs_per_arm": runs,
               "expected_version": expected.get("version"), "arms": {}}
    try:
        for arm in arms:
            rows = []
            for i in range(runs):
                meter = Metered(base())
                plancheck.make_client = lambda: meter
                t0 = time.monotonic()
                row = {"run": i + 1}
                try:
                    report = plancheck.analyse(blocks, profile_text(arm))
                    row.update(ok=True, score=score(report, expected))
                except plancheck.PlanCheckError as e:
                    row.update(ok=False, error=str(e))
                row["seconds"] = round(time.monotonic() - t0, 2)
                u = meter.last
                row["input_tokens"] = getattr(u, "input_tokens", None)
                row["output_tokens"] = getattr(u, "output_tokens", None)
                rows.append(row)
            results["arms"][arm] = {"runs": rows, "summary": summarise(rows)}
    finally:
        plancheck.make_client = original
    return results


def summarise(rows: list[dict]) -> dict:
    ok = [r for r in rows if r["ok"]]

    def mean(vals):
        vals = [v for v in vals if v is not None]
        return round(statistics.mean(vals), 2) if vals else None
    return {
        "runs": len(rows), "failed": len(rows) - len(ok),
        "gaps_found": mean(r["score"]["gaps_found"] for r in ok),
        "gaps_expected": ok[0]["score"]["gaps_expected"] if ok else None,
        "unmatched_gaps": mean(len(r["score"]["unmatched_gaps"]) for r in ok),
        "false_findings": mean(len(r["score"]["false_findings"]) for r in ok),
        "question_keys_fit": mean(r["score"]["question_keys_fit"] for r in ok),
        "resources_fit": mean(r["score"]["resources_fit"] for r in ok),
        "input_tokens": mean(r["input_tokens"] for r in ok),
        "output_tokens": mean(r["output_tokens"] for r in ok),
        "seconds": mean(r["seconds"] for r in ok),
    }


def table(results: dict) -> str:
    cols = [("Gaps found", lambda s: f"{s['gaps_found']} / {s['gaps_expected']}"),
            ("Unmatched gaps", lambda s: s["unmatched_gaps"]), ("False findings", lambda s: s["false_findings"]),
            ("Question keys fit", lambda s: s["question_keys_fit"]), ("Resources fit", lambda s: s["resources_fit"]),
            ("Tokens in", lambda s: s["input_tokens"]), ("Tokens out", lambda s: s["output_tokens"]),
            ("Seconds", lambda s: s["seconds"]), ("Failed runs", lambda s: f"{s['failed']} / {s['runs']}")]
    head = "| Arm | " + " | ".join(c for c, _ in cols) + " |"
    sep = "|---|" + "---|" * len(cols)
    lines = [f"Model: {results['model']} · {results['runs_per_arm']} runs per arm · {results['started']}", "",
             head, sep]
    for arm, a in results["arms"].items():
        s = a["summary"]
        lines.append(f"| {arm} | " + " | ".join("n/a" if s["gaps_found"] is None and c != "Failed runs" else str(f(s))
                                                for c, f in cols) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--arms", default=",".join(ARMS), help=f"comma-separated, from: {', '.join(ARMS)}")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--live", action="store_true", help="call the real Claude API (costs money)")
    ap.add_argument("--out", type=Path, default=OUT_DIR)
    a = ap.parse_args(argv)
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    if not arms or any(x not in ARMS for x in arms) or a.runs < 1:
        ap.error("unknown arm, or --runs below 1")
    expected = load_expected()
    if a.live:
        print(f"LIVE: {len(arms) * a.runs} calls to the Claude API ({plancheck.MODEL}), "
              f"{len(arms)} arm(s) x {a.runs} run(s). Each sends the three sample documents.", flush=True)
    results = run(arms, a.runs, a.live, expected)
    a.out.mkdir(parents=True, exist_ok=True)
    path = a.out / f"{datetime.now().strftime('%Y%m%d-%H%M%S')}{'-live' if a.live else '-fake'}.json"
    path.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(table(results))
    print(f"\nFull results: {path.relative_to(ROOT) if path.is_relative_to(ROOT) else path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
