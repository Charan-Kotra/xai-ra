"""Step 4: bundle papers, claims, evidence boxes and risk scores into the file the study app reads,
and copy the PDFs next to the app.

Usage:
    python pipeline/build_materials.py
"""

import argparse
import shutil
from pathlib import Path

from common import load_json, save_json


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="pipeline/config.json")
    parser.add_argument("--work", default="pipeline/out")
    parser.add_argument("--papers", default="papers")
    parser.add_argument("--app", default="app")
    args = parser.parse_args()

    cfg = load_json(args.config)
    bundle = {"papers": [], "risk_weights": cfg["risk"]}
    for paper in cfg["papers"]:
        sent_path = Path(args.work) / f"{paper['id']}.sentences.json"
        scored_path = Path(args.work) / f"{paper['id']}.scored.json"
        if not (sent_path.exists() and scored_path.exists()):
            raise SystemExit(f"Missing {sent_path} or {scored_path}; run the earlier steps first.")
        sentences = {s["id"]: s for s in load_json(sent_path)["sentences"]}
        scored = load_json(scored_path)
        claims = []
        for c in scored["claims"]:
            ev = sentences[c["evidence_sentence"]]
            claims.append(
                {
                    "id": c["id"],
                    "text": c["text"],
                    "label": c["label"],
                    "error_type": c["error_type"],
                    "risk": c["risk"],
                    "support": c["support"],
                    "confidence_normalized": c["confidence_normalized"],
                    "evidence": {"text": ev["text"], "page": ev["page"], "boxes": ev["boxes"]},
                }
            )
        bundle["papers"].append(
            {
                "id": paper["id"],
                "title": paper["title"],
                "authors": paper["authors"],
                "role": paper["role"],
                "pdf": f"papers/{paper['file']}",
                "pages": load_json(sent_path)["pages"],
                "claims": claims,
                "scoring_backend": scored["backend"],
            }
        )
        Path(args.app, "papers").mkdir(parents=True, exist_ok=True)
        shutil.copy(Path(args.papers) / paper["file"], Path(args.app, "papers", paper["file"]))

    save_json(Path(args.app, "data", "materials.json"), bundle)
    print(f"[ok] wrote {args.app}/data/materials.json with {len(bundle['papers'])} papers")


if __name__ == "__main__":
    main()
