"""Keystroke-Level Model (KLM) predictions of the time to verify one claim in each interface.

The KLM (Card, Moran and Newell, 1983) predicts expert, error-free task time by summing
primitive operators. We use it to predict how much each interface shortens the
verification loop, then compare the predictions with the times observed in the study.

Operators (Card, Moran and Newell; Kieras, 2001):
  K  keystroke                              0.28 s (average typist, ~40 wpm)
  P  point with the mouse                   1.10 s
  B  mouse button press or release          0.10 s   (a click is BB = 0.20 s)
  H  move hand between mouse and keyboard   0.40 s
  M  mental preparation                     1.35 s
Extension (our assumption, not a KLM primitive):
  READ(w)  reading w words at 250 words per minute = w / 4.17 s

Usage:
    python analysis/klm.py
    python analysis/klm.py --flagged-fraction 0.375 --json analysis/output/klm.json
"""

import argparse
import json
from pathlib import Path

OPERATORS = {"K": 0.28, "P": 1.10, "B": 0.10, "H": 0.40, "M": 1.35}
WPM = 250

# Typical lengths in our materials (words). Change these to match your final claims.
CLAIM_WORDS = 20
EVIDENCE_WORDS = 25
CONTEXT_WORDS = 40  # surrounding text read to confirm the passage in context
SEARCH_QUERY_KEYS = 12  # characters typed into Ctrl+F to find a passage
SCAN_MISSES = 2  # extra "Enter" presses to step through wrong search hits


def read(words):
    return ("READ", words / (WPM / 60))


def ops(*seq):
    out = []
    for item in seq:
        if isinstance(item, tuple):
            out.append(item)
        else:
            for ch in item.split():
                out.append((ch, OPERATORS[ch]))
    return out


def total(sequence):
    return sum(t for _, t in sequence)


def describe(sequence):
    parts = []
    for name, t in sequence:
        parts.append(f"READ({t:.1f}s)" if name == "READ" else name)
    return " ".join(parts)


DECIDE = ops(read(CLAIM_WORDS), "M", "P B B")  # read claim, decide, click a button
OPEN_EVIDENCE = ops("M", "P B B")  # decide to check, click the chip

MODELS = {
    "A1 quote only": DECIDE + OPEN_EVIDENCE + ops(read(EVIDENCE_WORDS), "M"),
    "A2 quote + find in PDF": DECIDE
    + OPEN_EVIDENCE
    + ops(
        read(EVIDENCE_WORDS),
        "M",
        "H",
        "K K",  # Cmd+F
        "K " * SEARCH_QUERY_KEYS,
        "K",
        "K " * SCAN_MISSES,  # type query, Enter, skip wrong hits
        "H",
        read(CONTEXT_WORDS),
        "M",
    ),
    "B PDF provenance": DECIDE + OPEN_EVIDENCE + ops(read(EVIDENCE_WORDS + CONTEXT_WORDS), "M"),
    "C checked claim": DECIDE
    + OPEN_EVIDENCE
    + ops("M", read(EVIDENCE_WORDS + CONTEXT_WORDS), "M"),  # + M to read the risk label
    "C skipped claim": ops("M") + DECIDE,  # reads the label, trusts it
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--claims", type=int, default=8, help="claims per task")
    parser.add_argument(
        "--flagged-fraction",
        type=float,
        default=3 / 8,
        help="share of claims flagged 'Check this' in condition C (default 3 of 8)",
    )
    parser.add_argument("--json", help="also write the predictions to this JSON file")
    args = parser.parse_args()

    print("Predicted time to handle ONE claim (expert, error-free)\n")
    rows = {}
    for name, seq in MODELS.items():
        rows[name] = total(seq)
        print(f"  {name:<24} {rows[name]:5.1f} s   {describe(seq)}")

    f = args.flagged_fraction
    per_task = {
        "A (quote only, every claim)": args.claims * rows["A1 quote only"],
        "A (find every claim in PDF)": args.claims * rows["A2 quote + find in PDF"],
        "B (check every claim)": args.claims * rows["B PDF provenance"],
        "C (check flagged only)": args.claims * (f * rows["C checked claim"] + (1 - f) * rows["C skipped claim"]),
        "C (check every claim)": args.claims * rows["C checked claim"],
    }
    print(f"\nPredicted time per task of {args.claims} claims (C assumes {f:.0%} flagged)\n")
    for name, t in per_task.items():
        print(f"  {name:<30} {t:6.1f} s")
    print("\nThe KLM gives a lower bound for skilled users; compare it with observed times in analyze.py.")

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(
            json.dumps(
                {
                    "per_claim_s": rows,
                    "per_task_s": per_task,
                    "assumptions": {
                        "claim_words": CLAIM_WORDS,
                        "evidence_words": EVIDENCE_WORDS,
                        "context_words": CONTEXT_WORDS,
                        "wpm": WPM,
                        "flagged_fraction": f,
                    },
                },
                indent=1,
            )
        )


if __name__ == "__main__":
    main()
