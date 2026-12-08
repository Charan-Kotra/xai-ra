"""Step 2 (GPU cluster): draft the summary claims for each paper and seed known errors.

The open LLM writes short factual claims about each paper, then rewrites a few of them into
plausible but wrong versions. The seeded errors are the study's ground truth: we know which
claims are wrong, so we can measure whether participants catch them.

The output is a DRAFT. Before the study, read every claim against the paper and fix it:
a claim labeled "correct" must really be correct, and each "error" must really be wrong
but still believable. Edit the files in claims/ by hand.

Usage (on the cluster, inside a GPU job):
    python pipeline/draft_claims.py --sentences pipeline/out --out claims
"""

import argparse
import random
from pathlib import Path

from common import extract_json_array, load_json, paper_excerpt, save_json

CLAIMS_PROMPT = """You are summarizing a research paper for other researchers.
Read the excerpt and write exactly {n} short factual claims about the paper.
Rules:
- Each claim is ONE sentence of 12 to 28 words.
- Each claim must be directly supported by a specific sentence in the excerpt.
- Cover different parts: the problem, the method, the study design, and the results.
- Prefer concrete details (numbers, conditions, findings) over vague statements.
Return ONLY a JSON array of strings.

Excerpt:
{excerpt}"""

ERROR_PROMPT = """Rewrite the claim below so that it becomes FALSE according to the paper,
but still sounds plausible to a reader who has not checked the paper.
Use this kind of error: {error_type}.
Keep the same length and style. Return ONLY a JSON array containing one string.

Claim: {claim}"""

ERROR_TYPES = {
    "number": "change a number, percentage, or sample size to a wrong value",
    "direction": "reverse the direction of a finding (increase vs. decrease, helped vs. hurt)",
    "overgeneralization": "make the claim much broader or more certain than the paper says",
    "attribution": "swap which condition, method, or group the finding applies to",
}


def chat(pipe, prompt: str, max_new_tokens: int = 900) -> str:
    messages = [{"role": "user", "content": prompt}]
    out = pipe(messages, max_new_tokens=max_new_tokens, do_sample=False)
    return out[0]["generated_text"][-1]["content"]


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default="pipeline/config.json")
    parser.add_argument("--sentences", default="pipeline/out")
    parser.add_argument("--out", default="claims")
    parser.add_argument("--seed", type=int, default=518)
    args = parser.parse_args()

    import torch
    from transformers import pipeline

    config = load_json(args.config)
    rng = random.Random(args.seed)
    pipe = pipeline("text-generation", model=config["models"]["llm"], torch_dtype=torch.bfloat16, device_map="auto")

    for paper in config["papers"]:
        src = Path(args.sentences) / f"{paper['id']}.sentences.json"
        if not src.exists():
            print(f"[skip] {src} missing; run extract_sentences.py first")
            continue
        practice = paper["role"] == "practice"
        n = config["summary"]["practice_claims" if practice else "claims_per_paper"]
        k = config["summary"]["practice_seeded_errors" if practice else "seeded_errors_per_paper"]

        excerpt = paper_excerpt(load_json(src)["sentences"])
        claims = extract_json_array(chat(pipe, CLAIMS_PROMPT.format(n=n, excerpt=excerpt)))[:n]

        error_slots = set(rng.sample(range(len(claims)), k))
        types = list(ERROR_TYPES)
        rng.shuffle(types)
        records = []
        for i, text in enumerate(claims):
            record = {
                "id": f"{paper['id']}_c{i + 1}",
                "text": text,
                "label": "correct",
                "error_type": None,
                "original_text": None,
            }
            if i in error_slots:
                etype = types[len([r for r in records if r["label"] == "error"]) % len(types)]
                wrong = extract_json_array(
                    chat(pipe, ERROR_PROMPT.format(error_type=ERROR_TYPES[etype], claim=text), 200)
                )[0]
                record.update(text=wrong, label="error", error_type=etype, original_text=text)
            records.append(record)

        save_json(
            Path(args.out) / f"{paper['id']}.claims.json", {"paper": paper["id"], "reviewed": False, "claims": records}
        )
        print(f"[ok] {paper['id']}: {len(records)} claims, {k} seeded errors -> review before the study")


if __name__ == "__main__":
    main()
