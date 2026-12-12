# Possible enhancements

A checklist of what could come after the hack day. Tick items off as they're built.

**When:** **Pilot** = needed before any real charity or supplier uses it · **Next** = makes it noticeably better · **Later** = worth having once it's in use.
Rule numbers (R1.3, R2.1 …) point to the service rules in `../CLAUDE.md`. Flow details are in `docs/flows.md`.

## Already in the demo
- [x] Charities add suppliers. Suppliers upload evidence and answer once, and every connected charity sees the answers
- [x] Baseline answers for everyone, plus tailored answers for one charity
- [x] Questions raised by charities join the shared bank
- [x] Private "looks good / not sure / concern" verdicts for each charity
- [x] Evidence status worked out from the expiry date (valid / expiring / expired / missing)
- [x] Plain-English guide for each question (why it matters, good answer, red flag), tagged to the NCSC supplier assurance areas
- [x] "How it works" page with flow diagrams
- [x] Audit log with answer history, and evidence files deleted with their records (4 Dec, afternoon)

## 1. Accounts and the invite (the "invite once" flow)
- [ ] **Pilot** Real sign-in for charities and suppliers, replacing the "view as" switcher. Password or passkey, with a 2-step check required for supplier accounts
- [ ] **Pilot** One invite per supplier: a single-use link that expires in 14 days, stored as a hash, with reminders at day 3 and day 10. The charity sees its status and can resend or correct the email
- [ ] **Pilot** "Already on Firm Footing?" matching on company number or verified email domain. Name similarity only suggests a match
- [ ] **Pilot** Supplier verification: verify the email domain or check the company number. Show an "unverified supplier" badge until it's done
- [ ] **Next** Organisations with several users: the supplier admin invites colleagues, and charities add staff and read-only **trustee** access
- [ ] **Next** A supplier can claim a profile that charities created before it joined
- [ ] **Next** Disconnecting and leaving: a charity disconnects (access ends straight away), and a supplier closes its account (answers archived, charities told)
- [ ] **Later** Single sign-on for larger suppliers (Microsoft or Google work accounts)

## 2. Security built in (service rules 2.x)
- [x] **Pilot** Audit log written in the same transaction as every change, append-only (R2.1)
- [x] **Pilot** **Answer history**: "Larkspur changed this answer on 3 Dec, see the previous version". It's the user-facing side of the audit log, and charities would want it for its own sake
- [ ] **Pilot** Session timeouts: 30 minutes idle (15 for admins), 12 hours absolute, a warning with "Stay signed in", enforced on the server (R2.3)
- [ ] **Pilot** Login alerts by email for new devices, with a "This wasn't me" link. Can be off in demos with `LOGIN_ALERTS_ENABLED=false`, but the device registry is built (R2.2)
- [ ] **Pilot** Activity history: each user sees their own sign-ins and active sessions and can sign them out (R2.4)
- [ ] **Pilot** Rate limiting and lockout on sign-in and invite links
- [ ] **Next** An admin view of the audit log for each organisation, with filters (a demo version for everything, filtered by who and by record, is at `/audit`)

## 3. Data retention and privacy (service rules 1.x)
- [x] **Pilot** Write `docs/retention.md`: one row per table and file store (R1)
- [x] **Pilot** "Reset demo data" also clears `data/uploads/`, and replacing evidence deletes the old file (R1.3, a known gap)
- [ ] **Pilot** Daily hard-delete job: unaccepted invites 30 days after expiry, private verdicts 30 days after a charity disconnects, closed accounts (R1.1)
- [ ] **Pilot** Orphan-file sweep (24 hours) and temp-file sweep (hourly) (R1.3)
- [x] **Pilot** Mask contact emails by default (`j***@larkspur-it.example`) on pages and in the audit log. Showing one in full is a deliberate button, recorded as `unmask` (R1.4)
- [ ] **Pilot** Data export and erasure for any person (R1.4)
- [ ] **Pilot** Privacy notice, terms, and a data protection impact assessment
- [ ] **Next** Archive expired evidence: read-only, kept for history, with its own expiry date (R1.5)
- [x] **Next** Log pruning: 12 months for audit logs, monthly (R1.2, #22). App logs (30 days) go to stdout only, so pruning them is left to the host

## 4. Evidence
- [ ] **Pilot** Check uploads: allowed file types only (PDF, PNG and JPEG, checked by their first bytes, and served only as downloads: done 12 Dec, #20), size limit (done), and a malware scan before anyone can download (still to do)
- [ ] **Next** Expiry reminders to suppliers at 60, 30 and 7 days. Charities notified on the expiry date
- [ ] **Next** Check certificates against public registers where they exist (for example Cyber Essentials certificate numbers)
- [ ] **Next** Sharing levels: "every connected charity" or "on request" for sensitive documents such as penetration test reports. Downloads watermarked with the charity's name
- [ ] **Later** Version history of each piece of evidence
- [ ] **Later** A supplier can attach evidence to an answer ("see our restore test, page 2")

## 5. Questions and answers
- [ ] **Next** Suggest similar existing questions as a charity types, so near-duplicates don't fill the bank
- [ ] **Next** Moderation of charity-raised questions before they join the shared bank: plain English, no personal data, not a duplicate
- [ ] **Next** Answer freshness: answers older than 12 months show "may be out of date", and suppliers re-confirm once a year
- [ ] **Next** A follow-up thread on an answer, for clarification, private to the charity and the supplier
- [ ] **Later** Import answers from questionnaires the supplier has already completed (for example a Cyber Essentials self-assessment)
- [ ] **Later** Keep the NCSC mapping up to date, and version the question bank so changes can be traced
- [ ] **Later** Welsh language version

## 6. For charities and trustees
- [ ] **Next** **Self check-up**: the charity answers the "your charity" cyber questions about itself (training, payment checks, backups, leavers), using the same question model with no invite. The questions are already on the Trustee Guide's `/cyber` page
- [x] **Next** A **board report**: one page per supplier for trustees' papers (evidence status, concerns, actions), exported as a PDF. *Still to do:* add the self check-up, so the board sees all three layers once a year
- [x] **Next** An overview of all suppliers: what needs attention (the dashboard), and the charity's own action list from its "concern" verdicts (in the board report)
- [ ] **Next** Annual supplier review reminders, plus contract and renewal dates
- [ ] **Next** An exit checklist: who owns the domain, the admin accounts and the data if you change supplier
- [ ] **Next** Two-way links with the **Trustee Guide** (duties 4 and 5 already link here)
- [ ] **Later** Incident notices: a supplier reports an incident and every connected charity is alerted. Builds on the "past breaches" question

## 7. For suppliers
- [ ] **Next** A dashboard of how many charities rely on each answer, so the supplier can see where an answer matters most
- [ ] **Later** An opt-in public trust page a supplier can share with prospective charities
- [ ] **Later** The supplier's own suppliers (remote-access tools, hosting) listed, with their evidence

## 8. Running it for real
- [ ] **Pilot** Hosting with persistent storage (Fly.io or Railway, not serverless), daily backups, and **a tested restore**, which the platform asks of its suppliers
- [x] **Pilot** Automated tests for the sharing rules (no answer leaks between charities): 11 tests in `tests/`. They run on every pull request and every push to `main` (CI: `.github/workflows/tests.yml`)
- [ ] **Pilot** Accessibility check against WCAG 2.2 AA, and a plain-English review with charity staff and trustees
- [ ] **Next** Error monitoring and uptime checks
- [ ] **Later** A host organisation and funding model, such as a charity infrastructure body or a CIC. **Suppliers must not be able to pay for a better rating**

## 9. Reach
- [ ] **Next** Publish the question bank and guide as a CAST Shared Digital Guide
- [ ] **Later** Local infrastructure bodies (CVS, umbrella groups) sponsor their member charities and see anonymised, aggregate patterns, never individual verdicts
- [ ] **Later** An open licence and a read-only API for the question bank

## Open trust layer (requested 4 Dec 2026, afternoon)
- [x] **Built (slice)** Supplier sign-up (`/join`) and the shared question pool on the supplier page
- [x] **Built (slice)** Public supplier profiles and directory search by service, region and certification
- [x] **Built (slice)** Charity Trust Centre, suppliers named only with both consents
- [x] **Built (slice)** `open-data.json` under CC BY-SA 4.0, publish needs licence agreement, audited
- [ ] **Next** Domain and company-number verification badges; report a listing
- [ ] **Next** **Embeddable Trust Centre** for a charity's own website: a copy-and-paste snippet showing the live Trust Centre, with links back to the full Trust Centre and the source evidence, and a visible note "Embedded from Firm Footing". Design: `docs/open-trust.md` → Embeddable Trust Centre
- [ ] **Pilot** Read-only API, monthly snapshots, auto-unpublish after 12 months
