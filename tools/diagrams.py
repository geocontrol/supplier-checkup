"""Draw the Firm Footing explainer diagrams and wireframes as standalone SVG files.

Standard library only. Writes checkup/static/diagrams/*.svg, plus wireframes.json
(each wireframe's title, description and numbered callouts, which /how-it-works
lists under the image, so the numbers and the words can't drift apart).

Each file carries its own <style>, with the app's CSS variables and light-mode
fallbacks. Opened on its own (GitHub, slides) it uses the fallbacks. Inlined in
/how-it-works it follows the app's light and dark colours.

Solid boxes are steps the demo does today. Dashed boxes tagged "Planned" are
designed but not built yet.

Wireframes (wf-*.svg) are low-fidelity screens: grey boxes and lines, short real
labels, the primary button filled in teal, and numbered sun-yellow callouts.

Re-run after editing:  python3 -I tools/diagrams.py
"""

import json
from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "checkup" / "static" / "diagrams"

STYLE = """
.dg{font-family:"Atkinson Hyperlegible",system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;font-size:14px}
.dg text{fill:var(--ink,#1d2433)}
.dg .bg{fill:var(--surface,#fff)}
.dg .t-muted{fill:var(--muted,#5d6475);font-size:12.5px}
.dg .t-head{font-weight:700;font-size:15px}
.dg .t-inv{fill:var(--brand-ink,#fff);font-weight:600}
.dg .t-strong{font-weight:600}
.dg .lbl{fill:var(--muted,#5d6475);font-size:12.5px;font-weight:600;paint-order:stroke;stroke:var(--surface,#fff);stroke-width:4px;stroke-linejoin:round}
.dg .box{fill:var(--surface,#fff);stroke:var(--brand,#1f5f5b);stroke-width:1.5}
.dg .box.planned{stroke:var(--muted,#5d6475);stroke-dasharray:6 4}
.dg .box.ok{fill:var(--ok-bg,#e6f4ec);stroke:var(--ok,#1e7a46)}
.dg .box.warn{fill:var(--warn-bg,#fdf3dc);stroke:var(--warn,#8a5a00)}
.dg .box.bad{fill:var(--bad-bg,#fbe7e5);stroke:var(--bad,#a3271f)}
.dg .box.fill{fill:var(--brand,#1f5f5b);stroke:none}
.dg .box.quiet{fill:var(--bg,#f7f6f2);stroke:var(--line,#e2dfd6)}
.dg .lane{fill:var(--accent,#e9f2f1)}
.dg .lane.alt{fill:var(--bg,#f7f6f2)}
.dg .edge{fill:none;stroke:var(--muted,#5d6475);stroke-width:1.6}
.dg .edge.tangle{stroke-width:1.1;opacity:.6}
.dg .rule{stroke:var(--line,#e2dfd6);stroke-width:1.5;stroke-dasharray:4 4}
.dg .head{fill:var(--muted,#5d6475)}
.dg .tag{fill:var(--warn-bg,#fdf3dc);stroke:var(--warn,#8a5a00);stroke-width:1}
.dg .tag-t{fill:var(--warn,#8a5a00);font-size:11px;font-weight:700}
.dg .ok-t{fill:var(--ok,#1e7a46);font-weight:600}
.dg .warn-t{fill:var(--warn,#8a5a00);font-weight:600}
.dg .bad-t{fill:var(--bad,#a3271f);font-weight:600}
.dg .wf-frame{fill:var(--surface,#fff);stroke:var(--muted,#5d6475);stroke-width:1.5}
.dg .wf-bar{fill:var(--bg,#f7f6f2);stroke:var(--line,#c9c4b8)}
.dg .wf-dot{fill:var(--line,#c9c4b8)}
.dg .wf-box{fill:var(--bg,#f7f6f2);stroke:var(--line,#c9c4b8);stroke-width:1.2}
.dg .wf-box.planned{fill:none;stroke:var(--muted,#5d6475);stroke-dasharray:6 4;stroke-width:1.5}
.dg .wf-card{fill:var(--surface,#fff);stroke:var(--line,#c9c4b8);stroke-width:1.2}
.dg .wf-line{fill:var(--line,#c9c4b8)}
.dg .wf-t{font-size:13px}
.dg .wf-s{font-size:12px;fill:var(--muted,#5d6475)}
.dg .wf-h{font-weight:700;font-size:19px}
.dg .wf-h2{font-weight:700;font-size:15px}
.dg .wf-btn{fill:var(--brand,#1f5f5b)}
.dg .wf-btn-t{fill:var(--brand-ink,#fff);font-weight:700;font-size:13px}
.dg .wf-btn2{fill:var(--surface,#fff);stroke:var(--brand,#1f5f5b);stroke-width:1.5}
.dg .wf-btn2-t{fill:var(--brand,#1f5f5b);font-weight:700;font-size:13px}
.dg .wf-link{fill:var(--brand,#1f5f5b);font-size:12px;text-decoration:underline}
.dg .wf-now{fill:var(--accent,#e9f2f1);stroke:var(--brand,#1f5f5b);stroke-width:3}
.dg .wf-done{fill:var(--ok-bg,#e6f4ec);stroke:var(--ok,#1e7a46);stroke-width:1.2}
.dg .wf-accent{fill:var(--accent,#e9f2f1)}
.dg .wf-ok{fill:var(--ok-bg,#e6f4ec)}
.dg .wf-warn{fill:var(--warn-bg,#fdf3dc);stroke:var(--warn,#8a5a00);stroke-width:1}
.dg .wf-bad{fill:var(--bad-bg,#fbe7e5)}
.dg .wf-edge-brand{fill:var(--brand,#1f5f5b)}
.dg .wf-edge-bad{fill:var(--bad,#a3271f)}
.dg .wf-edge-warn{fill:var(--warn,#8a5a00)}
.dg .co{fill:#f2c14e;stroke:#1d2433;stroke-width:1.5}
.dg .co-t{fill:#1d2433;font-weight:700;font-size:13px}
"""

LH = 18  # line height for multi-line labels


class Diagram:
    def __init__(self, name: str, w: int, h: int, title: str, desc: str):
        self.name, self.w, self.h, self.title, self.desc = name, w, h, title, desc
        self.parts: list[str] = []

    def text(self, x, y, label, cls="", anchor="middle"):
        lines = label.split("\n")
        y0 = y - (len(lines) - 1) * LH / 2 + 5  # +5 ≈ centre a 14px line on y
        spans = "".join(f'<tspan x="{x}" y="{y0 + i * LH:.1f}">{escape(s)}</tspan>' for i, s in enumerate(lines))
        self.parts.append(f'<text class="{cls}" text-anchor="{anchor}">{spans}</text>')

    def tag(self, x, y):
        self.parts.append(f'<rect class="tag" x="{x - 64}" y="{y - 9}" width="60" height="18" rx="9"/>')
        self.parts.append(f'<text class="tag-t" x="{x - 34}" y="{y + 4}" text-anchor="middle">Planned</text>')

    def box(self, x, y, w, h, label, cls="", planned=False, text_cls=""):
        cls = ("box " + cls + (" planned" if planned else "")).strip()
        self.parts.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="10"/>')
        self.text(x + w / 2, y + h / 2, label, text_cls)
        if planned:
            self.tag(x + w, y)

    def diamond(self, cx, cy, w, h, label, planned=False):
        pts = f"{cx},{cy - h / 2} {cx + w / 2},{cy} {cx},{cy + h / 2} {cx - w / 2},{cy}"
        self.parts.append(f'<polygon class="box{" planned" if planned else ""}" points="{pts}"/>')
        self.text(cx, cy, label)
        if planned:
            self.tag(cx + w / 2, cy - h / 2 + 4)

    def arrow(self, *pts, label=None, at=None, cls="edge", head=True):
        d = "M" + " L".join(f"{x},{y}" for x, y in pts)
        end = f' marker-end="url(#ah-{self.name})"' if head else ""
        self.parts.append(f'<path class="{cls}" d="{d}"{end}/>')
        if label:
            x, y = at
            self.text(x, y, label, "lbl")

    def lanes(self, heads: list[str], top=0):
        lw = self.w / len(heads)
        for i, h in enumerate(heads):
            self.parts.append(
                f'<rect class="lane{" alt" if i % 2 else ""}" x="{i * lw}" y="{top}" width="{lw}" height="{self.h - top}"/>')
            self.text(i * lw + lw / 2, top + 26, h, "t-head")

    def svg(self) -> str:
        n = self.name
        return (
            f'<svg xmlns="http://www.w3.org/2000/svg" class="dg" viewBox="0 0 {self.w} {self.h}" '
            f'role="img" aria-labelledby="{n}-t {n}-d">'
            f'<title id="{n}-t">{escape(self.title)}</title><desc id="{n}-d">{escape(self.desc)}</desc>'
            f"<style>{STYLE}</style>"
            f'<defs><marker id="ah-{n}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
            f'orient="auto-start-reverse"><path class="head" d="M0,0 L10,5 L0,10 z"/></marker></defs>'
            f'<rect class="bg" width="{self.w}" height="{self.h}" rx="12"/>'
            + "".join(self.parts) + "</svg>\n"
        )


# ---------------------------------------------------------------- diagrams

def ask_once() -> Diagram:
    d = Diagram("ask-once", 960, 360, "Ask once, share with every charity",
                "Without Supplier Check-Up, three charities each ask one supplier the same twelve questions: 36 separate "
                "conversations. With Supplier Check-Up, the supplier answers the twelve questions once and every connected "
                "charity sees the same answers and evidence.")
    d.text(230, 34, "Without Supplier Check-Up", "t-head")
    d.text(720, 34, "With Supplier Check-Up", "t-head")
    d.parts.append('<line class="rule" x1="480" y1="20" x2="480" y2="340"/>')
    names = ["Riverside\nFood Bank", "Hollybrook\nYouth Trust", "A third\ncharity"]
    # left: every charity has its own tangle of conversations with the supplier
    for i, n in enumerate(names):
        cy = 98 + i * 82
        d.box(30, cy - 28, 150, 56, n)
        for off in (-12, -4, 4, 12):
            d.arrow((180, cy + off), (310, 180 + off * 1.6 + (i - 1) * 6), cls="edge tangle", head=False)
    d.text(245, 92, "12 questions", "lbl")
    d.text(245, 270, "12 questions", "lbl")
    d.text(245, 183, "12 questions", "lbl")
    d.box(310, 148, 140, 64, "Larkspur\nIT Support")
    d.text(230, 312, "3 charities × 12 questions = 36 conversations", "t-strong")
    d.text(230, 334, "and every answer comes out slightly different, or never", "t-muted")
    # right: one answer bank, fanned out
    d.box(500, 148, 120, 64, "Larkspur\nIT Support")
    d.arrow((620, 180), (648, 180))
    d.box(650, 120, 130, 120, "Answered\nonce\n\n12 answers\n+ evidence", "fill", text_cls="t-inv")
    for i, n in enumerate(names):
        cy = 98 + i * 82
        d.arrow((780, 180), (808, cy))
        d.box(810, cy - 28, 135, 56, n)
    d.text(720, 312, "12 answers, given once, seen by every charity", "t-strong")
    d.text(720, 334, "and a charity joining tomorrow sees them on day one", "t-muted")
    return d


def lane_box(d, col, row, label, cls="", planned=False):
    """Swimlane box: 3 columns of 320, rows 105 apart from y=100."""
    cx, cy = 160 + col * 320, 100 + row * 105
    d.box(cx - 135, cy - 35, 270, 70, label, cls, planned)
    return cx, cy


def invite_first() -> Diagram:
    d = Diagram("invite-first", 960, 580, "The first time: a supplier is invited once",
                "Riverside adds Larkspur IT. Firm Footing looks for Larkspur and doesn't find it, so it sends one invite "
                "email with a single-use link that expires in 14 days. Riverside sees that the invite is waiting. "
                "Larkspur opens the link, confirms its email and sets a password and a 2-step check, which creates its "
                "account. Larkspur uploads evidence and answers each question once. Firm Footing saves these as baseline "
                "answers, and Riverside sees them with the good-answer and red-flag guide.")
    d.lanes(["Charity (Riverside)", "Firm Footing", "IT supplier (Larkspur)"])
    lane_box(d, 0, 0, "Adds Larkspur IT as a supplier\n(name + contact email)")
    d.arrow((295, 100), (378, 100))
    d.diamond(480, 100, 200, 84, "Is Larkspur already\non Firm Footing?", planned=True)
    d.text(592, 100, "Yes: see the next diagram", "t-muted", anchor="start")
    d.arrow((480, 142), (480, 168), label="No", at=(498, 154))
    lane_box(d, 1, 1, "Sends ONE invite email\none-time link, expires in 14 days", planned=True)
    d.arrow((615, 205), (663, 205))
    lane_box(d, 2, 1, "Larkspur gets the invite", planned=True)
    d.arrow((345, 205), (297, 205))
    lane_box(d, 0, 1, "Sees 'Invite sent, waiting'\ncan resend or fix the email", planned=True)
    d.arrow((800, 240), (800, 273))
    lane_box(d, 2, 2, "Opens the link, confirms email,\nsets a password + 2-step check", planned=True)
    d.arrow((665, 310), (617, 310), label="account", at=(641, 298))
    lane_box(d, 1, 2, "Creates Larkspur's account\nremembers device · audit entry", planned=True)
    d.arrow((800, 345), (800, 378))
    lane_box(d, 2, 3, "Uploads evidence once,\nanswers each question once")
    d.arrow((800, 450), (800, 520), (617, 520))
    lane_box(d, 1, 4, "Saves them as baseline answers,\nshared with connected charities")
    d.arrow((345, 520), (297, 520))
    lane_box(d, 0, 4, "Sees the answers and evidence\nwith 'good answer / red flag'")
    return d


def invite_after() -> Diagram:
    d = Diagram("invite-after", 960, 440, "Every time after: charities connect, no new invite",
                "Hollybrook adds Larkspur IT. Firm Footing finds Larkspur already has an account, matched on company "
                "number or a verified email domain. It connects Hollybrook to Larkspur without a new invite or account. "
                "Hollybrook sees Larkspur's existing answers and evidence straight away, and Larkspur is told Hollybrook "
                "has connected. Only questions with no answer yet go to Larkspur's inbox, and Larkspur answers them once "
                "for every charity.")
    d.lanes(["Charity (Hollybrook)", "Firm Footing", "IT supplier (Larkspur)"])
    lane_box(d, 0, 0, "Adds Larkspur IT as a supplier")
    d.arrow((295, 100), (378, 100))
    d.diamond(480, 100, 200, 84, "Is Larkspur already\non Firm Footing?", planned=True)
    d.arrow((480, 142), (480, 168), label="Yes", at=(500, 154))
    lane_box(d, 1, 1, "Connects Hollybrook to Larkspur\nno new invite, no new account")
    d.arrow((615, 205), (663, 205))
    lane_box(d, 2, 1, "Gets a notice: 'Hollybrook Youth\nTrust has connected with you'", planned=True)
    d.arrow((345, 205), (297, 205))
    lane_box(d, 0, 1, "Sees Larkspur's answers and\nevidence straight away", "ok")
    d.arrow((480, 240), (480, 273))
    lane_box(d, 1, 2, "Only unanswered questions\ngo to Larkspur's inbox")
    d.arrow((615, 310), (663, 310))
    lane_box(d, 2, 2, "Answers the gaps once,\nfor every charity")
    d.text(480, 392, "Matched on company number or a verified email domain, not just the name,",
           "t-muted")
    d.text(480, 412, "so nobody can pose as a supplier and collect a charity's questions.", "t-muted")
    return d


def question_flow() -> Diagram:
    d = Diagram("question-flow", 960, 800, "What happens when a charity asks a question",
                "A charity asks a question. If it isn't in the shared question bank yet, it is added, marked as raised "
                "by a charity. If the supplier has already answered it, the charity sees the answer straight away. "
                "If not, it goes to the supplier's inbox and the supplier answers once, either for every connected "
                "charity (a baseline answer) or just for this charity (a tailored answer). Each charity then marks "
                "the answer as looks good, not sure or concern, and that verdict stays private to the charity.")
    d.box(340, 20, 280, 64, "A charity asks a question", "fill", text_cls="t-inv")
    d.arrow((480, 84), (480, 113))
    d.diamond(480, 170, 280, 110, "Is it already in the\nshared question bank?")
    d.arrow((620, 170), (688, 170), label="No", at=(654, 160))
    d.box(690, 140, 230, 60, "Added to the bank, marked\n'raised by a charity'")
    d.arrow((805, 200), (805, 300), (622, 300))
    d.arrow((480, 225), (480, 243), label="Yes", at=(500, 236))
    d.diamond(480, 300, 280, 110, "Has the supplier\nalready answered it?")
    d.arrow((340, 300), (272, 300), label="Yes", at=(306, 290))
    d.box(40, 270, 230, 60, "The charity sees the\nanswer straight away", "ok")
    d.arrow((480, 355), (480, 388), label="No", at=(498, 371))
    d.box(340, 390, 280, 60, "Goes to the supplier's inbox")
    d.arrow((480, 450), (480, 478))
    d.box(340, 480, 280, 60, "The supplier answers it once")
    d.arrow((480, 540), (480, 568))
    d.diamond(480, 625, 280, 110, "For every charity,\nor just this one?")
    d.arrow((340, 625), (272, 625), label="Everyone", at=(306, 613))
    d.box(40, 595, 230, 60, "Baseline: every connected\ncharity sees it")
    d.arrow((620, 625), (688, 625), label="Just them", at=(654, 613))
    d.box(690, 595, 230, 60, "Tailored: only this\ncharity sees it")
    d.arrow((155, 655), (155, 718))
    d.arrow((805, 655), (805, 718))
    d.arrow((40, 300), (18, 300), (18, 750), (98, 750))
    d.box(100, 720, 760, 60, "Each charity marks it: Looks good · Not sure · Concern\n"
                             "Its verdict stays private to that charity", "quiet")
    return d


def evidence_life() -> Diagram:
    d = Diagram("evidence-life", 960, 250, "Evidence is uploaded once and stays current",
                "Evidence starts as missing. The supplier uploads it once and every connected charity sees it as "
                "valid. Sixty days before it expires it shows as expiring, and the supplier is reminded (planned). "
                "On the expiry date every charity sees it turn to expired. When the supplier uploads the new "
                "certificate it is valid again for everyone.")
    d.box(20, 80, 120, 50, "Missing", "quiet", text_cls="t-muted")
    d.arrow((140, 105), (168, 105))
    d.box(170, 80, 160, 50, "Supplier uploads\nit once")
    d.arrow((330, 105), (358, 105))
    d.parts.append('<rect class="box ok" x="360" y="85" width="320" height="40" rx="6"/>')
    d.text(520, 105, "✓ Valid · shown to every charity", "ok-t")
    d.parts.append('<rect class="box warn" x="682" y="85" width="136" height="40" rx="0"/>')
    d.text(750, 105, "! Expiring", "warn-t")
    d.parts.append('<rect class="box bad" x="820" y="85" width="120" height="40" rx="6"/>')
    d.text(880, 105, "✕ Expired", "bad-t")
    d.arrow((682, 70), (682, 83), cls="edge", head=True)
    d.text(682, 58, "60 days before expiry: reminder to the supplier", "t-muted")
    d.tag(895, 62)
    d.text(866, 150, "On the expiry date every charity sees it turn red", "t-muted", anchor="end")
    d.arrow((880, 125), (880, 205), (250, 205), (250, 132))
    d.text(565, 196, "New certificate uploaded: valid again for everyone", "lbl")
    return d


def audit_trail() -> Diagram:
    d = Diagram("audit-trail", 960, 330, "Every change writes an audit entry in the same transaction",
                "A charity or supplier changes something. The route checks access, then makes the change and "
                "writes an audit entry in one database transaction, so neither can happen without the other. The "
                "entry records who (the demo role), what (record and before/after, emails masked), when (UTC) and "
                "where from (IP). Charities read answer history from these entries, and admins read the audit log "
                "page. The database refuses edits and deletes of entries. Planned: real user IDs and sessions once "
                "there is sign-in, recording failed attempts, and pruning after 12 months.")
    d.box(20, 60, 170, 64, "Charity or supplier\nchanges something")
    d.arrow((190, 92), (218, 92))
    d.box(220, 60, 150, 64, "Route checks\naccess")
    d.parts.append('<rect class="box quiet" x="400" y="24" width="300" height="206" rx="12"/>')
    d.text(550, 44, "One transaction: both or neither", "t-strong")
    d.box(420, 62, 260, 58, "The change\n(answer, evidence, verdict…)")
    d.box(420, 140, 260, 72, "Audit entry: who, what,\nbefore → after, when, from where")
    d.arrow((370, 86), (418, 86))
    d.arrow((370, 100), (394, 100), (394, 176), (418, 176))
    d.box(740, 30, 200, 56, "Answer history on\nthe charity's page", "ok")
    d.box(740, 104, 200, 56, "Audit log page\n(admin view)", "ok")
    d.box(740, 178, 200, 56, "Pruned after\n12 months (R1.2)", planned=True)
    d.arrow((680, 160), (710, 160), (710, 58), (738, 58))
    d.arrow((680, 170), (720, 170), (720, 132), (738, 132))
    d.arrow((680, 196), (738, 206))
    d.box(20, 170, 170, 64, "Sign-in: real user\nID and session (R2.3)", planned=True)
    d.arrow((190, 202), (295, 202), (295, 126), cls="edge tangle")
    d.box(220, 254, 150, 52, "Failed attempts\nrecorded too", planned=True)
    d.arrow((295, 254), (295, 236), cls="edge tangle", head=False)
    d.text(550, 262, "🔒 Append-only: the database refuses any", "t-muted")
    d.text(550, 282, "UPDATE or DELETE of an audit entry", "t-muted")
    return d


def file_cleanup() -> Diagram:
    d = Diagram("file-cleanup", 960, 330, "No file outlives its evidence record",
                "A supplier uploads a file. It is stored under a random name and an evidence row points to it. "
                "Five things delete files: replacing evidence deletes the old file once the save has committed; "
                "removing evidence deletes its file; resetting the demo clears the whole file store; a save that "
                "fails deletes the new file; and a sweep on start-up deletes any file no row points to after 24 "
                "hours. Planned: a scheduled daily sweep, an hourly temp-file sweep and a malware scan before "
                "anyone can download.")
    d.box(20, 130, 160, 64, "Supplier uploads\na file (10 MB max)")
    d.arrow((180, 162), (228, 162))
    d.box(230, 60, 220, 56, "Evidence row names\nits file (owner)")
    d.box(230, 140, 220, 64, "File store\ndata/uploads/", "fill", text_cls="t-inv")
    d.arrow((340, 116), (340, 138), cls="edge tangle")
    d.box(230, 236, 220, 56, "Malware scan before\nanyone downloads", planned=True)
    d.arrow((340, 204), (340, 234), cls="edge tangle")
    rows = [
        ("Replace: old file deleted\nafter the save commits", False),
        ("Remove evidence:\nits file is deleted", False),
        ("Reset demo data:\nwhole store cleared", False),
        ("Save fails: the new\nfile is deleted", False),
    ]
    for i, (label, planned) in enumerate(rows):
        y = 20 + i * 74
        d.box(540, y, 190, 58, label, "bad", planned=planned)
        d.arrow((540, y + 29), (500, y + 29), (500, 172), (452, 172), cls="edge tangle")
    d.box(760, 20, 180, 58, "Orphan sweep on start\n(24-hour grace)", "bad")
    d.box(760, 94, 180, 58, "Same sweep, daily\non a schedule", planned=True)
    d.box(760, 168, 180, 58, "Hourly temp-file\nsweep", planned=True)
    d.arrow((760, 49), (744, 49), (744, 300), (500, 300), (500, 172), cls="edge tangle", head=False)
    d.text(850, 270, "Jobs log counts,", "t-muted")
    d.text(850, 288, "never file names", "t-muted")
    return d


def board_report() -> Diagram:
    d = Diagram("board-report", 960, 300, "The board report: one page for trustees' papers",
                "The report is built for one charity from four sources: supplier evidence and its expiry dates, "
                "answers with the charity's private verdicts, questions still waiting, and answer changes from the "
                "audit log. It lists actions for the board, most serious first, then each supplier. It can be "
                "printed or saved as a PDF, and making it is recorded in the audit log as an export. Planned: the "
                "charity's own self check-up as a fifth source, and a yearly reminder to take it to the board.")
    srcs = [("Evidence + expiry dates", False), ("Answers + your\nprivate verdicts", False),
            ("Questions still waiting", False), ("Answer changes\n(audit log)", False), ("Self check-up", True)]
    for i, (label, planned) in enumerate(srcs):
        y = 14 + i * 56
        d.box(20, y, 210, 46, label, "quiet" if not planned else "", planned=planned)
        d.arrow((230, y + 23), (300, 150), cls="edge tangle")
    d.box(302, 100, 230, 100, "Board report for\none charity: actions\nfirst, then suppliers", "fill", text_cls="t-inv")
    d.arrow((532, 130), (598, 90))
    d.box(600, 50, 170, 60, "Print or save\nas PDF", "ok")
    d.arrow((532, 170), (598, 200))
    d.box(600, 172, 170, 60, "Audit log:\n'export' entry", "ok")
    d.arrow((770, 80), (808, 80))
    d.box(810, 40, 130, 80, "Trustees'\npapers")
    d.box(810, 172, 130, 60, "Yearly\nreminder", planned=True)
    d.arrow((875, 172), (875, 122), cls="edge tangle")
    return d


def open_trust() -> Diagram:
    d = Diagram("open-trust", 960, 400, "The open trust layer: public by choice, private by default",
                "Two layers. The private layer holds each charity's verdicts and notes, tailored answers, which "
                "charity asked what, contact details and evidence documents; none of it is ever published. A "
                "supplier who agrees to the CC BY-SA 4.0 licence publishes a profile: evidence status and answers "
                "shared with every charity. A charity can publish a Trust Centre built from its suppliers' evidence, "
                "naming suppliers only if both agree. Published data appears in the directory, on Trust Centre "
                "pages and in one open data download. Suppliers can also sign up directly and answer the shared "
                "question pool. Planned: verification of domains and company numbers, reporting misleading "
                "listings, an embeddable Trust Centre for the charity's own website (linking back to the source), and an API.")
    d.parts.append('<rect class="lane" x="0" y="0" width="960" height="190"/>')
    d.text(20, 26, "Public, opt-in, CC BY-SA 4.0", "t-head", anchor="start")
    d.parts.append('<rect class="lane alt" x="0" y="190" width="960" height="210"/>')
    d.text(20, 216, "Private, always", "t-head", anchor="start")
    d.box(30, 50, 200, 60, "Directory: find an\nIT supplier", "ok")
    d.box(260, 50, 200, 60, "Supplier public\nprofile", "ok")
    d.box(490, 50, 200, 60, "Charity Trust Centre", "ok")
    d.box(720, 50, 210, 60, "open-data.json\n(dated, licensed)", "ok")
    d.box(260, 126, 200, 48, "Verification badges", planned=True)
    d.box(720, 126, 210, 48, "Read-only API", planned=True)
    d.box(30, 126, 200, 48, "Report a listing", planned=True)
    d.arrow((260, 80), (232, 80)); d.arrow((460, 80), (488, 80)); d.arrow((690, 80), (718, 80))
    d.box(30, 240, 200, 60, "Supplier signs up\nor is invited")
    d.box(260, 240, 200, 60, "Evidence + answers\nfor every charity")
    d.box(490, 240, 200, 60, "Charity's suppliers\n+ their evidence")
    d.box(720, 240, 210, 130, "Never published:\nverdicts and notes,\ntailored answers, who\nasked what, contact\ndetails, documents", "bad")
    d.arrow((230, 270), (258, 270))
    d.arrow((360, 240), (360, 112), label="supplier publishes + agrees licence", at=(360, 205))
    d.arrow((520, 240), (520, 112), label="charity publishes", at=(600, 205))
    d.box(550, 126, 140, 48, "Embed on\ncharity website", planned=True)
    d.text(130, 330, "Every publish or unpublish is", "t-muted")
    d.text(130, 348, "recorded in the audit log", "t-muted")
    d.text(475, 330, "Trust Centre names a supplier only if", "t-muted")
    d.text(475, 348, "the charity AND the supplier agree", "t-muted")
    return d


def joining_routes() -> Diagram:
    d = Diagram("joining-routes", 960, 330, "Ways to join Firm Footing",
                "Charities: sign up (planned; in the demo, pick a charity under View as), add the IT suppliers you "
                "use, then invite each supplier once (planned; today they are added by hand). You can also find a "
                "supplier in the open directory. Then check their answers and evidence, take the board report to "
                "trustees, and optionally publish a Trust Centre. Suppliers: three ways in. Invited by a charity "
                "(planned), list yourself directly (built), or be connected when a charity adds you. Then answer "
                "the shared question pool once and add evidence, and optionally publish a profile in the directory.")
    d.parts.append('<rect class="lane" x="0" y="0" width="960" height="150"/>')
    d.text(20, 24, "Charity", "t-head", anchor="start")
    d.parts.append('<rect class="lane alt" x="0" y="150" width="960" height="180"/>')
    d.text(20, 174, "IT supplier", "t-head", anchor="start")
    # charity route
    d.box(20, 50, 150, 60, "Sign up", planned=True)
    d.arrow((170, 80), (196, 80))
    d.box(198, 50, 170, 60, "Add your IT suppliers\n(or find one)", "ok")
    d.arrow((368, 80), (394, 80))
    d.box(396, 50, 170, 60, "Check answers\n+ evidence", "ok")
    d.arrow((566, 80), (592, 80))
    d.box(594, 50, 160, 60, "Board report", "ok")
    d.arrow((754, 80), (780, 80))
    d.box(782, 50, 160, 60, "Publish a Trust\nCentre (optional)", "ok")
    # supplier routes
    d.box(20, 190, 170, 40, "Invited by a charity", planned=True)
    d.box(20, 236, 170, 40, "List yourself: /join", "ok")
    d.box(20, 282, 170, 40, "Added by a charity", "ok")
    for y in (210, 256, 302):
        d.arrow((190, y), (246, 256), cls="edge tangle")
    d.box(248, 226, 220, 60, "Answer the shared\nquestions once + evidence", "ok")
    d.arrow((468, 256), (500, 256))
    d.box(502, 226, 200, 60, "Every charity you work\nwith sees the answers", "ok")
    d.arrow((702, 256), (730, 256))
    d.box(732, 226, 210, 60, "Publish a profile in\nthe directory (optional)", "ok")
    return d


# ---------------------------------------------------------------- wireframes

class Wireframe(Diagram):
    """A low-fidelity screen: grey boxes and lines, short real labels, the primary
    button filled in teal, and numbered callouts. Callout text goes in wireframes.json."""

    def __init__(self, name, h, title, desc, url):
        super().__init__(name, 860, h, title, desc)
        self.callouts: list[str] = []
        self.parts.append(f'<rect class="wf-frame" x="10" y="10" width="840" height="{h - 20}" rx="10"/>')
        self.parts.append('<path class="wf-bar" d="M10,20 a10,10 0 0 1 10,-10 h820 a10,10 0 0 1 10,10 v18 h-840 z"/>')
        for k in range(3):
            self.parts.append(f'<circle class="wf-dot" cx="{28 + k * 14}" cy="24" r="4"/>')
        self.parts.append('<rect class="wf-box" x="90" y="16" width="420" height="16" rx="8"/>')
        self.t(100, 24, url, "wf-s")
        # the site header: the stepping-stones mark and the wordmark, then grey nav links
        for k, (yy, hh, op) in enumerate(((60, 10, .55), (54, 16, .8), (46, 24, 1))):
            self.parts.append(f'<rect class="wf-btn" x="{30 + k * 11}" y="{yy}" width="9" height="{hh}" rx="3" opacity="{op}"/>')
        self.t(68, 60, "Firm Footing", "wf-h2")
        for k in range(5):
            self.line(520 + k * 62, 58, 48)
        self.parts.append('<line x1="10" y1="82" x2="850" y2="82" class="rule" style="stroke-dasharray:none"/>')

    def t(self, x, y, label, cls="wf-t", anchor="start"):
        self.text(x, y, label, cls, anchor)

    def line(self, x, y, w, h=7):
        self.parts.append(f'<rect class="wf-line" x="{x}" y="{y}" width="{w}" height="{h}" rx="3"/>')

    def lines(self, x, y, widths, gap=14):
        for k, w in enumerate(widths):
            self.line(x, y + k * gap, w)

    def rect(self, x, y, w, h, cls="wf-box", rx=6, planned=False):
        if planned:
            cls = "wf-box planned"
        self.parts.append(f'<rect class="{cls}" x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}"/>')
        if planned:
            self.tag(x + w, y)

    def btn(self, x, y, w, label, primary=True, h=34):
        if primary:
            self.parts.append(f'<rect class="wf-btn" x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/>')
        else:
            self.parts.append(f'<rect class="wf-btn2" x="{x}" y="{y}" width="{w}" height="{h}" rx="7"/>')
        self.t(x + w / 2, y + h / 2, label, "wf-btn-t" if primary else "wf-btn2-t", "middle")

    def callout(self, x, y, text):
        self.callouts.append(text)
        n = len(self.callouts)
        self.parts.append(f'<circle class="co" cx="{x}" cy="{y}" r="12"/>')
        self.parts.append(f'<text class="co-t" x="{x}" y="{y + 4.5}" text-anchor="middle">{n}</text>')

    def head(self, eyebrow, h1, y=108):
        self.t(40, y, eyebrow, "wf-s")
        self.t(40, y + 28, h1, "wf-h")


def wf_dashboard() -> Wireframe:
    d = Wireframe("wf-dashboard", 560, "Wireframe: the charity dashboard with its stage tracker",
                  "A charity's dashboard. At the top: a heading saying what to do next, one sentence, and one "
                  "prominent button, here 'Review 4 answers', with smaller buttons and a 'How this works' link "
                  "beside it. Below, five stages in a row, each marked Done, Next or To do in words. Then one card "
                  "per IT supplier, the Plan Check history and a form to add a supplier. A yearly re-check reminder "
                  "is planned.", "firm-footing / c / 1")
    d.head("Riverside Community Food Bank · Dashboard", "4 answers to review")
    d.lines(40, 152, [360])
    d.btn(40, 172, 170, "Review 4 answers")
    d.callout(222, 189, "The next thing to do. It's worked out from your data, and it's the only button that stands out.")
    d.btn(246, 172, 160, "Print board report", primary=False)
    d.t(420, 189, "How this works", "wf-link")
    d.callout(530, 189, "Other things you can do, and a link to the right part of How it works.")
    stages = [("Check your plans", "Done", "wf-done"), ("Add your suppliers", "Done", "wf-done"),
              ("Ask your questions", "Done", "wf-done"), ("Review answers", "Next", "wf-now"),
              ("Share with trustees", "To do", "wf-box")]
    for k, (name, state, cls) in enumerate(stages):
        x = 40 + k * 156
        d.rect(x, 226, 148, 54, cls, rx=8)
        d.t(x + 12, 246, f"{k + 1}  {name}", "wf-t")
        d.t(x + 12, 266, ("✓ " if state == "Done" else "") + state, "wf-s")
    d.callout(822, 253, "Five stages. Each one says Done, Next or To do in words, so it never relies on colour.")
    for k, (name, extra) in enumerate((("Larkspur IT Support", "4 to review"), ("Oakfield Digital Co-op", "2 waiting"))):
        x = 40 + k * 392
        d.rect(x, 300, 380, 118, "wf-card", rx=10)
        d.t(x + 14, 322, name, "wf-h2")
        d.line(x + 14, 338, 200)
        d.rect(x + 14, 354, 350, 7, "wf-box", rx=3)
        d.rect(x + 14, 354, 260 if k == 0 else 150, 7, "wf-btn", rx=3)
        d.t(x + 14, 378, f"12 questions · {extra}", "wf-t")
        d.t(x + 14, 400, "✓ Cyber Essentials on file", "wf-s")
    d.callout(822, 330, "One card per supplier: answers, waiting questions and evidence at a glance. Open one to review its answers.")
    d.t(40, 444, "Plan Check", "wf-h2")
    d.lines(40, 458, [300, 250])
    d.t(432, 444, "Add a supplier", "wf-h2")
    d.rect(432, 456, 180, 26)
    d.btn(622, 452, 150, "Add this supplier", primary=False)
    d.callout(822, 469, "Your past Plan Checks, and a quick way to add the suppliers you use.")
    d.rect(40, 500, 380, 40, planned=True)
    d.t(56, 520, "Yearly re-check: a reminder to check your plans again", "wf-t")
    d.callout(440, 520, "Planned: a yearly reminder to check your plans again and take the report to your board.")
    return d


def wf_plan_upload() -> Wireframe:
    d = Wireframe("wf-plan-upload", 664, "Wireframe: Plan Check, uploading your documents",
                  "The Plan Check page. A heading 'Check your plans', one sentence and a prominent 'Choose your "
                  "documents' button. Below, a card '1. About your charity' summarising the charity's answers "
                  "about itself, with a 'Change these answers' link. Then a form: a yellow box asking you to take "
                  "out names first, a file picker for up to 5 files, an optional box to paste text, a consent tick "
                  "box saying the documents and answers go to Claude to be analysed and are not stored, and a "
                  "'Check my plans' button, with 'Use the sample documents' for the demo food bank. A planned "
                  "alternative is ten short questions for charities without documents.",
                  "firm-footing / c / 1 / plan-check")
    d.head("Riverside Community Food Bank › Plan Check", "Check your plans")
    d.lines(40, 152, [380])
    d.btn(40, 172, 200, "Choose your documents")
    d.t(256, 189, "How this works", "wf-link")
    d.callout(380, 189, "The page opens with one clear step: choose the documents you already have.")
    d.rect(40, 226, 780, 52, "wf-card", rx=10)
    d.t(60, 250, "1. About your charity", "wf-h2")
    d.t(60, 268, "CIO · £100k to £1m · 12 staff, 80 volunteers · health details · own phones", "wf-s")
    d.t(470, 250, "Change these answers", "wf-link")
    d.callout(700, 250, "Your answers about your charity, given once. They make the advice fit a charity your size.")
    o = 64  # everything below moves down to make room for the profile card
    d.rect(40, 226 + o, 780, 300, "wf-card", rx=10)
    d.t(60, 250 + o, "2. Your documents", "wf-h2")
    d.rect(60, 264 + o, 620, 32, "wf-warn")
    d.t(74, 280 + o, "Before you upload: take out the names of clients, volunteers and staff.", "wf-t")
    d.callout(700, 280 + o, "A reminder to take out people's names first. Roles are fine.")
    d.rect(60, 310 + o, 440, 34)
    d.btn(380, 314 + o, 110, "Browse…", primary=False, h=26)
    d.t(74, 327 + o, "Choose up to 5 files", "wf-t")
    d.t(512, 327 + o, "PDF, Word, text or Markdown", "wf-s")
    d.callout(700, 327 + o, "Up to 5 files: PDF, Word, plain text or Markdown. Or paste some text instead.")
    d.rect(60, 356 + o, 620, 44)
    d.t(74, 372 + o, "Or paste some text (optional)", "wf-s")
    d.t(60, 426 + o, "3. Your agreement", "wf-h2")
    d.rect(60, 440 + o, 620, 34, "wf-card")
    d.rect(72, 450 + o, 14, 14, "wf-card", rx=2)
    d.t(96, 457 + o, "I agree these and our answers go to Claude to be analysed. Not stored.", "wf-t")
    d.callout(700, 457 + o, "You must tick this box first. It says where your documents go and what is kept.")
    d.btn(60, 484 + o, 160, "Check my plans")
    d.btn(232, 484 + o, 220, "Use the sample documents", primary=False)
    d.callout(470, 501 + o, "Check my plans sends them for analysis. The demo food bank can try made-up sample documents.")
    d.rect(40, 540 + o, 480, 40, planned=True)
    d.t(56, 560 + o, "No documents? Answer 10 short questions instead", "wf-t")
    d.callout(540, 560 + o, "Planned: a ten-question conversation for charities that don't have written plans.")
    return d


def wf_plan_report() -> Wireframe:
    d = Wireframe("wf-plan-report", 640, "Wireframe: the Plan Check report",
                  "A Plan Check report. A heading with the charity's name, when it was checked, how many documents, "
                  "and the date it will be deleted. A prominent 'Ask your suppliers 5 questions' button, with "
                  "'Print or save as PDF' beside it. Then a short summary; gaps in your plans, most important first, "
                  "each with a priority word, a quote from your documents or 'Not mentioned', and a first step; "
                  "and a list of questions for your suppliers, each with an 'Ask my suppliers' button. A planned "
                  "action plan would turn the gaps into tasks.", "firm-footing / c / 1 / plan-check / 1")
    d.head("Riverside Community Food Bank › Plan Check report", "Riverside: your Plan Check")
    d.t(40, 156, "Checked 5 December 2026 · 3 documents · Deleted on 5 December 2027", "wf-s")
    d.callout(500, 156, "When it was checked, what was read, and when the report will be deleted.")
    d.btn(40, 172, 240, "Ask your suppliers 5 questions")
    d.btn(292, 172, 180, "Print or save as PDF", primary=False)
    d.callout(490, 189, "The next step: send the questions this report raises to your IT suppliers.")
    d.t(40, 236, "Summary", "wf-h2")
    d.lines(40, 250, [700, 620])
    d.t(40, 300, "Gaps in your plans", "wf-h2")
    for k, (prio, cls, title) in enumerate((("✕ High priority", "wf-edge-bad", "Backups have never been tested"),
                                             ("! Medium priority", "wf-edge-warn", "Nobody owns IT on the board"))):
        y = 314 + k * 118
        d.rect(40, y, 760, 106, "wf-card", rx=8)
        d.rect(40, y, 6, 106, cls, rx=2)
        d.t(60, y + 20, title, "wf-h2")
        d.rect(600, y + 8, 180, 24, "wf-bad" if k == 0 else "wf-warn", rx=12)
        d.t(690, y + 20, prio, "wf-t", "middle")
        d.t(60, y + 46, "“We back up to the office laptop every week”" if k == 0 else "Not mentioned in any document", "wf-s")
        d.rect(60, y + 62, 520, 30, "wf-accent")
        d.t(72, y + 77, "First step: ask your supplier when a restore was last tested." if k == 0
            else "First step: agree which trustee looks after IT.", "wf-t")
    d.callout(822, 334, "Gaps, most important first. Each has a priority in words, and a quote from your documents or 'Not mentioned'.")
    d.callout(600, 391, "One first step for each gap, and who can do it.")
    d.t(40, 572, "Questions to ask your IT suppliers", "wf-h2")
    d.t(40, 600, "1. When did you last test restoring our data?", "wf-t")
    d.btn(330, 586, 150, "Ask my suppliers", h=28)
    d.callout(500, 600, "Each question goes to all your suppliers in one click, and joins the shared question bank.")
    d.rect(560, 556, 240, 60, planned=True)
    d.t(576, 586, "Turn the gaps into an action plan", "wf-t")
    d.callout(822, 586, "Planned: an action plan with an owner and a date for each gap, and reminders.")
    return d


def wf_supplier_answer() -> Wireframe:
    d = Wireframe("wf-supplier-answer", 600, "Wireframe: the supplier inbox, answering a question",
                  "A supplier's inbox. A heading '2 questions waiting for you', one sentence and a prominent "
                  "'Answer 2 questions' button. Three stages: Answer waiting questions (Next), Add or renew evidence "
                  "(Done), Publish your profile (Done). Then a question card showing the topic, which charities asked, "
                  "the question and why charities ask it, with no model answer. A box for the answer, a choice to share "
                  "it with every charity or only one, and a 'Send this answer' button. A clarity check that points out "
                  "vague answers is planned.", "firm-footing / s / 1")
    d.head("Larkspur IT Support · Supplier inbox", "2 questions waiting for you")
    d.lines(40, 152, [340])
    d.btn(40, 172, 180, "Answer 2 questions")
    d.t(236, 189, "How this works", "wf-link")
    d.callout(350, 189, "How many questions are waiting, and one button to start answering.")
    for k, (name, state, cls) in enumerate((("Answer waiting questions", "Next", "wf-now"),
                                             ("Add or renew evidence", "✓ Done", "wf-done"),
                                             ("Publish your profile", "✓ Done", "wf-done"))):
        x = 40 + k * 230
        d.rect(x, 222, 220, 50, cls, rx=8)
        d.t(x + 12, 240, f"{k + 1}  {name}", "wf-t")
        d.t(x + 12, 260, state, "wf-s")
    d.callout(722, 247, "Three stages for suppliers, each marked in words.")
    d.rect(40, 292, 760, 290, "wf-card", rx=10)
    d.rect(56, 306, 70, 22, "wf-btn", rx=11)
    d.t(91, 317, "Backups", "wf-btn-t", "middle")
    d.rect(134, 306, 260, 22, "wf-accent", rx=11)
    d.t(146, 317, "Asked by Riverside, Hollybrook", "wf-t")
    d.t(56, 350, "When did you last test restoring our data from backup?", "wf-h2")
    d.t(56, 376, "Why charities ask: a backup only helps if it can be restored.", "wf-s")
    d.callout(822, 350, "Who asked, the question, and why charities ask it. Suppliers never see a model answer.")
    d.rect(56, 394, 470, 74, "wf-card")
    d.t(68, 414, "We tested a full restore on 14 October 2026.", "wf-t")
    d.t(68, 434, "It took 3 hours. We test every quarter.", "wf-t")
    d.callout(544, 431, "Answer with facts a charity can check: dates, tools and who does the work.")
    d.t(56, 500, "Share with", "wf-t")
    d.rect(130, 486, 260, 28)
    d.t(142, 500, "every charity I work with ▾", "wf-t")
    d.callout(410, 500, "Share with every charity you work with, or tailor it for one charity only.")
    d.btn(56, 530, 170, "Send this answer")
    d.t(240, 547, "Every charity you work with sees it.", "wf-s")
    d.rect(578, 394, 210, 74, planned=True)
    d.t(590, 420, "Clarity check:", "wf-t")
    d.t(590, 440, "“This doesn't say who…”", "wf-s")
    d.callout(822, 431, "Planned: a clarity check that points out what a vague answer leaves out, without giving the answer.")
    return d


def wf_charity_review() -> Wireframe:
    d = Wireframe("wf-charity-review", 640, "Wireframe: a charity reviewing a supplier's answer",
                  "A charity's page for one supplier. A heading with the supplier's name, one sentence and a prominent "
                  "'Review 4 answers' button. A row of numbers: answered, to review, waiting, expired evidence and "
                  "concerns. Then an answer card: the question, the supplier's answer, whether it is shared or just "
                  "for you, a link to earlier versions, a 'What to look for' section with why it matters, a good answer "
                  "and a red flag, and three verdict buttons: Looks good, Not sure, Concern. The verdict is private. "
                  "A plain-English reading of the answer is planned.", "firm-footing / c / 1 / s / 1")
    d.head("Riverside Community Food Bank › IT supplier", "Larkspur IT Support")
    d.lines(40, 152, [380])
    d.btn(40, 172, 170, "Review 4 answers")
    d.btn(222, 172, 170, "Ask a new question", primary=False)
    d.callout(410, 189, "The next thing to do with this supplier.")
    for k, (num, lab) in enumerate((("12/12", "answered"), ("4", "to review"), ("0", "waiting"),
                                     ("0", "expired evidence"), ("0", "your concerns"))):
        x = 40 + k * 150
        d.rect(x, 222, 140, 50, "wf-card", rx=8)
        d.t(x + 12, 240, num, "wf-h2")
        d.t(x + 12, 260, lab, "wf-s")
    d.callout(822, 247, "The numbers at a glance, each with a label.")
    d.rect(40, 292, 760, 320, "wf-card", rx=10)
    d.rect(40, 292, 6, 320, "wf-edge-brand", rx=2)
    d.t(60, 318, "When did you last test restoring our data from backup?", "wf-h2")
    d.rect(60, 334, 600, 66, "wf-accent")
    d.t(72, 354, "We tested a full restore on 14 October 2026. It took 3 hours.", "wf-t")
    d.t(72, 384, "Shared answer · 20 October 2026 · see 1 earlier version", "wf-s")
    d.callout(680, 367, "The supplier's answer: shared with every charity, or just for you, with its earlier versions.")
    d.t(60, 426, "▸ What to look for", "wf-h2")
    d.lines(80, 442, [520, 460])
    d.t(80, 482, "Good answer · Red flag", "wf-s")
    d.callout(620, 450, "Why it matters, what a good answer looks like, and what a red flag looks like.")
    d.t(60, 518, "To review: how does this answer look to you?", "wf-t")
    for k, lab in enumerate(("Looks good", "Not sure", "Concern")):
        d.rect(60 + k * 112, 534, 102, 30, "wf-card", rx=15)
        d.t(111 + k * 112, 549, lab, "wf-t", "middle")
    d.callout(408, 549, "Your verdict. It stays private: the supplier and other charities never see it.")
    d.rect(450, 520, 330, 70, planned=True)
    d.t(466, 546, "What does this mean?", "wf-t")
    d.t(466, 568, "A plain reading of the answer", "wf-s")
    d.callout(822, 555, "Planned: a plain-English reading of the answer, saying what it covers, what it leaves out and what to ask next.")
    return d


def wf_board_report() -> Wireframe:
    d = Wireframe("wf-board-report", 600, "Wireframe: the board report",
                  "A one-page board report for trustees. A heading with the charity's name, the date it was made, "
                  "how many suppliers, and 'Confidential to the board'. A prominent 'Print or save as PDF' button. "
                  "A numbered list of actions for the board, most serious first, each starting with 'Act soon' or "
                  "'Worth checking'. A table with one row per supplier showing answers, Cyber Essentials, backup "
                  "restore test and concerns, in words. Then a short section on each supplier. The charity's own "
                  "self check-up and a yearly reminder are planned.", "firm-footing / c / 1 / report")
    d.head("Riverside Community Food Bank › Board report", "Riverside: board report")
    d.t(40, 156, "Generated 5 December 2026 · 3 suppliers · Confidential to the board", "wf-s")
    d.callout(500, 156, "Made for one charity's trustees. It includes your private verdicts, so making it is recorded in the audit log.")
    d.btn(40, 172, 190, "Print or save as PDF")
    d.btn(242, 172, 200, "Back to your dashboard", primary=False)
    d.callout(460, 189, "Prints on one or two sides of A4 for the board papers.")
    d.t(40, 236, "For the board to act on", "wf-h2")
    for k, (lvl, cls, txt) in enumerate((("Act soon:", "bad-t", "ask Copperbeech for a current insurance certificate."),
                                          ("Worth checking:", "warn-t", "Larkspur's Cyber Essentials expires in March."),
                                          ("Worth checking:", "warn-t", "2 questions to Oakfield are still unanswered."))):
        y = 262 + k * 24
        d.t(40, y, f"{k + 1}.", "wf-t")
        d.t(60, y, lvl, cls)
        d.t(60 + (74 if k == 0 else 118), y, txt, "wf-t")
    d.callout(560, 286, "Actions first, most serious first. Each starts with a word, so it still works printed in black and white.")
    d.rect(40, 334, 760, 32, "wf-box", rx=0)
    for x, lab in ((52, "Supplier"), (240, "Answered"), (360, "Cyber Essentials"), (520, "Backup test"), (660, "Concerns")):
        d.t(x, 350, lab, "wf-s")
    for k, (name, a, ce, bt, c) in enumerate((("Larkspur IT Support", "12 of 12", "✓ Valid", "✓ Valid", "—"),
                                               ("Oakfield Digital Co-op", "10 of 12", "✓ Valid", "! None current", "—"),
                                               ("Copperbeech Hosting", "8 of 12", "! None on file", "! None current", "1"))):
        y = 366 + k * 30
        d.rect(40, y, 760, 30, "wf-card", rx=0)
        for x, val in ((52, name), (240, a), (360, ce), (520, bt), (660, c)):
            d.t(x, y + 15, val, "wf-t")
    d.callout(822, 410, "One row per supplier. Every status is a word, not just a colour.")
    d.t(40, 486, "Each supplier", "wf-h2")
    d.lines(40, 500, [360, 300])
    d.rect(420, 478, 170, 50, planned=True)
    d.t(432, 508, "Your self check-up", "wf-t")
    d.rect(610, 478, 170, 50, planned=True)
    d.t(622, 508, "Yearly reminder", "wf-t")
    d.callout(822, 503, "Planned: your charity's own self check-up as part of the report, and a yearly reminder to take it to the board.")
    d.lines(40, 548, [600, 520])
    return d


WIREFRAMES = (wf_dashboard, wf_plan_upload, wf_plan_report, wf_supplier_answer, wf_charity_review, wf_board_report)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for make in (ask_once, invite_first, invite_after, question_flow, evidence_life, audit_trail, file_cleanup, board_report, open_trust, joining_routes):
        d = make()
        (OUT / f"{d.name}.svg").write_text(d.svg(), encoding="utf-8")
        print(f"wrote {d.name}.svg")
    notes = {}
    for make in WIREFRAMES:
        d = make()
        (OUT / f"{d.name}.svg").write_text(d.svg(), encoding="utf-8")
        notes[d.name] = {"title": d.title, "desc": d.desc, "callouts": d.callouts}
        print(f"wrote {d.name}.svg ({len(d.callouts)} callouts)")
    (OUT / "wireframes.json").write_text(json.dumps(notes, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("wrote wireframes.json")


if __name__ == "__main__":
    main()
