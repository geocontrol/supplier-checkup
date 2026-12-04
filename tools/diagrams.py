"""Draw the Supplier Check-Up explainer diagrams as standalone SVG files.

Standard library only. Writes checkup/static/diagrams/*.svg.

Each file carries its own <style>, with the app's CSS variables and light-mode
fallbacks. Opened on its own (GitHub, slides) it uses the fallbacks. Inlined in
/how-it-works it follows the app's light and dark colours.

Solid boxes are steps the demo does today. Dashed boxes tagged PLANNED are the
designed-but-not-built invite and account steps.

Re-run after editing:  python3 -I tools/diagrams.py
"""

from html import escape
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "checkup" / "static" / "diagrams"

STYLE = """
.dg{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;font-size:14px}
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
.dg .tag-t{fill:var(--warn,#8a5a00);font-size:10.5px;font-weight:700;letter-spacing:.06em}
.dg .ok-t{fill:var(--ok,#1e7a46);font-weight:600}
.dg .warn-t{fill:var(--warn,#8a5a00);font-weight:600}
.dg .bad-t{fill:var(--bad,#a3271f);font-weight:600}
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
        self.parts.append(f'<text class="tag-t" x="{x - 34}" y="{y + 4}" text-anchor="middle">PLANNED</text>')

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
                "Without Check-Up, three charities each ask one supplier the same twelve questions: 36 separate "
                "conversations. With Check-Up, the supplier answers the twelve questions once and every connected "
                "charity sees the same answers and evidence.")
    d.text(230, 34, "Without Check-Up", "t-head")
    d.text(720, 34, "With Check-Up", "t-head")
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
                "Riverside adds Larkspur IT. Check-Up looks for Larkspur and doesn't find it, so it sends one invite "
                "email with a single-use link that expires in 14 days. Riverside sees that the invite is waiting. "
                "Larkspur opens the link, confirms its email and sets a password and a 2-step check, which creates its "
                "account. Larkspur uploads evidence and answers each question once. Check-Up saves these as baseline "
                "answers, and Riverside sees them with the good-answer and red-flag guide.")
    d.lanes(["Charity (Riverside)", "Supplier Check-Up", "IT supplier (Larkspur)"])
    lane_box(d, 0, 0, "Adds Larkspur IT as a supplier\n(name + contact email)")
    d.arrow((295, 100), (378, 100))
    d.diamond(480, 100, 200, 84, "Is Larkspur already\non Check-Up?", planned=True)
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
                "Hollybrook adds Larkspur IT. Check-Up finds Larkspur already has an account, matched on company "
                "number or a verified email domain. It connects Hollybrook to Larkspur without a new invite or account. "
                "Hollybrook sees Larkspur's existing answers and evidence straight away, and Larkspur is told Hollybrook "
                "has connected. Only questions with no answer yet go to Larkspur's inbox, and Larkspur answers them once "
                "for every charity.")
    d.lanes(["Charity (Hollybrook)", "Supplier Check-Up", "IT supplier (Larkspur)"])
    lane_box(d, 0, 0, "Adds Larkspur IT as a supplier")
    d.arrow((295, 100), (378, 100))
    d.diamond(480, 100, 200, 84, "Is Larkspur already\non Check-Up?", planned=True)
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
    d = Diagram("joining-routes", 960, 330, "Ways to join Supplier Check-Up",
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


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for make in (ask_once, invite_first, invite_after, question_flow, evidence_life, audit_trail, file_cleanup, board_report, open_trust, joining_routes):
        d = make()
        (OUT / f"{d.name}.svg").write_text(d.svg(), encoding="utf-8")
        print(f"wrote {d.name}.svg")


if __name__ == "__main__":
    main()
