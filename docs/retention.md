# Retention schedule: Firm Footing

*Service rule 1 (`../CLAUDE.md`). One row per data store. A new table or file store isn't finished until it has a row here.*
*Written 4 Dec 2026 for the hack-day prototype. The periods are **proposals for a pilot**, each with a reason. The demo itself holds only fictional data and is wiped by "Reset demo data".*

**Job status:** ✓ built and running in the demo · ◌ planned (designed, not built).
**Schedule:** the sweeps run once on start-up and then daily while the app runs, from a scheduler inside the app (`checkup/scheduler.py`). The audit prune runs monthly from the same scheduler: on start-up if it has never run, otherwise 30 days after its latest audit entry, so restarts don't put it off. `SWEEPS_ENABLED=false` keeps only the start-up run of the daily sweeps (and no audit prune).
**Classification (R1.4):** *none* · *personal* · *special category* · *sensitive*. No store is designed to hold special category data.
**Lawful basis:** the pilot's would be **legitimate interests** (charities checking the IT suppliers they rely on, a purpose suppliers expect) and **contract** for account holders. To be confirmed in a data protection impact assessment before any real data goes in.

## Database tables (`data/checkup.db`)

| Store | What it holds | Personal data? | Retention (pilot) | At the end | Job |
|---|---|---|---|---|---|
| `charities` | Charity name, number, size | None (organisations) | While the charity has an account, then 30 days' grace | Hard delete, with its links, requests, verdicts and its own tailored answers | ◌ daily delete job |
| `suppliers` | Supplier name, services, **contact email** | *Personal* (a named person's work email). Masked in the audit log (`j***@domain`) | While the supplier has an account, then 30 days' grace | Hard delete. Answers archived for the charities that relied on them (R1.5), then deleted with the archive | ◌ daily delete job |
| `links` | Which charity works with which supplier | None | Until the charity disconnects | Hard delete at once. Private verdicts follow after 30 days | ◌ on disconnect |
| `evidence` | Certificates, test reports: type, reference, dates, file name | Rarely (a name on a certificate) | Until replaced or removed. Expired evidence 12 months after expiry, for history | Replaced or removed: row and file deleted now ✓. Expired: archived, then deleted | ✓ replace/remove · ◌ archive (R1.5) |
| `questions` | The shared question bank, including questions charities raise | None by design (moderation planned to keep names out) | Kept while in use. Unused charity-raised questions deleted after 24 months | Hard delete | ◌ |
| `answers` | Supplier answers: baseline or tailored for one charity | None by design | While the supplier is active. Prompt to re-confirm after 12 months | Archived with the supplier, then deleted | ◌ |
| `requests` | Which charity asked which supplier which question | None | Until answered + 12 months, or until the link ends | Hard delete | ◌ |
| `assessments` | A charity's private verdicts and notes | None by design, but free-text notes **could** contain a name | 30 days after the charity disconnects from the supplier | Hard delete | ◌ |
| `org_profiles` | A charity's answers about itself for Plan Check: legal form, nations, income band, staff and volunteer counts, a sentence on what it does, the kinds of personal data it keeps, the systems it uses, who looks after its IT | None by design: it describes the organisation, not people. The one free-text answer asks for no names, but **could** contain one | While the charity uses the service. Replaced on every edit (the audit log keeps the changes) | Hard delete when the charity leaves | ✓ cleared by demo reset · ◌ delete on leaving (no accounts yet) |
| `plan_checks` | A charity's "Check your plans" report (JSON) and the name, type and size of each document checked, and a copy of the profile answers the check used. **Never document text** | None by design: the prompt tells the model to use roles, not names, and the upload form asks charities to remove personal details first. A file name could contain a name | **12 months** from creation, or until the charity deletes it | Hard delete. Each run that deletes anything writes one audit entry with a count | ✓ sweep on start-up and daily · ✓ delete button · ✓ cleared by demo reset |
| `audit` | Who changed what, when, from where, before → after (R2.1) | *Personal*: user ID and IP address. Emails masked | **12 months** (R1.2 default). No regulator asks for longer | Hard delete. The prune drops the delete trigger, deletes entries older than 12 months and puts the trigger back, all in one transaction, so a failure leaves every row and the trigger in place. Each run writes one audit entry with the count and cut-off, even when it deleted nothing | ✓ monthly prune · append-only ✓ |

## Files, logs and copies

| Store | What it holds | Personal data? | Retention | At the end | Job |
|---|---|---|---|---|---|
| `data/uploads/` | Evidence files, under random names | Possibly (names on certificates) | Exactly as long as its `evidence` row | Deleted when the row is replaced or removed ✓, on demo reset ✓, when a save fails ✓, and by the orphan sweep after 24 hours ✓, which audits a count, never file names | ✓ sweep on start-up and daily |
| Temp files | Uploads in progress | Possibly | End of request | Deleted. Today uploads are held in memory, so no temp files are written | ◌ hourly sweep when there are any |
| Plan check documents | Strategy, policies, minutes and so on uploaded to "Check your plans" | Possibly, despite the request to remove names | **End of request.** Never written to disk or the database. Held in memory, sent to Anthropic's Claude API, then dropped. Requests over about 27 MB are refused before reading, using the size the browser declares, so they can't spill into a temporary file. A client that hides the size could still cause a temporary file, which the web framework deletes at the end of the request | Discarded | ✓ by design (tested: the test suite searches the whole data folder for document sentences) |
| Copies held by Anthropic | Documents and reports passing through the Claude API | Possibly | Set by Anthropic's API terms | Outside this service | ◌ confirm terms in the DPIA before real data |
| Application logs | Uvicorn access logs (method, path, status, IP) | *Personal* (IP) | **30 days** | Pruned by whoever hosts the app: the app writes them to stdout only and never stores them, so their retention is set where stdout is collected (journald, a log service and so on) | ◌ falls to the host |
| Backups | None in the demo | — | Pilot: 35 days, then expire | Never restored into live use without re-applying deletions | ◌ with hosting |

## Answer history and the audit log
Answer history isn't a separate store: charities see earlier versions of an answer read from `audit`. So when audit entries are pruned at 12 months, versions older than that drop out of the history. That's the intended trade-off: a year of history is enough to spot a supplier quietly weakening an answer, and keeping more would keep IP addresses longer than needed. If charities need longer, keep a separate `answer_versions` table (no personal data) and prune only `audit`.

## Data subject requests (R1.4)
- The only personal data is supplier contacts' emails, IPs in the audit log, and anything typed into free text.
- **Export:** a supplier contact gets their row plus the audit entries where they are the actor. ◌
- **Erasure:** the contact email is cleared. Audit entries keep the masked form, which can't identify the person on its own. ◌
- **Requests are logged** in the audit log. ◌

## Open trust layer (added 4 Dec 2026)
| Data | Kept | Then |
|---|---|---|
| Published supplier profile | While published | Unpublishing removes it from the site and future downloads at once. *Planned:* auto-unpublish after 12 months without an update, warning at 11 months. Copies already downloaded under CC BY-SA can't be recalled; publishers are told this before agreeing |
| Published Trust Centre | While published | Unpublishing removes the page at once |
| Self-signed-up supplier (never published) | Same as other supplier records | *Planned:* delete after 90 days if the email is never confirmed |
| `open-data.json` | Generated on request, not stored | — |
