# Scope: Trustee Onboarding Guide

*Starter challenge, Table A (contact on the sheet: the pitcher). Researched and scoped at 11:15 on 4 Dec 2026.*

## The problem (from the challenge sheet and the room)
New trustees get a pack of Charity Commission printouts plus background on the charity. It's hard to take in, and hard to come back to once the role has started. The ask: **a short, searchable guide that combines the Commission's guidance with the charity's own information**, usable from the first board meeting onwards.

## What we found

### The source material is good, open and machine-readable
| Source | Size | Last updated | Use |
|---|---|---|---|
| [The essential trustee (CC3)](https://www.gov.uk/government/publications/the-essential-trustee-what-you-need-to-know-what-you-need-to-do-cc3/the-essential-trustee-what-you-need-to-know-what-you-need-to-do) | ~12,500 words, 13 sections | **16 Sep 2026** | Core legal duties: the backbone of the guide |
| [Charity trustee: what's involved (CC3a)](https://www.gov.uk/guidance/charity-trustee-whats-involved-cc3a) | ~1,400 words | 3 May 2018 | Short overview |
| [Charity trustee welcome pack](https://www.gov.uk/government/publications/charity-trustee-welcome-pack/charity-trustee-welcome-pack) | ~1,000 words, 4 sections | 1 Oct 2024 | **Ready-made first-months checklist** |
| [5-minute guides](https://www.gov.uk/government/collections/5-minute-guides-for-charity-trustees) (7 guides) | ~1,000 words each | 2020–2022 | Purposes and rules, finances, conflicts of interest, decisions, what to send to the Commission, safeguarding, campaigning |
| [Charity Governance Code](https://www.charitygovernancecode.org/) | 7 principles | 2025 edition | Good practice, not law. Useful for "what good looks like" |
| [NCVO: recruiting and inducting trustees](https://www.ncvo.org.uk/help-and-guidance/governance/responsibilities-for-boards/recruiting-and-inducting-trustees) | — | — | Induction pack contents, buddying |

- **Licence:** GOV.UK content is under the **Open Government Licence v3.0**, so we can reuse and adapt it with attribution. The Governance Code and NCVO material are not OGL: link to them, don't copy them.
- **Machine-readable:** the GOV.UK Content API (`https://www.gov.uk/api/content/<path>`) returns each page as JSON with HTML body, headings and `public_updated_at`. Tested and working. We can pull the content live and show "guidance last updated" for every section.
- **Small corpus:** the core Commission material is about 20–25k words. It fits in a single prompt with room to spare, so there's **no vector database or embeddings pipeline** to build today. Put the guidance in context, add the charity's pack, and require citations.
- **The six duties (CC3)** give us a ready-made structure:
  1. Ensure your charity is carrying out its purposes for the public benefit
  2. Comply with your charity's governing document and the law
  3. Act in your charity's best interests
  4. Manage your charity's resources responsibly
  5. Act with reasonable care and skill
  6. Ensure your charity is accountable
- **Personalisation data:** the [Charity Commission register API](https://register-of-charities.charitycommission.gov.uk/) gives a charity's purposes (objects), income, legal structure and filing history from its charity number. That lets us say "*your* charity's purposes are…" and "*your* next annual return is due…" without anyone typing it in.
- **Jurisdiction:** this covers England and Wales only. Scotland (OSCR) and Northern Ireland (CCNI) have their own regulators and guidance. State this clearly in the tool.

## Concept: "Your first 90 days as a trustee"
A guide built for **one trustee at one charity**, made from two sources:

```
 Charity Commission guidance (OGL, live from GOV.UK)  ─┐
 Register API (purposes, income, structure, filings)  ─┼─► Personalised guide + Q&A with citations
 The charity's own pack (governing doc, accounts,     ─┘
   policies, minutes — uploaded by chair/clerk)
```

### For the new trustee
1. **Start here (5 minutes):** what a trustee is, the six duties in a sentence each, and what happens at the first meeting.
2. **Your charity at a glance:** purposes, income band, structure, who it helps, filing deadlines. Filled in from the register API and the pack.
3. **The six duties, made specific:** for each duty:
   - a plain-English summary *(source: CC3 §x)*
   - **what it means at this charity** *(source: the charity's governing document, policies, accounts)*
   - **questions to ask at your first board meeting**
   - a link to the full guidance
4. **First 90 days checklist:** based on the welcome pack, e.g. read the governing document, understand the budget and financial controls, check the safeguarding and conflicts of interest policies, declare interests, sign the eligibility declaration. Each item can be ticked off.
5. **Ask a question:** "Can I claim expenses?" or "Do we need to report this incident?" Answers quote and link to the paragraph they come from. If the sources don't cover it, the tool says **"ask your chair or clerk"** rather than guessing.

### For the chair or clerk who onboards trustees
- Enter the charity number and upload the charity's pack once. Every new trustee then gets the same guide.
- See where each trustee is on the checklist (stretch goal).

## MVP for 15:30
| Must have | Stretch | Out of scope today |
|---|---|---|
| Ingest CC3, CC3a, the welcome pack and the 5-minute guides from the GOV.UK API, split by section | Register API lookup by charity number | Real charity documents (use a **fictional** charity pack) |
| Six-duty guide page with source links and "last updated" dates | Questions-to-ask generated per duty | Logins and multi-charity accounts |
| First-90-days checklist (ticked off in the browser) | Chair/clerk view of trustee progress | Scotland and NI guidance |
| Q&A over guidance + fictional charity pack, **with citations and a refusal when it doesn't know** | Printable one-page summary | Legal advice of any kind |

## Build approach
- **Stack:** reuse the Supplier Check-Up stack (FastAPI + Jinja + SQLite), so there's one codebase and one demo.
- **Ingestion:** a script fetches the GOV.UK Content API, splits each page by its `<h2>`/`<h3>` headings and stores `{source, url#anchor, heading, text, updated_at}`.
- **Q&A:** Claude via the Anthropic API. Put the full guidance and charity pack in the prompt (prompt caching keeps repeat questions cheap) and require answers to quote section IDs, which we render as links. We'll pick the exact model at build time.
- **Fictional charity pack:** a made-up governing document and short policies for "Riverside Community Food Bank", which already exists in our demo data.

## Risks
| Risk | Mitigation |
|---|---|
| The tool is read as giving legal advice | Clear "this is guidance, not advice" notice. Always cite and link the source. Refuse questions outside the sources and point to the chair or a professional |
| AI answers that sound right but are wrong | Answer only from the provided text, require quotes, and show the source paragraph next to the answer |
| Guidance goes out of date | Fetch live from GOV.UK and show `public_updated_at`. Recent example: CC3 changed on 16 Sep 2026 for SORP 2026 and new accounting thresholds |
| Charity packs contain personal data | Fictional data only today. In a real version, the pack stays private to the charity |
| Wrong jurisdiction | E&W-only notice. Ask for the charity number up front, which also confirms the charity is on the E&W register |

## How it connects to Supplier Check-Up
Duties 4 and 5 (manage resources responsibly; act with reasonable care and skill) cover the **oversight of IT suppliers and cyber risk**. The trustee guide can link "questions to ask" for those duties straight into Supplier Check-Up's question bank. Both tools follow the same pattern: **official guidance, rewritten in plain English, always sourced, applied to your own charity.** Together they could form a small "trustee toolkit" for the demo.

## Questions for the pitcher (the pitcher)
1. Who writes the pack today, the chair, a clerk or staff? Who would set the tool up?
2. What do new trustees actually ask in their first months? Those questions are our test set.
3. Is the main audience small volunteer-run charities, or ones with staff?
4. Is "ask a question" wanted, or is a well-structured guide enough?
5. Would charities trust an AI tool here, or does it need to be content-only?
