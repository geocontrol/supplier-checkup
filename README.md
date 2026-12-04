# Charity Tools Hack Day #1 — 4 Dec 2026

Newspeak House, 133 Bethnal Green Rd, London E2 7DG · 10:30–16:30 · Hosted by Poteris CIC

- Challenge sheet: https://docs.google.com/document/d/1pt-6fYESlKfc7aTK1elGE0Dc19F2X12OHJejPwAEn-0/edit
- Hackday app: https://hackday.poteris.co.uk/hackday1
- Event page: https://luma.com/o0nte22k

Snapshot of the challenge sheet (taken at start of day): `source/challenges.txt`

## Key times
11:00 pitches · 11:30 form teams · 11:45 hacking · 13:00 lunch · **15:30 final commit** · 15:45 demos

## Ground rules
- Never use real personal data; made-up examples only.
- Register the team in the Teams & projects table on the challenge sheet.

## What we're building: Supplier Check-Up
This combines the **IT Provider Check Up** and **Cyber Resilience Explainer** challenges into one tool. A charity adds its IT suppliers. Each supplier uploads its evidence and answers each question **once**, and every charity it works with can see the answers. Each question comes with plain-English guidance: why it matters, what a good answer looks like and what a red flag looks like.

- Concept: `docs/concept.md`
- Decisions: `docs/decisions.md`
- Narrative of the day (blog draft): `LOG.md`
- Demo script: `docs/demo-script.md`

## Run it
```bash
cd app
uv run uvicorn checkup.main:app --port 8077 --reload
# open http://localhost:8077
```
FastAPI, Jinja templates and SQLite (`app/data/checkup.db`, created and seeded on first run with fictional data). Use "Reset demo data" on the home page to restore the starting state.

## Trustee guide corpus
`app/checkup/trustee/corpus/guidance.json` is a snapshot of the Charity Commission trustee guidance: CC3, CC3a, the welcome pack and the seven 5-minute guides. There are 154 sections and about 20.6k words, each section with a citable id (`cc3#act-in-your-charitys-best-interests`), a deep link and a source "last updated" date. To refresh it:
```bash
cd app && uv run python -m checkup.trustee.ingest
```
The snapshot is only replaced if every source fetches successfully. Contains public sector information licensed under the Open Government Licence v3.0.
