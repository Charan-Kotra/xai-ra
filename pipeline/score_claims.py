"""Step 3 (GPU cluster): link every claim to its evidence and compute its risk score.

For each claim:
  1. Retrieval: find the top-k most similar sentences in the paper (embedding search).
  2. Source support: an NLI model gives P(entailment) and P(contradiction) of the claim
     given each candidate sentence. The best-supporting sentence becomes the evidence.
  3. Generation confidence: the LLM re-reads the claim after the paper excerpt
     ("teacher forcing"), and we take the geometric mean of its token probabilities,
     i.e. exp(mean log-probability).
  4. Risk = w_support * (1 - support) + w_logprob * (1 - confidence_normalized).

Prior work found raw token probabilities a weak signal on their own (Vasconcelos et al.),
which is why source support carries most of the weight.

All three interface conditions use the SAME evidence sentence, so the only thing that
differs between conditions is how the evidence and risk are presented.

Usage:
    python pipeline/score_claims.py --backend hf        # on the cluster, real models
    python pipeline/score_claims.py --backend lexical   # anywhere, no models (testing only)
"""

import argparse
import math
import re
from collections import Counter
from pathlib import Path

from common import load_json, paper_excerpt, save_json

TOKEN = re.compile(r"[a-z0-9]+")
STOPWORDS = set(
    "a an the of and or to in on for with by from as is are was were be been that this "
    "these those it its at we our their they than which who whom into can may".split()
)


def tokens(text):
    return [t for t in TOKEN.findall(text.lower()) if t not in STOPWORDS]


# ---------------------------------------------------------------- lexical backend (testing)
class LexicalScorer:
    """No downloads needed. Only for checking that the pipeline and app work end to end."""

    def __init__(self, sentences):
        self.sentences = sentences
        self.docs = [Counter(tokens(s["text"])) for s in sentences]
        df = Counter(t for d in self.docs for t in d)
        n = len(self.docs)
        self.idf = {t: math.log((n + 1) / (c + 1)) + 1 for t, c in df.items()}

    def _vec(self, counts):
        return {t: c * self.idf.get(t, 1.0) for t, c in counts.items()}

    def retrieve(self, claim, k):
        q = self._vec(Counter(tokens(claim)))
        qn = math.sqrt(sum(v * v for v in q.values())) or 1
        scores = []
        for i, d in enumerate(self.docs):
            dv = self._vec(d)
            dn = math.sqrt(sum(v * v for v in dv.values())) or 1
            scores.append((sum(q[t] * dv.get(t, 0) for t in q) / (qn * dn), i))
        return [i for _, i in sorted(scores, reverse=True)[:k]]

    def nli(self, premise, claim):
        c, p = set(tokens(claim)), set(tokens(premise))
        recall = len(c & p) / max(len(c), 1)
        return {"entailment": recall, "contradiction": 0.0}

    def confidence(self, excerpt, claim):
        return None


# ---------------------------------------------------------------- Hugging Face backend
class HFScorer:
    def __init__(self, sentences, models, excerpt):
        import torch
        from sentence_transformers import CrossEncoder, SentenceTransformer
        from transformers import AutoModelForCausalLM, AutoTokenizer

        self.torch = torch
        self.sentences = sentences
        self.excerpt = excerpt
        device = "cuda" if torch.cuda.is_available() else "cpu"
        self.embedder = SentenceTransformer(models["embedder"], device=device)
        self.sent_emb = self.embedder.encode(
            [s["text"] for s in sentences], normalize_embeddings=True, convert_to_tensor=True
        )
        self.nli_model = CrossEncoder(models["nli"], device=device)
        # Label order for cross-encoder/nli-deberta-v3-*: contradiction, entailment, neutral
        self.nli_labels = ["contradiction", "entailment", "neutral"]
        self.tok = AutoTokenizer.from_pretrained(models["llm"])
        self.llm = AutoModelForCausalLM.from_pretrained(models["llm"], torch_dtype=torch.bfloat16, device_map="auto")
        self.llm.eval()

    def retrieve(self, claim, k):
        q = self.embedder.encode([claim], normalize_embeddings=True, convert_to_tensor=True)
        sims = (self.sent_emb @ q.T).squeeze(-1)
        return sims.topk(min(k, len(self.sentences))).indices.tolist()

    def nli(self, premise, claim):
        logits = self.nli_model.predict([(premise, claim)], apply_softmax=True)[0]
        return {label: float(p) for label, p in zip(self.nli_labels, logits)}

    def confidence(self, excerpt, claim):
        """exp(mean log P(token)) of the claim, given the paper excerpt as context."""
        torch = self.torch
        messages = [
            {"role": "user", "content": f"Paper excerpt:\n{excerpt}\n\nState one factual claim from this paper."}
        ]
        prompt = self.tok.apply_chat_template(messages, tokenize=False, add_generation_prompt=True)
        prompt_ids = self.tok(prompt, return_tensors="pt", add_special_tokens=False).input_ids
        claim_ids = self.tok(claim, return_tensors="pt", add_special_tokens=False).input_ids
        ids = torch.cat([prompt_ids, claim_ids], dim=1).to(self.llm.device)
        with torch.no_grad():
            logits = self.llm(ids).logits[0, :-1].float()
        logprobs = torch.log_softmax(logits, dim=-1)
        targets = ids[0, 1:]
        start = prompt_ids.shape[1] - 1
        token_lp = logprobs[start:, :].gather(1, targets[start:].unsqueeze(1)).squeeze(1)
        return float(torch.exp(token_lp.mean()))


def _norm(text):
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def find_quoted_sentence(sentences, quote):
    """Index of the sentence that contains the start of a claim's source quotation, or None."""
    if not quote:
        return None
    full = _norm(re.split(r"\.\.\.|\u2026|\(", quote)[0])
    if len(full) < 15:
        return None
    for length in (90, 45):  # a longer key first, so a phrase repeated elsewhere in the paper does not win
        key = full[:length]
        for i, sent in enumerate(sentences):
            if key in _norm(sent["text"]):
                return i
        # The quotation may cross a sentence boundary: try each pair of neighbouring sentences.
        for i in range(len(sentences) - 1):
            if key in _norm(sentences[i]["text"] + " " + sentences[i + 1]["text"]):
                return i
    return None


def score_paper(paper, sentences_doc, claims_doc, backend, cfg):
    sentences = sentences_doc["sentences"]
    excerpt = paper_excerpt(sentences)
    scorer = HFScorer(sentences, cfg["models"], excerpt) if backend == "hf" else LexicalScorer(sentences)
    k = cfg["risk"]["evidence_top_k"]

    scored = []
    for claim in claims_doc["claims"]:
        quoted = find_quoted_sentence(sentences, claim.get("source_quote"))
        if quoted is not None:
            # The researcher's verified quotation fixes where the evidence is; the model only judges support.
            best_idx = quoted
            best_nli = scorer.nli(sentences[best_idx]["text"], claim["text"])
            support = best_nli["entailment"]
        else:
            candidates = []
            for idx in scorer.retrieve(claim["text"], k):
                nli = scorer.nli(sentences[idx]["text"], claim["text"])
                candidates.append((nli["entailment"], idx, nli))
            support, best_idx, best_nli = max(candidates, key=lambda c: c[0])
        scored.append(
            {
                **claim,
                "evidence_sentence": sentences[best_idx]["id"],
                "support": round(support, 4),
                "contradiction": round(best_nli["contradiction"], 4),
                "confidence": scorer.confidence(excerpt, claim["text"]),
            }
        )

    # Normalize confidence within the paper so the two signals share a 0-1 range.
    confs = [c["confidence"] for c in scored if c["confidence"] is not None]
    lo, hi = (min(confs), max(confs)) if confs else (0, 1)
    ws, wl = cfg["risk"]["weight_support"], cfg["risk"]["weight_logprob"]
    for c in scored:
        if c["confidence"] is None:
            conf_norm, weight_s, weight_l = 0.5, 1.0, 0.0
        else:
            conf_norm = (c["confidence"] - lo) / (hi - lo) if hi > lo else 0.5
            weight_s, weight_l = ws, wl
        c["confidence_normalized"] = round(conf_norm, 4)
        c["risk"] = round(weight_s * (1 - c["support"]) + weight_l * (1 - conf_norm), 4)
    return scored


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default="pipeline/config.json")
    parser.add_argument("--sentences", default="pipeline/out")
    parser.add_argument("--claims", default="claims")
    parser.add_argument("--out", default="pipeline/out")
    parser.add_argument("--backend", choices=["hf", "lexical"], default="hf")
    args = parser.parse_args()

    cfg = load_json(args.config)
    for paper in cfg["papers"]:
        sent_path = Path(args.sentences) / f"{paper['id']}.sentences.json"
        claim_path = Path(args.claims) / f"{paper['id']}.claims.json"
        if not (sent_path.exists() and claim_path.exists()):
            print(f"[skip] {paper['id']}: need {sent_path} and {claim_path}")
            continue
        claims_doc = load_json(claim_path)
        if not claims_doc.get("reviewed"):
            print(f'[warn] {paper["id"]}: claims not marked reviewed yet (set "reviewed": true after checking)')
        scored = score_paper(paper, load_json(sent_path), claims_doc, args.backend, cfg)
        save_json(
            Path(args.out) / f"{paper['id']}.scored.json",
            {"paper": paper["id"], "backend": args.backend, "claims": scored},
        )
        print(
            f"[ok] {paper['id']}: "
            + ", ".join(
                f"{c['id'].split('_')[-1]}={c['risk']:.2f}{'*' if c['label'] == 'error' else ''}" for c in scored
            )
        )
    print("(* = seeded error; a useful risk signal ranks these high)")


if __name__ == "__main__":
    main()
