<div align="center">

# XAI-RA

### Explainable AI Research Assistant

**Evidence-aware risk triage and PDF-anchored provenance for verifying LLM-written research summaries**

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)
![JavaScript](https://img.shields.io/badge/JavaScript-vanilla-F7DF1E?logo=javascript&logoColor=black)
![PDF.js](https://img.shields.io/badge/PDF.js-4.10-E44D26)
![PyMuPDF](https://img.shields.io/badge/PyMuPDF-1.24-0A7BBB)
![No build step](https://img.shields.io/badge/app-no%20build%20step-2EA44F)
![Lint: ruff](https://img.shields.io/badge/lint-ruff-D7FF64)
![License: MIT](https://img.shields.io/badge/license-MIT-blue)
![Course](https://img.shields.io/badge/CSE%20518-HCI%20%C2%B7%20Stony%20Brook-990000)

[**Report (PDF)**](report/XAI-RA-research-report.pdf) ·
[**Demo video (3 min)**](docs/demo.mp4) ·
[**Slides**](docs/slides.pptx) ·
[**Study protocol**](study/PROTOCOL.md)

<img src="docs/images/demo-xai-ra.gif" alt="XAI-RA: risk labels, skepticism slider and Show in paper" width="900">

</div>

---

## The problem

LLMs summarize a research paper in seconds, but some of the claims they write are wrong, and checking a claim is slow:
you hold it in your head, leave the summary, open the PDF, search for the passage and compare. In Norman's terms that
is a wide **gulf of evaluation**. Showing sources alone doesn't fix it: in PaperTrail (CHI 2026), evidence links
lowered people's trust in the LLM but did not change how much they relied on it.

## What XAI-RA does

<table>
<tr>
<td width="33%" valign="top">

### 📍 Show in paper
One click scrolls the original PDF to the evidence sentence and outlines its exact lines, so the claim and its
evidence are on screen together.

</td>
<td width="33%" valign="top">

### 🚦 Risk labels
Every claim is labeled **Check this** or **Likely supported**, computed mainly from whether the paper supports it,
not from the model's own confidence.

</td>
<td width="33%" valign="top">

### 🎚️ Skepticism slider
The reader decides how many claims get flagged. Slide right to be more skeptical and flag more claims.

</td>
</tr>
</table>

<div align="center">
<img src="docs/images/demo-show-in-paper.gif" alt="Show in paper jumps to and outlines the evidence passage" width="820">
<br><sub><i>Show in paper</i> jumps to the passage and outlines it. Here the claim says “significantly”; the paper says the difference was not significant.</sub>
</div>

## Three interfaces, one study

The study app compares three conditions in a within-subjects design. Every condition points to the same evidence
sentence for a claim; only how it is shown changes.

| | Condition | What the participant sees |
|:-:|---|---|
| **A** | Sentence citations | A **Source** button shows the quoted sentence; the full PDF is available but unmarked |
| **B** | PDF provenance | **Show in paper** jumps to the evidence in the PDF and outlines its lines |
| **C** | **XAI-RA** | B + risk labels + skepticism slider (a claim is flagged when risk ≥ 1 − skepticism/100) |

Condition order follows a 3 × 3 Latin square chosen from the participant number (1 → ABC, 2 → BCA, 3 → CAB). Each
condition uses a different paper, and claim order is shuffled per participant.

## How it works

```mermaid
flowchart LR
    A[Paper PDF] --> B[Sentence extraction<br/>PyMuPDF line boxes]
    B --> C[Claims + seeded errors<br/>+ source quotations]
    C --> D[Evidence sentence]
    D --> E[Lexical scorer<br/>risk = 1 − word overlap]
    D -.-> F[NLI + LLM scorer<br/>DeBERTa-v3 · Qwen2.5-7B<br/>implemented, not run]
    E --> G[Risk + evidence boxes]
    F -.-> G
    G --> H[Study app · PDF.js<br/>conditions A, B, C]
    H --> I[Interaction logs → analysis]
    style E fill:#fdebd9,stroke:#b8590f
    style G fill:#fdebd9,stroke:#b8590f
    style H fill:#fdebd9,stroke:#b8590f
    style F stroke-dasharray: 5 5
```

All scoring runs **offline, before the study**, so every participant would see the same claims, evidence and labels.
The NLI + LLM scorer computes risk = 0.7(1 − s) + 0.3(1 − c), where *s* is entailment support and *c* is model
confidence. It is set up to run on a GPU cluster but was not run for the reported results, which all come from the
model-free lexical scorer.

## Results so far (model-based, no participants yet)

> **No participant study has been run yet.** The numbers below are a Keystroke-Level Model (KLM) prediction and a
> simulation on the real study materials. They show what triage *could* save and what it *could* miss, not that people
> perform better with XAI-RA.

**Predicted time (KLM, expert, error-free).** Show in paper removes the search step. XAI-RA's time saving comes only
from skipping claims, not from faster checking.

| Condition and strategy | Per claim | Per 8-claim task |
|---|:-:|:-:|
| A · read quoted sentence only | 17.4 s | 140 s |
| A · find each passage in the PDF | 34.0 s | 272 s |
| B · check every claim | 27.1 s | 216 s |
| C · check every claim | 28.4 s | 227 s |
| **C · check 3 flagged, skip 5** | – | **129 s** |

**Simulated triage.** A simulated reader checks the *k* highest-risk claims of each paper (24 claims, 9 seeded
errors), assuming every checked error is found.

| Checking the top 3 claims per paper | Errors caught |
|---|:-:|
| Perfect ranking | 9 of 9 |
| Random checking (expected) | 38% |
| **XAI-RA lexical scorer** | **7 of 9 (78%)** |

At the default threshold the lexical scorer flags 2.3 claims per task, which include 5 of the 9 errors. Its ROC AUC is
0.87, 1.00 and 0.60 on the three papers (mean 0.82; bootstrap 95% interval 0.64–1.00). It catches wrong numbers and
over-generalizations but misses errors that reuse the source's own words, such as swapped attributions.

<div align="center">
<img src="report/figures/triage.png" alt="Seeded errors caught versus predicted time" width="520">
<img src="report/figures/klm.png" alt="KLM-predicted time per task" width="420">
</div>

**Known limitation.** Each claim's evidence is the quotation it was written from, so the simulation does not test
whether the system can find evidence on its own; with independently retrieved evidence the ranking could be worse.
See Section 8 of the [report](report/XAI-RA-research-report.pdf).

## Quick start

Requires Python 3.10+ and a browser.

```bash
git clone https://github.com/Charan-Kotra/xai-ra.git
cd xai-ra
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
bash papers/download_papers.sh                     # the four study papers from arXiv

python pipeline/extract_sentences.py               # PDF → sentences with line boxes
python pipeline/score_claims.py --backend lexical  # model-free risk scores
python pipeline/build_materials.py                 # → app/data/materials.json

cd app && python3 -m http.server 8000              # open http://localhost:8000
```

Enter a participant number and press **Start**. With lexical-scorer materials the setup screen shows a notice that the
scores do not come from the NLI and LLM models.

### Reproduce every number in the report

```bash
python analysis/klm.py --json analysis/output/klm.json   # KLM predictions
python analysis/klm_figure.py                            # KLM figure
python analysis/simulate_triage.py                       # triage simulation, bootstrap, error types
python report/build_research_report.py                   # report PDF (pip install playwright && playwright install chromium)
```

### Score with the real models (GPU cluster)

```bash
bash cluster/setup_env.sh && bash cluster/download_models.sh   # first time only, on the login node
sbatch cluster/score_claims.slurm                              # sentence extraction + NLI + LLM scoring
python pipeline/build_materials.py                             # after copying pipeline/out/ back
```

## The user study

The protocol is implemented end to end in the app and the analysis scripts; see [`study/PROTOCOL.md`](study/PROTOCOL.md).

- **Participants:** 6–9 (two or three full Latin squares), about 35–40 minutes each
- **Task:** mark each of eight claims per paper Correct or Incorrect; three are seeded errors
- **Logged:** claim selection, evidence opens, decisions (with label and slider value), slider moves, PDF scrolls,
  copy and find shortcuts, all timestamped; one anonymous JSON file per participant
- **After each task:** three 7-point trust items and how the participant chose what to check; at the end, a ranking

| Measure | What it captures |
|---|---|
| Hit rate · false-alarm rate · d′ | Seeded errors caught vs. correct claims rejected |
| Seconds per claim | Speed, read against accuracy |
| Check allocation | Share of evidence opens spent on claims that are actually wrong |
| Cost of triage | Seeded errors accepted while labeled “Likely supported” |
| KLM vs. observed | Observed time per claim against the prediction |

Analysis: Friedman tests (Kendall's *W*), then Wilcoxon signed-rank tests with Holm correction, treated as exploratory.

<details>
<summary><b>Repository structure</b></summary>

```
xai-ra/
├── app/                    Study app: plain HTML/CSS/JS, no build step
│   ├── index.html, style.css
│   ├── app.js                  three interfaces, Latin square, logging, questionnaires, export
│   ├── data/materials.json     generated by the pipeline (not committed)
│   └── vendor/                 PDF.js 4.10 (Apache-2.0)
├── pipeline/               Papers + claims → the app's materials
│   ├── config.json             papers, model names, risk weights
│   ├── extract_sentences.py    PDF → sentences with page bounding boxes
│   ├── score_claims.py         evidence location, lexical or NLI + LLM risk scoring
│   ├── build_materials.py      bundles everything into app/data/materials.json
│   ├── draft_claims.py         optional LLM claim drafting (not used for the study materials)
│   └── common.py               shared helpers
├── claims/                 Hand-written claims: label, error type, correct version, source quotation
├── papers/                 download_papers.sh (PDFs are not committed)
├── analysis/
│   ├── klm.py, klm_figure.py   Keystroke-Level Model predictions and figure
│   ├── simulate_triage.py      errors caught vs. time for perfect, lexical and random rankings
│   ├── analyze.py              d′, hit/false-alarm rates, time, check allocation, triage cost, tests
│   └── report_results.py       writes results from real participant files only
├── cluster/                SLURM jobs for the NLI + LLM scorer on a GPU cluster
├── report/                 Research report (HTML → PDF) and a LaTeX version
├── study/PROTOCOL.md       Session script and participant numbering
├── docs/                   Demo video, narration script, slides, README images
├── tests/                  Simulated sessions for checking the analysis code only
└── pyproject.toml          Project metadata and lint settings (ruff)
```

</details>

<details>
<summary><b>Checking the code</b></summary>

```bash
pip install ruff
ruff format --check . && ruff check .
python tests/simulate_results.py --n 6        # simulated sessions, for testing the analysis only
python analysis/analyze.py --results tests/simulated_results --out tests/simulated_output
```

</details>

## Built with

**Study app:** HTML, CSS, vanilla JavaScript, PDF.js 4.10 ·
**Pipeline:** Python, PyMuPDF; optional Hugging Face Transformers with `cross-encoder/nli-deberta-v3-base`,
`Qwen/Qwen2.5-7B-Instruct` and `BAAI/bge-small-en-v1.5` ·
**Analysis:** NumPy, pandas, SciPy, Matplotlib

## Design grounding

The interface applies course models of human information processing and interaction design: the **gulf of
evaluation** and Norman's **signifiers, feedback, mapping and constraints**; the **Model Human Processor**'s limited
working memory; **Gestalt** similarity and common region; and the **Keystroke-Level Model** for time predictions.
Related work: PaperTrail (CHI 2026), Vasconcelos et al. (TOCHI), Kim et al. (FAccT 2024), Villavicencio et al.
(FAccT 2026), Buçinca et al. (CSCW 2021), Fok and Weld (2023), Schemmer et al. (IUI 2023). Full references are in
the [report](report/XAI-RA-research-report.pdf).

## Citation

```bibtex
@misc{kotra2026xaira,
  author = {Kotra, Lakshmi Venkata Siva Charan},
  title  = {{XAI-RA}: Evidence-Aware Risk Triage and PDF-Anchored Provenance for Verifying LLM-Written Research Summaries},
  year   = {2026},
  note   = {CSE 518 course project, Stony Brook University},
  url    = {https://github.com/Charan-Kotra/xai-ra}
}
```

## License

MIT, see [LICENSE](LICENSE). PDF.js in `app/vendor/` is Apache-2.0.

<div align="center">
<sub>CSE 518 · Foundations of Human-Computer Interaction · Stony Brook University · Fall 2026</sub>
</div>
