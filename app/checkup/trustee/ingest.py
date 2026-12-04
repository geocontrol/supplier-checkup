"""Fetch Charity Commission trustee guidance from the GOV.UK Content API and
split it into citable sections.

    uv run python -m checkup.trustee.ingest            # refresh the snapshot
    uv run python -m checkup.trustee.ingest --dry-run  # fetch and report only

The snapshot (corpus/guidance.json) is committed so the guide works offline.
GOV.UK content is Crown copyright, published under the Open Government
Licence v3.0, which allows reuse with attribution.
"""

import argparse
import json
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

API = "https://www.gov.uk/api/content/"
SITE = "https://www.gov.uk/"
OUT = Path(__file__).resolve().parent / "corpus" / "guidance.json"
LICENCE = "Contains public sector information licensed under the Open Government Licence v3.0."

# key -> GOV.UK path. Keys are short because they appear in citation ids.
SOURCES = {
    "cc3": "government/publications/the-essential-trustee-what-you-need-to-know-what-you-need-to-do-cc3/the-essential-trustee-what-you-need-to-know-what-you-need-to-do",
    "cc3a": "guidance/charity-trustee-whats-involved-cc3a",
    "welcome": "government/publications/charity-trustee-welcome-pack/charity-trustee-welcome-pack",
    "purposes": "guidance/charity-purposes-and-rules",
    "finances": "guidance/managing-charity-finances",
    "conflicts": "guidance/managing-conflicts-of-interest-in-a-charity",
    "decisions": "guidance/making-decisions-at-a-charity",
    "reporting": "guidance/what-to-send-to-the-charity-commission-and-how-to-get-help",
    "safeguarding": "guidance/safeguarding-for-charities-and-trustees",
    "campaigning": "guidance/political-activity-and-campaigning-by-charities",
}


def fetch(path: str, attempts: int = 3) -> dict:
    req = urllib.request.Request(
        API + path, headers={"User-Agent": "charity-hack-day-trustee-guide/0.1", "Accept": "application/json"}
    )
    for i in range(attempts):
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.load(resp)
        except (urllib.error.URLError, TimeoutError) as e:
            client_error = isinstance(e, urllib.error.HTTPError) and e.code < 500
            if client_error or i == attempts - 1:
                raise RuntimeError(f"{path}: {e}") from e
            time.sleep(1.5 * (i + 1))
    raise AssertionError("unreachable")


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


class SectionSplitter(HTMLParser):
    """Turn a GOV.UK body into sections at each h2/h3, keeping heading anchors.

    Text is kept as light markdown (paragraphs, "- " list items, **h4**) so it
    reads well both in the guide and in a model prompt.
    """

    BLOCKS = {"p", "li", "h4", "h5", "td", "th", "dt", "dd"}
    SKIP = {"script", "style", "nav"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.sections = [{"level": 1, "heading": "Introduction", "anchor": "", "lines": []}]
        self.heading_buf = None  # collecting an h2/h3
        self.block_buf = None  # collecting a paragraph-like block
        self.block_tag = None
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self.skip_depth += 1
            return
        if tag in ("h2", "h3"):
            self._flush_block()
            self.heading_buf = {"level": int(tag[1]), "anchor": dict(attrs).get("id") or "", "text": []}
        elif tag in self.BLOCKS and self.heading_buf is None:
            self._flush_block()
            self.block_buf, self.block_tag = [], tag
        elif tag == "br" and self.block_buf is not None:
            self.block_buf.append(" ")

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self.skip_depth = max(0, self.skip_depth - 1)
            return
        if tag in ("h2", "h3") and self.heading_buf is not None:
            text = clean(" ".join(self.heading_buf["text"]))
            if text:
                self.sections.append({
                    "level": self.heading_buf["level"],
                    "heading": text,
                    "anchor": self.heading_buf["anchor"] or slugify(text),
                    "lines": [],
                })
            self.heading_buf = None
        elif tag == self.block_tag:
            self._flush_block()

    def handle_data(self, data):
        if self.skip_depth:
            return
        if self.heading_buf is not None:
            self.heading_buf["text"].append(data)
        elif self.block_buf is not None:
            self.block_buf.append(data)
        elif data.strip():  # loose text outside any block
            self.sections[-1]["lines"].append(clean(data))

    def _flush_block(self):
        if self.block_buf is None:
            return
        text = clean("".join(self.block_buf))
        if text:
            prefix = {"li": "- ", "h4": "**", "h5": "**"}.get(self.block_tag, "")
            suffix = "**" if self.block_tag in ("h4", "h5") else ""
            self.sections[-1]["lines"].append(f"{prefix}{text}{suffix}")
        self.block_buf, self.block_tag = None, None

    def close(self):
        super().close()
        self._flush_block()


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def split_document(key: str, doc: dict) -> list[dict]:
    body = doc.get("details", {}).get("body", "")
    if not body:
        raise RuntimeError(f"{key}: no body in API response")
    parser = SectionSplitter()
    parser.feed(body)
    parser.close()

    base_url = SITE + doc["base_path"].lstrip("/")
    out, parent, seen = [], None, set()
    for s in parser.sections:
        if s["level"] == 2:
            parent = s["heading"]
        text = "\n".join(s["lines"]).strip()
        if not text:
            continue  # headings with no own text (e.g. a heading directly above an h3)
        anchor = s["anchor"]
        sid = f"{key}#{anchor}" if anchor else f"{key}#intro"
        n = 2
        while sid in seen:  # GOV.UK occasionally repeats an anchor
            sid = f"{key}#{anchor or 'intro'}-{n}"
            n += 1
        seen.add(sid)
        under = parent if s["level"] == 3 else None
        out.append({
            "id": sid,
            "source": key,
            "heading": s["heading"],
            "parent": under,
            # headings like "Action" only make sense with their parent
            "title": f"{under} › {s['heading']}" if under else s["heading"],
            "level": s["level"],
            "url": f"{base_url}#{anchor}" if anchor else base_url,
            "text": text,
            "words": len(text.split()),
        })
    return out


def ingest() -> dict:
    sources, sections, errors = [], [], []
    for key, path in SOURCES.items():
        try:
            doc = fetch(path)
            secs = split_document(key, doc)
        except Exception as e:  # report every failure, then stop
            errors.append(str(e))
            continue
        sources.append({
            "key": key,
            "title": doc.get("title"),
            "url": SITE + doc["base_path"].lstrip("/"),
            "document_type": doc.get("document_type"),
            "public_updated_at": doc.get("public_updated_at"),
            "sections": len(secs),
            "words": sum(s["words"] for s in secs),
        })
        sections.extend(secs)
    if errors:
        raise RuntimeError("Failed to fetch:\n  " + "\n  ".join(errors))
    return {
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "licence": LICENCE,
        "jurisdiction": "England and Wales",
        "sources": sources,
        "sections": sections,
    }


def report(corpus: dict) -> None:
    print(f"{'source':<13}{'updated':<12}{'sections':>9}{'words':>8}  title")
    for s in corpus["sources"]:
        print(f"{s['key']:<13}{(s['public_updated_at'] or '')[:10]:<12}{s['sections']:>9}{s['words']:>8}  {s['title']}")
    total = sum(s["words"] for s in corpus["sources"])
    print(f"{len(corpus['sections'])} sections, {total} words (~{int(total * 1.35)} tokens)")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="fetch and report without writing")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)

    try:
        corpus = ingest()
    except RuntimeError as e:
        print(e, file=sys.stderr)
        print("Snapshot left unchanged.", file=sys.stderr)
        return 1
    report(corpus)
    if not args.dry_run:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.out.with_suffix(".tmp")
        tmp.write_text(json.dumps(corpus, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        tmp.replace(args.out)  # never leave a half-written snapshot
        print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
