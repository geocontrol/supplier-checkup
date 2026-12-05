# Demo script (3 minutes)

*The script from Charity Tools Hack Day #1, when the service was called Supplier Check-Up and the slides were on the site. Kept as a record; the service is now Firm Footing.*

**Before you start:** press "Reset demo data" on the home page (it clears the database *and* the uploaded files). Open these tabs in order:
1. `/how-it-works` (scrolled to section 1, "Why sharing matters")
2. `/c/1/s/1` (Riverside's view of Larkspur)
3. `/c/2/s/1` (Hollybrook's view of Larkspur)
4. `/s/1` (Larkspur's inbox)
5. `/audit`, then `/c/1/report`
6. `/how-it-works`, scrolled to section 2 ("The first time: a supplier is invited once")

Everything shown is fictional: two made-up charities, two made-up suppliers.

---

### 1. The problem, in one picture (25s) · tab 1
![Ask once diagram](../checkup/static/diagrams/ask-once.svg)

> "Small charities depend on outside IT providers, and most don't know what to ask them. When they do ask, a provider that serves three charities answers the same twelve questions three times: thirty-six conversations. Supplier Check-Up turns that into twelve answers, given once, that every charity can see."

### 2. A charity checks its supplier (35s) · tab 2
- Riverside Food Bank's view of **Larkspur IT**. Point at the evidence: a current **Cyber Essentials** certificate, but the **backup restore test has expired**.
- Open the Backups answer: *"Our last full restore test was in the summer; we're due another."* Open **What to look for**: the red flag is *"We back up every night" with no mention of testing*.
- Mark it **Concern**. "That verdict is private to Riverside. Larkspur never sees it."
- Point at **"Changed on … · see 1 earlier version"** under the answer, and open it: the earlier answer said only *"We back up nightly."* "If a supplier quietly changes an answer, charities can see what it said before."

### 3. Sharing pays off (30s) · tab 3
- Hollybrook Youth Trust uses Larkspur too. It never asked anything, but four answers are already there, marked **"Already answered for another charity, so nobody had to ask twice."**
- Ask a new question: *"Can you train our staff and volunteers to spot phishing emails?"*

### 4. The supplier answers once (35s) · tab 4
- Larkspur's inbox: Hollybrook's question is waiting. Answer it, shared with **every charity** (the baseline). Mention that a supplier can also answer for just one charity.
- Then update the **Backups** answer under "Your answers": *"Nightly backups, 30-day retention. Full restore tested 2 Dec 2026, restored in 3 hours."*
- Back to tab 2 and refresh: Riverside sees the phishing answer it never asked for, and the backups answer now shows **2 earlier versions**.

### 5. Every change is recorded (20s) · tab 5
- The **audit log**: every change you just made, with who, what (before → after), when and where from. It's written in the same database step as the change, and the database refuses to edit or delete an entry.
- "No sign-in yet, so 'who' is the role you're viewing as. That's what our own rules ask of a prototype."
- Optional, if there's time: on `/how-it-works`, sections 6 and 7 show the audit trail and how uploaded files are deleted with their records.

### 5b. What the board sees (20s) · `/c/1/report`
- Riverside's **Board report**: one page for trustees' papers. The concern you flagged in step 2 and the expired restore test are at the top, under "For the board to act on". "Print or save as PDF" makes it A4.
- "This is how a trustee who isn't technical finds out what to ask at the next board meeting. The Trustee Guide's cyber page tells them to ask for it."

### 5c. An open layer of trust (25s, optional) · `/directory`, `/trust/1`
- The **directory**: suppliers who chose to publish, filtered by region and certification. "Facts and dates, not ratings. Nobody can pay to rank higher."
- Riverside's **Trust Centre**: "1 of 2 suppliers holds current Cyber Essentials", built from evidence, updates itself. Suppliers aren't named by default, which makes them harder to impersonate.
- Everything published is open data under **CC BY-SA 4.0**: `/open-data.json`. Private verdicts and tailored answers never leave the private layer, and there are tests for that.

### 6. Where it goes next (25s) · tab 6
![Invite first diagram](../checkup/static/diagrams/invite-first.svg)

> "Today a charity adds a supplier by hand. Next, the charity sends **one invite**. The supplier creates an account once, and every charity that adds it later is connected straight away, with no new invite. The dashed boxes are designed, not built: verification, secure sign-in, login alerts and session timeouts."

**Close:** "Ask once, share with every charity. Check your IT supplier like a trustee should, without being an IT expert." Point to the **Trustee Guide**: its duty 4 page quotes the Charity Commission saying trustees stay responsible for cyber security, and links here.

---

**If something goes wrong:** "Reset demo data" restores the starting state in a second. The diagrams are also in `docs/flows.md` if the app won't start.
