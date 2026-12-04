# Decisions

| Time | Decision | Why |
|---|---|---|
| 11:00 | Combine IT Provider Check Up and Cyber Resilience Explainer into one tool | The explainer content (why / good answer / red flag) is exactly what a charity needs beside each supplier answer |
| 11:00 | Answers are supplier-level baselines by default, with an optional answer for a single charity | Suppliers answer once; charities still get answers tailored to them where it matters |
| 11:05 | Stack: Python FastAPI + Jinja templates + SQLite, a single process | Fastest route to a working demo; no build step; runs on a laptop |
| 11:05 | Role switcher instead of authentication | Demo time is short; auth adds nothing to the story |
| 11:05 | Seed data is entirely made up | Hack day rule: no real personal data |
| 11:15 | Scoped Trustee Onboarding Guide as a possible second build (`docs/trustee-guide-scope.md`) | Strong pitch in the room; source material is open (OGL) and machine-readable; links to Supplier Check-Up via duties 4 and 5 |
| 11:15 | If built: full guidance in the prompt, no vector database | Corpus is ~20–25k words; simpler and easier to trace answers to sources |
| 11:15 | If built: answers only from cited sources, refuses otherwise | Legal-adjacent content; trustees must not mistake it for advice |
| 11:20 | Commit a JSON snapshot of the guidance rather than fetch at runtime | Demo works offline; OGL permits it; refresh with one command |
| 11:20 | Section ids = `<source>#<GOV.UK anchor>` | Stable, human-readable citations that map straight to a deep link |
| 11:20 | Ingestion is all-or-nothing | A partial fetch must never silently shrink the guide |
