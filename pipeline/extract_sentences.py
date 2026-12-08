"""Step 1: split each paper PDF into sentences and record where each sentence sits on the page.

Each sentence gets the page number and one bounding box per text line it covers, in PDF
points (origin at the top-left of the page). The study app draws these boxes over the PDF
so a claim can point at the exact region of the source.

Usage:
    python pipeline/extract_sentences.py --papers papers --out pipeline/out
"""

import argparse
import json
import re
from pathlib import Path

import pymupdf as fitz

ABBREVIATIONS = {
    "e.g.",
    "i.e.",
    "et",
    "al.",
    "fig.",
    "figs.",
    "eq.",
    "eqs.",
    "vs.",
    "cf.",
    "etc.",
    "sec.",
    "no.",
    "dr.",
    "mr.",
    "ms.",
    "approx.",
    "resp.",
    "pp.",
    "vol.",
    "tab.",
}
SENTENCE_END = re.compile(r"[.!?][\"'”’)]*$")
REFERENCE_HEADINGS = {"references", "bibliography", "acknowledgments", "acknowledgements"}
MIN_WORDS = 6


def is_sentence_end(word: str, next_word: str | None) -> bool:
    if not SENTENCE_END.search(word):
        return False
    if word.lower() in ABBREVIATIONS:
        return False
    if re.fullmatch(r"[A-Z]\.", word):  # initials such as "S."
        return False
    if next_word is None:
        return True
    return bool(re.match(r"[\"'“‘(]?[A-Z0-9]", next_word))


def read_words(doc: fitz.Document) -> list[dict]:
    """Return every word in reading order, stopping at the reference list."""
    words = []
    for page_index, page in enumerate(doc):
        for x0, y0, x1, y1, text, block, line, _ in page.get_text("words", sort=False):
            if text.strip().lower().strip(":.") in REFERENCE_HEADINGS and len(words) > 200:
                return words
            words.append(
                {
                    "text": text,
                    "page": page_index,
                    "block": block,
                    "line": line,
                    "rect": [x0, y0, x1, y1],
                }
            )
    return words


def join_hyphenated(words: list[dict]) -> list[dict]:
    """Merge 'inter-' + 'face' split across a line break, keeping both boxes."""
    merged = []
    for word in words:
        prev = merged[-1] if merged else None
        if (
            prev
            and prev["text"].endswith("-")
            and len(prev["text"]) > 2
            and (prev["line"], prev["block"]) != (word["line"], word["block"])
            and word["text"][:1].islower()
        ):
            prev["text"] = prev["text"][:-1] + word["text"]
            prev.setdefault("extra_rects", []).append((word["page"], word["block"], word["line"], word["rect"]))
            continue
        merged.append(dict(word))
    return merged


def line_boxes(sentence_words: list[dict]) -> list[dict]:
    """One box per (page, block, line): the union of that line's word boxes."""
    groups: dict[tuple, list[float]] = {}
    order: list[tuple] = []

    def add(key, rect):
        if key not in groups:
            groups[key] = list(rect)
            order.append(key)
        else:
            g = groups[key]
            g[0], g[1] = min(g[0], rect[0]), min(g[1], rect[1])
            g[2], g[3] = max(g[2], rect[2]), max(g[3], rect[3])

    for w in sentence_words:
        add((w["page"], w["block"], w["line"]), w["rect"])
        for page, block, line, rect in w.get("extra_rects", []):
            add((page, block, line), rect)
    return [{"page": k[0], "rect": [round(v, 2) for v in groups[k]]} for k in order]


def extract(pdf_path: Path) -> dict:
    doc = fitz.open(pdf_path)
    pages = [{"width": p.rect.width, "height": p.rect.height} for p in doc]
    words = join_hyphenated(read_words(doc))

    sentences, current = [], []
    for i, word in enumerate(words):
        current.append(word)
        next_text = words[i + 1]["text"] if i + 1 < len(words) else None
        if is_sentence_end(word["text"], next_text) or next_text is None:
            text = " ".join(w["text"] for w in current)
            if len(current) >= MIN_WORDS:
                boxes = line_boxes(current)
                sentences.append(
                    {
                        "id": f"s{len(sentences)}",
                        "text": text,
                        "page": boxes[0]["page"],
                        "boxes": boxes,
                    }
                )
            current = []
    return {"file": pdf_path.name, "pages": pages, "sentences": sentences}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--papers", default="papers", help="folder holding the paper PDFs")
    parser.add_argument("--config", default="pipeline/config.json")
    parser.add_argument("--out", default="pipeline/out")
    args = parser.parse_args()

    config = json.loads(Path(args.config).read_text())
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    for paper in config["papers"]:
        pdf = Path(args.papers) / paper["file"]
        if not pdf.exists():
            print(f"[skip] {pdf} not found")
            continue
        result = extract(pdf)
        result["id"] = paper["id"]
        (out_dir / f"{paper['id']}.sentences.json").write_text(json.dumps(result, indent=1, ensure_ascii=False))
        print(f"[ok] {paper['id']}: {len(result['pages'])} pages, {len(result['sentences'])} sentences")


if __name__ == "__main__":
    main()
