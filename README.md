# XAI-RA: Explainable AI Research Assistant

**Visual grounding and evidence-aware risk mapping for verifying LLM-written research summaries**

Kotra Lakshmi Venkata Siva Charan · CSE 518 Foundations of Human-Computer Interaction · Stony Brook University

## The problem

LLMs summarize papers in seconds, but their claims can be wrong, and checking a claim means leaving the
summary, finding the source, opening the PDF and hunting for the passage. That gap between reading a claim and
knowing whether it is true is Norman's **gulf of evaluation**. Recent work shows that making provenance visible can
lower trust without changing reliance (PaperTrail, CHI 2026), and that raw token probabilities are a weak
uncertainty signal (Vasconcelos et al.). XAI-RA asks whether an interface can change *what people actually verify*.

## The system

| Feature | What it does | How it is built |
|---|---|---|
| PDF-anchored provenance | "Show in paper" jumps to the exact passage and outlines it | PyMuPDF word boxes → sentence bounding boxes; PDF.js overlay |
| Evidence-aware risk map | Each claim is labeled **Check this** or **Likely supported** | Risk = 0.7 × (1 − NLI support) + 0.3 × (1 − LLM confidence) |
| Skepticism slider | The user sets how many claims get flagged | Flag a claim when risk ≥ 1 − skepticism |

Source support comes from an NLI model scoring the claim against retrieved sentences; LLM confidence is the
geometric mean of the claim's token probabilities when an open LLM re-reads it after the paper excerpt.

## Research questions and hypotheses

- **RQ1** Does XAI-RA help people catch wrong claims without rejecting correct ones (appropriate reliance)?
- **RQ2** Does it make verification faster?
- **RQ3** Do people spend their checks on the claims that are actually wrong, and what does trusting the triage cost?

Compared with sentence citations (A): **H1** C has higher sensitivity d′; **H2** C has lower time per claim, as the
KLM predicts; **H3** in C, a larger share of checks lands on wrong claims, with few wrong claims accepted unflagged.

## Study design

- **Independent variable:** interface, 3 levels: A sentence citations, B PDF provenance, C XAI-RA (B + risk map + slider)
- **Design:** within-subjects, pilot with 6–9 participants. Condition order counterbalanced with a 3 × 3 **Latin square**
- **Task:** mark 8 AI-written claims per paper as Correct or Incorrect. 3 claims per paper are **seeded errors** (ground truth)
- **Controls:** one practice round; a different paper in each condition so knowledge doesn't carry over; claim order
  randomized per participant; every condition points to the *same* evidence sentence, so only the presentation differs
- **Dependent variables, all from interaction logs:** hit rate, false-alarm rate and d′ (signal detection theory);
  seconds per claim (together: the speed–accuracy trade-off); check allocation (share of evidence opens on wrong claims);
  cost of triage (wrong claims accepted while labeled "Likely supported"); PDF scrolls and find uses per claim;
  observed time vs. the KLM prediction. Plus three short trust items, each participant's own account of how they chose
  what to check, and a preference ranking

## How CSE 518 concepts shape the design

| Course topic | Where it shows up in XAI-RA |
|---|---|
| Human information processing (Model Human Processor) | Checking a claim the old way means holding it in **working memory** while searching the PDF, and working memory decays in seconds. XAI-RA keeps the claim and its evidence on screen together, offloading working memory. |
| Human performance modeling (**KLM**) | `analysis/klm.py` predicts time per claim for each interface from K, P, B, H and M operators, then compares the predictions with observed times. |
| Gestalt laws | **Similarity:** one color per risk category. **Common region:** each claim's text, label and buttons share one card. **Figure-ground:** the blue outline lifts the evidence off the page. |
| Interface design principles (Norman) | **Gulf of evaluation:** the core problem. **Signifiers:** "Show in paper" and the risk labels. **Feedback:** the jump-and-outline and the "x of 8 decided" counter. **Mapping:** slider right = more skeptical = more flags. **Constraints:** "Finish task" stays disabled until every claim is decided. |
| Evaluation (experiment design) | IV/DVs, within-subjects design, Latin-square counterbalancing, practice round, controlled confounds, pilot study |
| Usability testing and heuristic evaluation | Behavioral measures from logs instead of generic questionnaires; a heuristic evaluation with Nielsen's heuristics before the study (`study/PROTOCOL.md`) |

## Project layout

```
papers/      the paper PDFs (not committed; see Step 1)
pipeline/    PDF sentence boxes, claim drafting, risk scoring, bundling for the app
cluster/     SLURM jobs and setup scripts for the university GPU cluster
claims/      the claims for each paper, reviewed by hand (ground truth)
app/         the study web app (plain HTML/JS + PDF.js, no build step)
results/     one JSON file per participant (not committed)
analysis/    klm.py and analyze.py
study/       session protocol and heuristic evaluation sheet
tests/       simulated data for checking the analysis (never report these numbers)
```

## Running it

### Step 1: Get the papers (Mac)

```bash
cd ~/Projects/xai-ra
bash papers/download_papers.sh
```

### Step 2: Python environment on the Mac

```bash
cd ~/Projects/xai-ra
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 3: Try the app with the test materials

```bash
cd ~/Projects/xai-ra/app
python3 -m http.server 8000
```
Open http://localhost:8000. A red line on the setup screen means test materials are loaded. Stop the server with Ctrl+C.

### Step 4: Generate the real study materials on the cluster

Copy the project to the cluster (from the Mac):
```bash
cd ~/Projects
rsync -av --exclude .venv --exclude .git xai-ra lkotra@submit.ai.stonybrook.edu:~/
```
Then on the cluster:
```bash
ssh lkotra@submit.ai.stonybrook.edu
cd ~/xai-ra
mkdir -p logs
bash cluster/setup_env.sh          # once
bash cluster/download_models.sh    # once
sbatch cluster/draft_claims.slurm
squeue -u lkotra                   # wait until the job disappears
cat logs/xaira-draft-*.out
```

### Step 5: Review the claims (the ground truth)

Copy the drafts back to the Mac:
```bash
rsync -av lkotra@submit.ai.stonybrook.edu:~/xai-ra/claims/ ~/Projects/xai-ra/claims/
rsync -av lkotra@submit.ai.stonybrook.edu:~/xai-ra/pipeline/out/ ~/Projects/xai-ra/pipeline/out/
```
Open each `claims/*.claims.json` next to its paper and check every claim:
- `"label": "correct"` claims must be **exactly** supported by the paper. Fix or replace any that aren't.
- `"label": "error"` claims must be **wrong but believable**. `original_text` shows what the claim was before the error was seeded.
- Each paper needs 8 claims with 3 errors; the practice paper needs 4 claims with 1 error.
- When a file is done, change `"reviewed": false` to `"reviewed": true`.

Copy the reviewed claims back and score them:
```bash
rsync -av ~/Projects/xai-ra/claims/ lkotra@submit.ai.stonybrook.edu:~/xai-ra/claims/
ssh lkotra@submit.ai.stonybrook.edu "cd ~/xai-ra && sbatch cluster/score_claims.slurm"
```
When the job finishes, the log lists each claim's risk, with `*` marking the seeded errors. Copy the scores back and build the app's materials:
```bash
rsync -av lkotra@submit.ai.stonybrook.edu:~/xai-ra/pipeline/out/ ~/Projects/xai-ra/pipeline/out/
cd ~/Projects/xai-ra
source .venv/bin/activate
python pipeline/build_materials.py
```

### Step 6: Run sessions

Follow `study/PROTOCOL.md`. Each session downloads `Pxx_results.json`; move it into `results/`.

### Step 7: Analyze

```bash
cd ~/Projects/xai-ra
source .venv/bin/activate
python analysis/klm.py --json analysis/output/klm.json
python analysis/analyze.py
```
This writes `analysis/output/summary.md`, `qualitative.md`, `per_block.csv`, `fig_main.png` and `fig_speed_accuracy.png`.

## Data and privacy

Results files hold no names, only a participant number. `results/` and the paper PDFs are excluded from git.

## References

- Card, Moran and Newell (1983). *The Psychology of Human-Computer Interaction.*
- Norman (2013). *The Design of Everyday Things.*
- Martin (2008). *Doing Psychology Experiments*, 7th ed.
- Martin-Boyle et al. (2026). PaperTrail: A Claim-Evidence Interface for Grounding Provenance in LLM-based Scholarly Q&A. CHI '26.
- Vasconcelos et al. (2023). Generation Probabilities Are Not Enough: Uncertainty Highlighting in AI Code Completions. arXiv:2302.07248.
- Villavicencio, Pan and Wang (2026). Not All Uncertainty Is Equal. arXiv:2605.28571 (preprint).
- Kim et al. (2024). "I'm Not Sure, But…": Examining the Impact of Large Language Models' Uncertainty Expression on User Reliance and Trust. FAccT '24.
- Buçinca, Malaya and Gajos (2021). To Trust or to Think: Cognitive Forcing Functions Can Reduce Overreliance on AI in AI-assisted Decision-making. CSCW.
- Fok and Weld (2023). In Search of Verifiability: Explanations Rarely Enable Complementary Performance in AI-Advised Decision Making. arXiv:2305.07722.
- Schemmer et al. (2023). Appropriate Reliance on AI Advice: Conceptualization and the Effect of Explanations. IUI '23.
- Magesh et al. (2025). Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools. Journal of Empirical Legal Studies.
- Fitts (1954) and Card, English and Burr (1978), for the speed–accuracy framing of performance.
