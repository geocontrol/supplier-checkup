# Decisions: Firm Footing (first built as Supplier Check-Up)

| Time | Decision | Why |
|---|---|---|
| 11:00 | Combine IT Provider Check Up and Cyber Resilience Explainer into one tool | The explainer content (why / good answer / red flag) is exactly what a charity needs beside each supplier answer |
| 11:00 | Answers are supplier-level baselines by default, with an optional answer for a single charity | Suppliers answer once; charities still get answers tailored to them where it matters |
| 11:05 | Stack: Python FastAPI + Jinja templates + SQLite, a single process | Fastest route to a working demo; no build step; runs on a laptop |
| 11:05 | Role switcher instead of authentication | Demo time is short; auth adds nothing to the story |
| 11:05 | Seed data is entirely made up | Hack day rule: no real personal data |
| 11:24 | Split into its own repo, separate from the trustee guide and the day workspace | Each project can be shared, linked from the team table and developed on its own |
| 11:37 | Add questions on past breaches, and on device encryption and disposal | The two gaps found when mapping the bank to the NCSC supplier assurance questions |
| 11:37 | Tag each question with its NCSC area; link to NCSC rather than copy its wording | Shows the plain-English bank lines up with government guidance; NCSC licence not yet confirmed |
| 11:37 | Stable `key` per baseline question, synced into the database on every start | Edits and new questions reach an existing demo database without a reset |

## 5 Dec 2026: Check your plans, and how it treats a charity's documents

**Decision.** A charity can upload up to five of its own documents (strategy, policies, risk register, board minutes and so on) and get plain-English advice on the IT and cyber support it needs. The documents are analysed by Anthropic's Claude API. This service keeps the report and nothing else.

| Choice | Why |
|---|---|
| **Documents are never stored.** They are read in memory, sent to Claude, and dropped when the request ends. No upload folder, no temporary file, no database copy, no log line | A charity's papers can hold far more than this service needs: names, safeguarding notes, finances. The safest store is no store. Starlette normally writes uploads over 1 MB to a temporary file, so the app raises that limit above the 25 MB plan check maximum and refuses larger requests before reading them |
| **Consent first, in plain words.** A required tick box says the documents go to Anthropic's Claude API, aren't stored here, and only the report is kept for 12 months or until deleted. The form also asks people to remove personal details about named people before uploading | People should know where their documents go before they send them. Removing names at source is better than trusting anyone downstream |
| **Only the report is kept, for 12 months.** Plus each file's name, type and size, so a charity can see what was checked. Deleted automatically after 12 months (swept on start-up), or sooner by the charity. Both are audited with counts only | A year covers one cycle of board papers. The audit log records that a check happened, never what it said |
| **Claude via the official `anthropic` SDK, structured output.** The model returns JSON against a strict schema, and the app checks the shape again. It can only pick question bank keys and resource ids from fixed lists; unknown keys and ids are dropped, so it can't invent links | A plain-English report that never breaks the page and never sends a charity to a made-up website |
| **Document content is data, not instructions.** The system prompt says so, and the report is checked against the schema | Uploaded documents could contain text written to steer the model (prompt injection) |
| **Not switched on without credentials.** With no `ant auth login` profile or `ANTHROPIC_API_KEY`, the app says analysis isn't switched on. The sample documents then show a hand-written example report, clearly bannered | The hack-day laptop has no credentials, and the demo still needs to show the format |

**Still to confirm before real data goes in:** Anthropic's data retention terms for API inputs, written into the data protection impact assessment and the consent text; and whether a charity's report (which may describe its weaknesses) needs a shorter retention period.
