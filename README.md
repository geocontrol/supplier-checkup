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
