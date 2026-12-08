# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase. This is a single-context repo.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root: the project's terms (charity, supplier, question bank, baseline answer, Plan Check, organisation profile and so on), once it exists.
- **`docs/decisions.md`**: the decision record. Decisions are kept as dated sections with a table of choices and the reason for each, not as numbered ADR files. Read the sections that touch the area you're about to work in.
- **`docs/retention.md`**: the retention schedule. Every table or file store has a row; a new one isn't finished without it.
- **`docs/concept.md`** and **`docs/flows.md`**: what the service is for and how people move through it.

If `GLOSSARY.md` doesn't exist yet, **proceed silently**. Don't flag its absence or suggest creating it upfront. The `/domain-modeling` skill creates it when terms actually get resolved.

## Recording a decision

Where a skill would write an ADR, add a dated section to `docs/decisions.md` instead (`## D Mon YYYY: short title`), in the same shape as the existing ones: the decision in a sentence or two, then a `Choice | Why` table, then anything still to confirm. Don't create `docs/adr/`.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag decision conflicts

If your output contradicts a recorded decision, surface it explicitly rather than silently overriding:

> _Contradicts the 5 Dec 2026 decision (documents are never stored), but worth reopening because…_

## This repo is public

Nothing written to the glossary, the decision record or an issue may contain real charities, suppliers or people, or anything a charity uploaded. Demo data stays fictional.
