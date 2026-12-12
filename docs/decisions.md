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

## 6 Dec 2026: the organisation profile

Design: `baseline-design/ai-analysis.md` (section 4.1), kept outside this repo. In short, the domain goes into the context rather than a specialist model, and the first piece of context is who the charity is.

| Decision | Why |
|---|---|
| **Plan Check needs a profile first.** Eight quick questions: legal form, nations, income band, staff and volunteers, what the charity does, the kinds of personal data it keeps, the systems it uses, who looks after its IT | The same document means different things in a 5-person club and a hospice. Inferring size and data sensitivity from documents is guesswork; asking takes two minutes |
| **Choices, not free text,** except one sentence on what the charity does, which asks for no names | Fixed options are easy for non-technical people, give the model unambiguous facts, and keep personal data out |
| **The profile goes to Claude first, as data, not instructions,** inside `<charity_profile>` tags. The prompt uses it for proportion, severity, who each first step is for and which nation's rules apply | Advice has to fit what the charity can afford and do with the people it has |
| **A gap still needs evidence from the documents.** The profile is never quoted as evidence. If the documents and the profile disagree, the report says so kindly in its caveats | The profile is what the charity told us, not proof. Disagreements are useful: they show the charity what to update |
| **Each report keeps a copy of the answers it used,** and shows them under "Based on what you told us" | A later edit mustn't change what an old report appears to be based on |
| **Every profile change is audited, with only the changed answers** in before and after | Service rule 2.1, without repeating unchanged answers in every entry |
| Hollybrook is seeded without a profile, Riverside with one | The demo shows both the first-time path and the normal one |

## 8 Dec 2026: checking Plan Check's connection for post-quantum key exchange

**Decision.** Plan Check's connection to Anthropic is checked with our own script, `tools/tls_check.py`, rather than inferred from the `openssl` command-line tool or checked with a third-party scanner. On 8 Dec 2026 it negotiated the hybrid post-quantum group `X25519MLKEM768` (recorded in `docs/crypto.md`, row 2).

| Choice | Why |
|---|---|
| **Use the SDK's own SSL context** (`httpx2.create_ssl_context()`) | The command-line tool uses the same OpenSSL library, but Python or the HTTP client could change the list of groups. Only the real context proves what Plan Check gets |
| **Read the group from the ClientHello and ServerHello over `ssl.MemoryBIO`** | Python 3.14 can't report the negotiated group. In TLS 1.3 both messages are sent before encryption starts, so the standard library can read them. Python 3.15's own answer is compared when available |
| **One handshake, no HTTP request, no credentials** | The check costs nothing, can't spend API budget, and a test proves the script never touches credentials |
| **Our own script, about 240 lines, not pqc-aware** | pqc-aware (reviewed in the baseline design note) reads saved `openssl` output, so it can't see the SDK's context, and it is days old. Its evidence model still shapes how results are recorded: this one is *observed*, for one date and machine |
| **Re-run on upgrades and when first hosted** | The host's OpenSSL decides what we offer. A result is evidence for that day and that machine only |

## 8 Dec 2026: post-quantum readiness questions for suppliers

**Decision.** Three questions join the baseline bank under a new topic, **Encryption**:
- `crypto-where`: where encryption protects our data, and could it be changed
- `crypto-pqc-plan`: the plan and date for post-quantum encryption
- `crypto-keys`: who looks after certificates and keys, and how quickly they could be replaced

They're questions for suppliers, not jobs for the charity. The NCSC expects small organisations to get post-quantum cryptography mainly through their suppliers' updates.

| Choice | Why |
|---|---|
| **Ask suppliers rather than charities** | NCSC timelines guidance: for SMEs, migration "should happen seamlessly, as services are updated by their vendors", and managed service providers should be "carrying out these assessment activities" |
| **Use the NCSC dates as they stand:** plan by 2028, highest-priority systems by 2031, finish by 2035 | NCSC timelines guidance. The 2 Dec 2026 NCSC news item restates 2031 as "1st January 2031". The bank says "by 2031" |
| **Explain "post-quantum" once, in the plan question's "why"** | The audience has no technical background. The other two questions avoid the term in their "why" text |
| **Certificates and keys get their own question** | NCSC timelines guidance: a system "will not provide quantum-secure authentication until migration of your PKI is complete". The NCSC blog of 3 Dec 2026 defines cryptographic agility as the ability to adopt new algorithms and stop using weaker ones "without disrupting operations" |
| **"Web browsers already do" in the good answer** | NCSC timelines guidance notes browsers already use a hybrid of traditional and ML-KEM key exchange. Our own check (`docs/crypto.md`, row 2) saw the same on Plan Check's connection |
| **NCSC areas: "Protecting data" for encryption and keys, "Contract and certifications" for the plan** | The NCSC supplier assurance questions (2020) predate post-quantum and ask nothing about it. Their nearest headings are "Protecting data", which asks about encryption on devices and in transit, and "Other contractual considerations", which is where a dated commitment belongs. No new area was invented |
| **No talk of "harvest now, decrypt later" or of threats** | The NCSC's statement of 1 Dec 2026 says recent research "does not represent a threat" to deployed ML-KEM or ML-DSA, and that its advice "remains unchanged". The tone stays practical: ask, don't alarm |

**Sources, read 8 Dec 2026:**
- [Timelines for migration to post-quantum cryptography](https://www.ncsc.gov.uk/guidance/pqc-migration-timelines) (published 20 March 2025)
- [Next steps in preparing for post-quantum cryptography](https://www.ncsc.gov.uk/whitepaper/next-steps-preparing-for-post-quantum-cryptography) (updated August 2024)
- [Supplier assurance questions](https://www.ncsc.gov.uk/guidance/supplier-assurance-questions) (2020)
- [NCSC statement on recent post-quantum cryptography research](https://www.ncsc.gov.uk/news/ncsc-statement-on-recent-post-quantum-cryptography-research) (1 Dec 2026)
- [NCSC advises urgent action on migration to post-quantum cryptography](https://www.ncsc.gov.uk/news/ncsc-advises-urgent-action-on-migration-to-post-quantum-cryptography) (2 Dec 2026)
- [Cryptographic agility: part of your PQC migration](https://www.ncsc.gov.uk/blogs/cryptographic-agility-part-of-your-pqc-migration) (3 Dec 2026)

**Not included, deliberately:** recording *how* an answer is known (a supplier's word, or something checked). That changes the answer model and needs its own issue.

## 8 Dec 2026: how Plan Check set-ups are compared

**Decision.** `tools/compare_plancheck.py` scores Plan Check reports against a written list of what the Riverside samples contain (`samples/riverside/expected-findings.json`): 9 gaps, 5 claims the documents don't support, and the resources that fit. The paid run (#8) and any later change of model or prompt are judged on these numbers.

| Choice | Why |
|---|---|
| **The expected findings come from the documents alone,** each citing the sample that shows it | The example report was a starting list, not the answer key. It folds "client records kept indefinitely" into the policy gap, so it scores 8 of 9, which is fair |
| **False findings are real contradictions in the samples:** two-step sign-in is on, payments have two approvers, volunteers sign confidentiality agreements, backups exist, reserves meet the target | A report that invents a gap the documents disprove should lose marks, not just fail to gain them |
| **Matching is by phrase sets, case-insensitive, and one-to-one:** each report gap counts towards at most one expected gap | Deterministic and free, with no second model to judge. One-to-one stops a single broad gap scoring several findings. The phrase lists are approximate, so read the unmatched gaps by hand after a live run before trusting a difference |
| **"Docs only" sends a one-line "no profile was given" block, not an empty one** | The issue asked for an empty profile text, but the API rejects empty text blocks, so a live run would fail. The block sits where the profile goes, and the prompt is otherwise unchanged |
| **`analyse()` is reused unchanged; tokens are read by wrapping the client** | The comparison measures the code that runs in production, not a copy of it |
| **No real client without `--live`,** and the number of calls is printed before a live run | The comparison costs money only when someone has decided it should (#8) |


## 12 Dec 2026: which files suppliers can upload as evidence

**Decision.** Supplier evidence files must be PDF, PNG or JPEG, recognised by the file's first bytes, not by its name or the browser's say-so. Anything else goes back to the form with a plain-English message. Every evidence file is served as a download, never opened in the browser (#20).

| Choice | Why |
|---|---|
| **PDF, PNG and JPEG only** | Certificates and test reports arrive as PDFs or scans. Each extra type is another way to carry something harmful to a charity's computer |
| **Checked by the first bytes** (`%PDF-`, the PNG signature, JPEG `FF D8 FF`) | A name or a content type is whatever the sender says. An executable or a web page renamed to `.pdf` is refused |
| **Stored, and named for download, with the extension of what was found** (`.pdf`, `.png`, `.jpg`). The stored name is now random plus that extension, without the supplier's file name | A file called `photo.jpeg` that is really a PNG downloads as `photo.png`, so the charity's computer opens it with the right program. The supplier's name stays in the database only |
| **Refusals return to the form with a message, like Plan Check's**, status 400 (or 413 for size), with nothing written to disk or the audit log | A supplier with no technical background needs to know what to do next, not see an error page |
| **Downloads send `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`** | A browser never shows an uploaded file as a page or guesses another type for it. Files stored before this change download as plain bytes if their type isn't known |

**Still to do:** the malware scan before anyone can download. It needs a hosting decision, so it is a separate issue once hosting is chosen.

## 12 Dec 2026: running the clean-up sweeps daily

**Decision.** The plan check sweep and the orphan file sweep run once on start-up, as before, and then once a day while the app runs. A small scheduler inside the app (`checkup/scheduler.py`) does it, started and stopped with the app. Each job has a name and a cadence, so the monthly audit prune (#22) can join it.

| Choice | Why |
|---|---|
| **A scheduler inside the app, not cron or a hosted scheduler** | The service is one process on a laptop, with no hosting yet. An in-process job needs nothing set up outside the repo and stops when the app stops. Revisit when it is hosted: with more than one worker each would run the sweeps, which is safe (they can run twice) but wasteful |
| **An asyncio task and about 100 lines of our own, no new dependency** | APScheduler and similar do far more than two daily jobs need. The sweeps run in a thread so they never hold up a page |
| **Every sweep takes "now"** | Tests move a clock by hand instead of sleeping or waiting a day |
| **Last-run times are held in memory; the clock starts at start-up** | The start-up run counts as that day's run, so nothing runs twice in a row. A restart starts the clock again, which is fine for daily jobs that also run on start-up |
| **An audit entry, with a count, only when a sweep deletes something** | Matches the existing plan check sweep and its test. A daily "nothing to do" entry would fill the log without telling anyone anything. The orphan sweep now audits too (count only, never file names), where before it only printed |
| **Off switch: `SWEEPS_ENABLED=false`** | Keeps only the start-up run. The tests set it, so the background loop runs only in the tests that switch it on |
| **No new delete rules for evidence or answers** | Narrowed in triage: expired evidence is to be archived (R1.5, not designed), and answers go when an account closes (no accounts yet). There is nothing to delete on a timer yet |

**Still to confirm when hosted:** one scheduler per deployment (or a lock). The monthly job's last run across restarts was settled the same day (below).

## 12 Dec 2026: pruning the audit log after 12 months

**Decision.** Once a month, audit entries older than 12 months are hard-deleted (R1.2, #22). The prune is the only thing that removes audit rows: in one transaction it drops the `audit_no_delete` trigger, deletes the old rows, recreates the trigger and writes one audit entry with the count and cut-off. Its schedule survives restarts by reading its last run from that entry.

| Choice | Why |
|---|---|
| **Drop and recreate the trigger inside the prune's own transaction**, not a trigger that lets some deletes through | The design recorded in `checkup/db.py`. The trigger stays simple: it refuses every delete, and nothing else in the app can get round it |
| **An explicit `BEGIN IMMEDIATE` before `DROP TRIGGER`** | Python's `sqlite3` doesn't open a transaction before DDL, so a bare drop would commit at once and a failure would leave the log unprotected. Tested: a failure at the delete, the recreate or the audit entry leaves the trigger and every row, and the tests fail without the `BEGIN` |
| **12 months = 365 days before "now"**, matching the plan check sweep | Simple, and the same rule the other 12-month retention uses |
| **Last run read from the latest prune entry in the audit log; with none, it runs at once.** A time later than start-up counts as start-up | Restarts don't put a monthly job off, and nothing is stored outside the audit log. Running at once on start-up every time would also be safe, but it would write an entry on every restart. If the app is off for over a year, the old entry is itself pruned and the prune simply runs at start-up |
| **One audit entry every run, even when nothing was deleted** | Unlike the daily sweeps: twelve entries a year don't fill the log, and they are what the schedule reads. The entry holds a count and cut-off, never the deleted content |
| **Not run by `db.init()` on start-up, and not run when `SWEEPS_ENABLED=false`** | The scheduler handles the start-up run when it's due, so tests and `SWEEPS_ENABLED=false` never prune |
| **Answer history older than 12 months drops out** | Intended (`docs/retention.md`). Tested |
| **Application logs left to the host** | The app writes them to stdout only and never stores them, so the 30 days is set wherever stdout is collected |

## 12 Dec 2026: keeping the organisation profile, after the first measured run

**Decision.** Plan Check keeps sending the organisation profile with the documents. Nothing more is built on it until a harder test can show whether it helps. The run is written up in `docs/plancheck-comparison.md` (#8).

| Choice | Why |
|---|---|
| **Keep the profile** | No false claims, tidier findings (no findings matching nothing, against 0.6 a run without it), and about a tenth of a cent a call |
| **Build nothing more on it yet** (lens packs, prompt changes based on the profile) | Gaps found were about the same: about 7.8 of 9 without it and 8.0 with it, like for like. The test set is too close to its ceiling to show a difference |
| **Make the test harder before paying for another run** | Save each report (#29), fix the answer key's wording gap (#30), and add harder fictional documents aimed at what the profile should change (#31) |

**Still to explain:** one run with the profile returned a thin report (2 gaps, no questions, no resources). The cause is unknown until reports are saved (#29).

The 5 Dec "Still to confirm" note is unaffected: it is about data protection terms, which #7 covers.
