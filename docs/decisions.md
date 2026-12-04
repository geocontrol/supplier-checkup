# Decisions: Supplier Check-Up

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
