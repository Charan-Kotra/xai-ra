"""Generate SIMULATED participant files to check that analyze.py runs.
The numbers are random and mean nothing. Never use them in the report.

Usage:
    python tests/simulate_results.py --n 9 --out tests/simulated_results
    python analysis/analyze.py --results tests/simulated_results --out tests/simulated_output
"""

import argparse
import json
import random
from pathlib import Path

LATIN_SQUARE = [["A", "B", "C"], ["B", "C", "A"], ["C", "A", "B"]]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=9)
    parser.add_argument("--materials", default="app/data/materials.json")
    parser.add_argument("--out", default="tests/simulated_results")
    args = parser.parse_args()
    materials = json.loads(Path(args.materials).read_text())
    tasks = [p for p in materials["papers"] if p["role"] == "task"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    rng = random.Random(1)
    for pid in range(1, args.n + 1):
        order = LATIN_SQUARE[(pid - 1) % 3]
        blocks = []
        for i, cond in enumerate(order):
            paper = tasks[i]
            decisions, events, t = {}, [], 0
            catch = {"A": 0.5, "B": 0.6, "C": 0.7}[cond]
            for c in paper["claims"]:
                flagged = c["risk"] >= 0.5
                check = cond != "C" or flagged or rng.random() < 0.4
                t += rng.randint(8000, 30000) if check else rng.randint(3000, 9000)
                if check:
                    events += [{"t": t - 2500, "type": "scroll"}] * rng.randint(0, 4 if cond == "A" else 1)
                    events.append(
                        {
                            "t": t - 2000,
                            "type": "evidence_open",
                            "claim": c["id"],
                            **({"flagged": flagged} if cond == "C" else {}),
                        }
                    )
                wrong = c["label"] == "error"
                says_incorrect = (rng.random() < catch) if wrong else (rng.random() < 0.1)
                decisions[c["id"]] = {
                    "decision": "incorrect" if says_incorrect else "correct",
                    "firstAt": t,
                    "lastAt": t,
                    "changes": 0,
                    **({"flaggedAtDecision": flagged, "skepticismAtDecision": 50} if cond == "C" else {}),
                }
            blocks.append(
                {
                    "condition": cond,
                    "paper": paper["id"],
                    "practice": False,
                    "number": i + 1,
                    "startedAt": "",
                    "endedAt": "x",
                    "durationMs": t,
                    "claimOrder": [c["id"] for c in paper["claims"]],
                    "decisions": decisions,
                    "events": events,
                    "skepticismEnd": 50 if cond == "C" else None,
                    "questionnaire": {
                        "trust": {
                            "trust_summary": rng.randint(3, 6),
                            "knew_what_to_check": rng.randint(3, 7),
                            "confident_decisions": rng.randint(3, 6),
                        },
                        "strategy": "simulated",
                    },
                }
            )
        ranks = rng.sample([1, 2, 3], 3)
        session = {
            "participant": pid,
            "order": order,
            "blocks": blocks,
            "final": {"ranking": dict(zip(order, ranks)), "why": "simulated", "how": "simulated", "other": ""},
        }
        (out / f"P{pid:02d}_results.json").write_text(json.dumps(session))
    print(f"wrote {args.n} SIMULATED files to {out}")


if __name__ == "__main__":
    main()
