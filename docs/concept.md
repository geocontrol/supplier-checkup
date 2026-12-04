# Concept: shared IT supplier assurance for charities

Combines two Table E challenges: **IT Provider Check Up** and **Cyber Resilience Explainer**.

## Problem
- Small charities outsource IT and have no technical staff to check whether their providers handle backups, patching, access control and incident response.
- Guidance from NCSC and others is good but too long, and it is written for IT people.
- Suppliers that serve many charities get asked the same questions over and over, if anyone asks at all.

## Model: assure once, share many times
| Actor | Does |
|---|---|
| Charity | Signs up, adds its IT suppliers, sees the supplier's evidence and answers alongside plain-English guidance, and asks new questions |
| Supplier | Uploads evidence once and answers each question once. The answer becomes the **baseline**, which every connected charity can see |
| Question bank | Plain question + *why it matters* + *good answer* + *red flag*. A new question from any charity joins the shared bank |

### Rules
- **Evidence** (Cyber Essentials, CE Plus, ISO 27001, SOC 2, backup restore test, pen test summary, cyber insurance) belongs to the supplier. Every charity connected to that supplier can see it. Its status is worked out from the expiry date: *valid*, *expiring within 60 days*, *expired* or *missing*.
- **Answers** default to the supplier's **baseline**, shared with everyone. A supplier can also give one charity its own answer, and that charity sees it in place of the baseline.
- **Requests**: when a charity asks a question the supplier hasn't answered, it lands in the supplier's inbox. Once answered as a baseline, the request is closed for every charity that asked.
- **Custom questions** raised by one charity are added to the shared bank (marked "raised by a charity"), so others benefit too.

### Alignment with NCSC
Each baseline question is tagged with the area of the [NCSC supplier assurance questions](https://www.ncsc.gov.uk/guidance/supplier-assurance-questions) it covers. The plain-English bank covers incidents and recovery, network protection, data protection, offshoring and personal data, and contract and certifications. It deliberately leaves out physical security and most of personnel security, which matter less for small charities buying managed IT.

## Demo scope (by 15:30)
- Role switcher instead of login (two charities and two suppliers, all made up).
- Charity dashboard: suppliers with an assurance summary (evidence status, questions answered, outstanding).
- Supplier detail for a charity: evidence plus Q&A, with guidance shown next to each answer.
- Supplier inbox: outstanding questions, answer once, upload evidence.
- Guide page: the question bank as a standalone cyber resilience explainer.

## Out of scope today
Real authentication, verifying documents, email notifications, scoring algorithms, and multi-user organisations.
