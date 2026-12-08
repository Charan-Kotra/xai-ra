"""Helpers shared by the pipeline scripts."""

import json
import re
from pathlib import Path


def load_json(path):
    return json.loads(Path(path).read_text())


def save_json(path, data):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=1, ensure_ascii=False))


def paper_excerpt(sentences: list[dict], max_words: int = 2200) -> str:
    """The opening of the paper (abstract and introduction) plus its last sentences
    (discussion and conclusion), trimmed to roughly max_words."""
    texts = [s["text"] for s in sentences]
    head, tail, words = [], [], 0
    for t in texts:
        if words > max_words * 0.7:
            break
        head.append(t)
        words += len(t.split())
    for t in reversed(texts[len(head) :]):
        if words > max_words:
            break
        tail.insert(0, t)
        words += len(t.split())
    return " ".join(head) + ("\n...\n" + " ".join(tail) if tail else "")


def extract_json_array(text: str):
    """Pull the first JSON array out of a model reply."""
    match = re.search(r"\[.*\]", text, re.S)
    if not match:
        raise ValueError(f"No JSON array in model output:\n{text[:500]}")
    return json.loads(match.group(0))
