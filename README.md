# Firm Footing

**IT help for small charities. IT, in plain English.**

Built at Charity Tools Hack Day #1 as Supplier Check-Up (Newspeak House, 4 Dec 2026), combining the *IT Provider Check Up* and *Cyber Resilience Explainer* challenges. Renamed Firm Footing on 5 Dec 2026 (see the workspace's branding research); "Supplier Check-Up" is now the name of one of its three parts.

Small charities depend on outside IT suppliers but often don't know what to ask or what they need. Firm Footing has three parts:

- **Plan Check** (`/c/{id}/plan-check`): upload your strategy, policies or board minutes and get plain-English advice on the IT support you need and the gaps in your plans.
- **Supplier Check-Up**: each supplier uploads evidence (Cyber Essentials, backup restore tests, insurance) and answers questions **once**, and every charity it works with can see them. Charities record private verdicts, guided by why each question matters and what a red flag looks like, and print a one-page board report.
- **Talking IT** (`/talking-it`): a guide to how charities and suppliers talk about IT.

Around them sits an open layer: a supplier directory, charity Trust Centres and open data. The full explanation, with wireframes of every screen, is in the app at `/how-it-works`.

- Concept and rules: `docs/concept.md`
- How it works, with flow diagrams and the invite/account design: `docs/flows.md` (also in the app at `/how-it-works`)
- Possible enhancements checklist: `docs/enhancements.md`
- Retention schedule: `docs/retention.md`
- **Open trust layer** (`docs/open-trust.md`): a public **directory** of IT suppliers (`/directory`), supplier **sign-up** (`/join`) with a shared question pool, charity **Trust Centres** (`/trust/{id}`), and all published data as **open data under CC BY-SA 4.0** (`/open-data.json`). Publishing is opt-in, needs licence agreement and is audited; private verdicts, tailored answers, emails and documents are never published
- **Board report** (`/c/{id}/report`): one page per charity for trustees' papers, actions first. Prints to A4 or PDF
- **Plan Check** (`/c/{id}/plan-check`): see the section below
- **Talking IT** (`/talking-it`): a guide to how charities and suppliers talk about IT, with a phrasebook and conversation cards. Draft 0, to be rewritten with charities and suppliers. Source `docs/talking-it.md`; rebuild the page with `python3 -I tools/talking_it.py`. Suppliers no longer see model answers: they get the reason for each question and a prompt to answer with checkable facts.
- Decisions: `docs/decisions.md`
- 3-minute demo: `docs/demo-script.md`

- **Slides**: an 18-slide walkthrough of both apps, kept in the repo at `slides/slides.html` (open the file in a browser; the app no longer serves it). Arrow keys to move, F for full screen. Built by the hack-day workspace's `slides/build.py`.

## Plan Check
Many small charities have a strategy, policies and board minutes but no one who knows IT. On a charity's page, **Plan Check** first asks eight quick questions about the charity (**About your charity**, `/c/{id}/profile`): its size, what it does, the information it keeps about people, what it uses and who looks after its IT. It then lets it upload up to 5 of those documents (PDF, Word, text or Markdown; 10 MB each, 25 MB in total) or paste text. Anthropic's Claude API reads them, with the charity's answers, and writes a plain-English report: what the documents say about the charity, the IT and cyber support it likely needs, gaps in its plans, strengths, questions to ask its IT suppliers (each with an **Ask my suppliers** button), free UK resources and next steps. The report prints to A4.

- **Privacy:** the charity ticks a consent box first. Documents stay in memory and are never stored. Only the report and each file's name, type and size are kept, for 12 months or until the charity deletes it. Creating and deleting are audited with counts only. Details: `docs/decisions.md` (5 Dec 2026) and `docs/retention.md`.
- **Switching it on:** sign in once with `ant auth login` (or set `ANTHROPIC_API_KEY`), then start the app. The model is `claude-opus-5-5` unless `CHECKUP_MODEL` says otherwise.
- **Without credentials:** the page says analysis isn't switched on. On Riverside Community Food Bank's page, **Use the sample documents** shows a hand-written example report based on three fictional documents in `samples/riverside/`.
- **The profile** makes the advice fit the charity: proportionate first steps, severity raised for health, safeguarding or children's data, and steps aimed at whoever looks after IT. A gap still needs evidence from the documents; the profile is never quoted as evidence. Each report keeps a copy of the answers it used. Every change is audited with only the changed answers.
- Code: `checkup/plancheck.py` (reading documents, the prompt, the schema, checking the reply) and `checkup/profile.py` (the questions, checking answers, the plain-English summary).

## Run it
```bash
uv run uvicorn checkup.main:app --port 8077 --reload
# open http://localhost:8077
```
FastAPI + Jinja + SQLite (`data/checkup.db`, created and seeded with **fictional** data on first run). "Reset demo data" on the home page restores the starting state.

## Comparing Plan Check set-ups
```bash
uv run python tools/compare_plancheck.py                  # free: a fake client, no network
uv run python tools/compare_plancheck.py --live --runs 3  # real Claude API: costs money, agree a budget first (#8)
```
It runs Plan Check over the fictional Riverside samples in two arms, documents only and documents plus the organisation profile. It then scores each report against `samples/riverside/expected-findings.json`: gaps found, gaps that match nothing expected, claims the documents don't support, and whether the question keys and resources fit. It also records tokens and time. Results go to `data/comparisons/` (git-ignored). Without `--live` it never makes a real Claude client.

## Tests
```bash
uv run pytest -q
```
70 tests of the rules that matter most, run against a throwaway database: no answer or verdict leaks between charities, a supplier can't answer for a charity it doesn't serve, every change is audited and the audit log can't be edited, files are deleted with their records and on reset, emails stay masked until an audited reveal, and the open data layer never publishes anything private. For Plan Check: document text never reaches the database or disk, consent is required, other file types are rejected, reports stay with their charity, deletes and expiry work and are audited, and refusals or cut-off replies give a friendly error. For the profile: Plan Check waits for one, it goes to Claude first and a copy stays with the report, bad answers are refused one by one, and edits are audited field by field. Tests use a fake Claude client, so they never touch the network. Also: the slides are no longer served, every "How this works" link lands on a real section, and the TLS check reads handshakes correctly without credentials or a network, the post-quantum questions reach an existing database without a reset, and the comparison runner scores the same report the same way every time and never makes a real client without `--live`.

## Layout
```
checkup/main.py        routes (charity side, supplier side, guide, audit log)
checkup/db.py          schema, audit log, upload clean-up, fictional seed data
checkup/questions.py   the question bank: why / good answer / red flag
checkup/plancheck.py   Plan Check: document reading, Claude call, report schema
checkup/profile.py     About your charity: the profile questions, checks and summary
samples/riverside/     fictional sample documents and the hand-written example report
checkup/templates/     Jinja templates
checkup/static/diagrams/  explainer SVGs, wireframes (wf-*.svg) and their callouts (wireframes.json), generated by tools/diagrams.py (don't hand-edit)
tools/diagrams.py      draws the diagrams and wireframes: python3 -I tools/diagrams.py
tools/compare_plancheck.py  Plan Check with and without the profile, scored against samples/riverside/expected-findings.json
tools/tls_check.py     which TLS settings Plan Check's connection to Anthropic negotiates: uv run python tools/tls_check.py (see docs/crypto.md)
slides/slides.html     the hack-day walkthrough deck (kept here, not served by the app)
```

Sister project: **trustee-guide** (Trustee Onboarding Guide). Its duties 4 and 5 link into this question bank.

## Licence
MIT, see `LICENSE`. That covers the code and our own content, including the question bank and guidance. The NCSC supplier assurance questions are only linked to, not copied.

**Open data** published through the open trust layer (supplier profiles, answers, the question bank, Trust Centres) is licensed [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) by each publisher, who agrees to this before publishing. The MIT licence covers the code.

## Status against the service rules
Rules: `../CLAUDE.md` (hack-day workspace). Status reviewed 12 Dec 2026. The table last changed on 12 Dec 2026, when the monthly audit log prune was added:

| Rule | Status | Gap |
|---|---|---|
| 1 Retention schedule (`docs/retention.md`) | ✓ | Written: one row per table and file store, with proposed pilot periods |
| 1.1 Automated hard deletes | partial | Plan check reports are hard-deleted after 12 months by a sweep that runs on start-up and then daily, audited with a count ✓. Can be switched off with `SWEEPS_ENABLED=false`, which keeps only the start-up run. No delete job yet for evidence (expired evidence is to be archived, R1.5) or answers (they go when an account closes, and there are no accounts yet) |
| 1.2 Log pruning | partial | Audit entries older than 12 months are pruned monthly, in one transaction that drops the append-only trigger, deletes and puts the trigger back, and writes its own audit entry with the count and cut-off ✓. A restart doesn't put the prune off: it reads its last run from that entry. Answer history older than 12 months goes with it, as intended. Uvicorn logs go to stdout only, so pruning them (30 days) falls to whoever hosts the app |
| 1.3 Media and temp cleanup | partial | Reset clears `data/uploads/` ✓. Replacing or removing evidence deletes its file, after the save commits ✓. A failed save deletes the file it wrote ✓. Orphan sweep (24-hour grace) runs on start-up and then daily, audited with a count ✓. No temp files are written |
| 1.4 Data masking | partial | Demo data is entirely fictional ✓. Contact emails masked on pages and in the audit log ✓. Showing one in full is a deliberate button, recorded in the audit log as `unmask` ✓ (with sign-in, it would also check permission). No export or erasure route yet |
| 1.5 Cold storage archiving | ✗ | Not designed. A candidate is evidence that has expired, kept for history |
| 2.1 Audit log | partial | Every create, update and delete (including organisation profiles, field by field, supplier sign-up, publishing and unpublishing profiles and Trust Centres) writes an entry **in the same transaction** ✓: who (demo role), what (before → after, emails masked), when (UTC), where from (IP). Append-only, enforced by database triggers ✓. Charities see answer history ✓. Admin view at `/audit` ✓. Gaps: no real user or session ID until sign-in; failed attempts aren't recorded |
| 2.2 Login alerts | ✗ | No accounts (role switcher). The invite and account flow is now **designed** in `docs/flows.md`, with the device registry, login events and notification service. Not built |
| 2.3 Session timeouts | ✗ | No sessions |
| 2.4 Activity history | ✗ | No sign-ins to show |

Highest-value fixes for the demo: the **audit log** (2.1), which also gives answer history ("Larkspur changed this answer on…"), and **cleaning up uploads on reset and replace** (1.3).
