# Open trust layer: Trust Centres, open data and the supplier directory

Status: **thin working slice built 4 Dec 2026** (hack day). Everything marked *planned* is designed, not built.

![Open trust layer](../checkup/static/diagrams/open-trust.svg)

## The idea
Firm Footing started (as Supplier Check-Up) as a private tool: one charity checks its IT suppliers. The same evidence, published by choice, becomes an **open layer of trust and compliance data** that any charity or supplier can use:

1. **Charity Trust Centre** (`/trust/{id}`): a public page showing donors, funders and partners that the charity's IT suppliers hold current certifications.
2. **Open data under a share-alike licence** (`/open-data.json`): supplier profiles, the question bank and Trust Centres, under CC BY-SA 4.0.
3. **Supplier sign-up and directory** (`/join`, `/directory`, `/suppliers/{id}`): suppliers join without an invite, answer the shared question pool, and can be found by charities looking for a supplier.

## Two layers
| Public: opt-in, CC BY-SA 4.0 | Private: always |
|---|---|
| Supplier profile: name, services, regions, evidence type/status/dates/reference | Evidence documents themselves |
| Answers the supplier shared with every charity | Answers written for one charity |
| The baseline question bank | Questions one charity raised |
| Trust Centre: counts of certified suppliers, per-supplier status | Charities' verdicts and notes |
| Supplier names on a Trust Centre, only with both consents | Which charity uses which supplier (unless the charity names them) |
| | Contact emails and any personal data |

Nothing moves from private to public without the owner choosing to publish it. Each publish and unpublish writes an audit entry.

## Decisions
- **Licence: CC BY-SA 4.0** for data and the question bank. Charities recognise Creative Commons, it covers UK database rights, and share-alike keeps derived datasets open. ODbL (OpenStreetMap's licence) was the alternative; it's built for databases but less familiar to charities. Code stays MIT.
- **Contributor consent is required.** A supplier can't publish without ticking agreement to the licence (enforced: 400 otherwise). The tick says copies already downloaded can't be recalled after unpublishing.
- **Trust Centres name suppliers only with both consents** (charity opts in, supplier has published). Default is "IT supplier 1": naming suppliers tells an attacker whom to impersonate.
- **Trust Centres are built from facts, never verdicts**, and recalculated on every view, so an expired certificate shows as expired.
- **Directory order is transparent**: completeness (answers + 2 × current evidence), then name. No paid placement, no use of private verdicts, no star ratings. "Listed, not endorsed."
- **Self-declared until verified.** Every public fact is labelled self-declared.

## Planned
### Embeddable Trust Centre (future enhancement)
A charity can put its Trust Centre on its own website, not only link to it.
- **What the charity gets:** a copy-and-paste snippet on its Trust Centre settings, with a preview. For example:
  `<iframe src="https://…/trust/1/embed" title="Riverside Community Food Bank: IT supplier assurance" width="100%" height="320" loading="lazy"></iframe>`
- **What the embed shows:** the same facts as `/trust/{id}` in a compact card: "1 of 2 IT suppliers holds a current Cyber Essentials certificate", the per-supplier status, and the "checked" date. It's live, so an expired certificate shows as expired on the charity's own site too.
- **Links back to the source:** "See the full Trust Centre" goes to `/trust/{id}`. Each named supplier links to its public profile, where the evidence type, reference and dates are shown. Links open in a new tab (`target="_blank" rel="noopener"`).
- **Always says where it came from:** a visible footer, "Embedded from Firm Footing · checked 4 Dec 2026 · open data CC BY-SA 4.0". That's both the licence attribution and an honesty signal, so the embed can't pass as the charity's own claim. The footer can't be switched off.
- **An iframe, not a script.** None of our JavaScript runs on the charity's site, the embed sets no cookies and does no tracking, and the charity's site can't change what it says. The embed page sets a `Content-Security-Policy` that allows framing (`frame-ancestors *`, or the charity's own domains if it lists them). Every other page keeps framing blocked.
- **Consent and unpublishing carry through:** suppliers are named only with both consents, as on the full page. If the charity unpublishes, the embed shows "This Trust Centre is no longer published" with a link to the explanation. It never shows stale facts.
- **Alternatives considered:** a static image badge (works in email signatures and newsletters, but no links inside it and harder to keep accessible). Offer it as a second option later, with alt text that states the facts.
- **Service rules:** no new personal data. Requests to the embed page are ordinary access logs (30 days, rule 1.2). Turning the embed on or off is audited like publishing.

- Verification: email domain and Companies House number checks, then a "verified" badge; checking certificate numbers against the Cyber Essentials register (check its terms before copying any of its data; linking is fine).
- "Report this listing" with a response time.
- Read-only API with paging; dated monthly snapshots.
- Retention: unpublish and delete public profiles after 12 months without an update, with a warning at 11 months.
- Real accounts for self-sign-up: email confirmation, 2-step check, login alerts, session timeouts and activity history (service rules 2.1–2.4).
- The charity's own self check-up as a Trust Centre section.

## Tests
`tests/test_rules.py` checks that open data and public pages never contain private notes, tailored answers or emails; unpublished profiles and Trust Centres return 404; Trust Centres name suppliers only with both consents; publishing needs licence agreement and is audited; self-sign-up stays private until published.
