# Supplier Check-Up

**Check your IT supplier once. Share the answers with every charity.**

Built at Charity Tools Hack Day #1 (Newspeak House, 4 Dec 2026). It combines the *IT Provider Check Up* and *Cyber Resilience Explainer* challenges.

Small charities depend on outside IT providers but don't know what to ask. Here, a charity adds its IT suppliers. Each supplier uploads evidence (Cyber Essentials, ISO 27001, backup restore tests, insurance) and answers questions **once**, and every charity it works with can see them. Each question comes with plain-English guidance: why it matters, what a good answer looks like and what a red flag looks like.

- Concept and rules: `docs/concept.md`
- Decisions: `docs/decisions.md`
- 3-minute demo: `docs/demo-script.md`

## Run it
```bash
uv run uvicorn checkup.main:app --port 8077 --reload
# open http://localhost:8077
```
FastAPI + Jinja + SQLite (`data/checkup.db`, created and seeded with **fictional** data on first run). "Reset demo data" on the home page restores the starting state.

## Layout
```
checkup/main.py        routes (charity side, supplier side, guide)
checkup/db.py          schema + fictional seed data
checkup/questions.py   the question bank: why / good answer / red flag
checkup/templates/     Jinja templates
```

Sister project: **trustee-guide** (Trustee Onboarding Guide). Its duties 4 and 5 link into this question bank.

## Status against the service rules
Rules: `../CLAUDE.md` (hack-day workspace). Status at 11:46, 4 Dec 2026:

| Rule | Status | Gap |
|---|---|---|
| 1 Retention schedule (`docs/retention.md`) | ✗ | Not written yet |
| 1.1 Automated hard deletes | ✗ | No delete job. Evidence and answers are never removed |
| 1.2 Log pruning | ✗ | Uvicorn logs go to stdout only. No audit log to prune yet |
| 1.3 Media and temp cleanup | ✗ | **"Reset demo data" deletes the database but not `data/uploads/`**, which leaves orphaned files. Replaced evidence keeps its old file |
| 1.4 Data masking | partial | Demo data is entirely fictional ✓. Supplier contact emails are shown unmasked. No export or erasure route |
| 1.5 Cold storage archiving | ✗ | Not designed. A candidate is evidence that has expired, kept for history |
| 2.1 Audit log | ✗ | **Updating an answer overwrites the old one with no history.** No record of who changed what. The role switcher means the actor can only be the demo role |
| 2.2 Login alerts | ✗ | No accounts (role switcher). The device registry and login events aren't designed yet |
| 2.3 Session timeouts | ✗ | No sessions |
| 2.4 Activity history | ✗ | No sign-ins to show |

Highest-value fixes for the demo: the **audit log** (2.1), which also gives answer history ("Larkspur changed this answer on…"), and **cleaning up uploads on reset and replace** (1.3).
