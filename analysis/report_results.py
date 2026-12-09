"""Write the results sections of the report from real data.

Reads the analysis output (run analyze.py first) and the study materials, and writes
LaTeX that report/main.tex includes:

  report/generated/system_results.tex   how well the risk score separates seeded errors (ROC AUC)
  report/generated/study_results.tex    pilot user study: table, tests, figure, triage cost
  report/figures/speed_accuracy.pdf     copied from the analysis output, when there is data

When there is no participant data, or the materials were scored with the lexical test backend,
the files say so plainly instead of showing numbers. Nothing here invents a value.

Usage:
    python analysis/klm.py --json analysis/output/klm.json
    python analysis/analyze.py
    python analysis/report_results.py
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from analyze import CONDITIONS, risk_auc, test_dv  # noqa: E402

ROWS = [
    ("d_prime", "Sensitivity $d'$", 2),
    ("hit_rate", "Errors caught (hit rate)", 2),
    ("false_alarm_rate", "Correct claims rejected", 2),
    ("sec_per_claim", "Seconds per claim", 1),
    ("check_precision", "Share of checks on wrong claims", 2),
    ("opens_per_claim", "Evidence opens per claim", 2),
    ("trust_summary", "Trust in AI claims (1--7)", 1),
]


def cell(series, digits):
    s = series.dropna()
    if s.empty:
        return "--"
    if len(s) == 1:
        return f"{s.mean():.{digits}f}"
    return f"{s.mean():.{digits}f} ({s.std():.{digits}f})"


def pval(p):
    return "$p<.001$" if p < 0.001 else f"$p={p:.3f}$".replace("0.", ".")


def pending(path, what):
    path.write_text(
        "\\begin{quote}\\itshape\n"
        f"Pending: {what} These results will be added when the data exist; "
        "no values are reported here until then.\n\\end{quote}\n"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--analysis", default="analysis/output")
    parser.add_argument("--materials", default="app/data/materials.json")
    parser.add_argument("--report", default="report")
    args = parser.parse_args()

    gen = Path(args.report) / "generated"
    gen.mkdir(parents=True, exist_ok=True)
    figs = Path(args.report) / "figures"
    figs.mkdir(parents=True, exist_ok=True)

    # ---------------------------------------------------------------- system-level: risk signal
    materials = json.loads(Path(args.materials).read_text())
    backends = {p.get("scoring_backend") for p in materials["papers"]}
    sys_tex = gen / "system_results.tex"
    if backends != {"hf"}:
        pending(
            sys_tex,
            "the risk scores for the study papers have not yet been computed with the "
            "NLI and LLM models (the current materials use the lexical test scorer).",
        )
    else:
        auc = risk_auc(materials)
        lines = [
            "The risk score ranks each paper's seeded errors against its correct claims with "
            "the following ROC AUC (0.5 is chance, 1.0 is perfect separation): "
            + "; ".join(f"{k.replace('paper', 'paper~')}: {v:.2f}" for k, v in auc.items())
            + f". Mean AUC across the three task papers is {np.mean(list(auc.values())):.2f}."
        ]
        flagged = []
        for p in materials["papers"]:
            if p["role"] != "task":
                continue
            errs = [c for c in p["claims"] if c["label"] == "error"]
            flagged.append(sum(c["risk"] >= 0.5 for c in errs) / len(errs))
        lines.append(
            f" At the default skepticism setting (risk $\\geq 0.5$), {100 * np.mean(flagged):.0f}\\% of seeded "
            "errors are flagged ``Check this''; the remainder are the errors a participant "
            "who trusts the triage would miss."
        )
        sys_tex.write_text("".join(lines) + "\n")

    # ---------------------------------------------------------------- pilot study
    study_tex = gen / "study_results.tex"
    per_block = Path(args.analysis) / "per_block.csv"
    abstract_tex = gen / "abstract_results.tex"
    if not per_block.exists():
        study_tex.write_text("")  # no participant data yet: the report presents the study as planned work
        abstract_tex.write_text(
            "A within-subjects user study comparing XAI-RA with sentence citations and PDF highlighting is designed, "
            "instrumented and ready to run.\n"
        )
        print(f"wrote {study_tex} (no participant data: study presented as planned)")
        return
    df = pd.read_csv(per_block)
    n = df["participant"].nunique()
    real = backends == {"hf"}

    out = [
        "\\subsection{User study}\n",
        f"\\paragraph{{Participants.}} {n} participant{'s' if n != 1 else ''} completed all three conditions "
        "(orders "
        + ", ".join(f"{o}$\\times${c}" for o, c in df.groupby("order")["participant"].nunique().items())
        + "). ",
    ]
    if not real:
        out.append(
            "\\textbf{Note: these sessions used materials scored by the lexical test scorer, "
            "not the NLI and LLM models, so condition C's labels are not the full system.} "
        )
    if n < 6:
        out.append("With this few participants the results are descriptive only. ")
    out.append("\n\n")

    out.append(
        "\\begin{table*}[t]\\centering\\small\n\\caption{Pilot results by condition, mean (SD). "
        "A = sentence citations, B = PDF provenance, C = XAI-RA. Friedman test across conditions.}\n"
        "\\label{tab:results}\n\\begin{tabular}{@{}lcccc@{}}\\toprule\n"
        "Measure & A & B & C & Friedman \\\\\\midrule\n"
    )
    tests = {}
    for dv, label, d in ROWS:
        if dv not in df:
            continue
        t = test_dv(df, dv)
        tests[dv] = t
        fr = f"$\\chi^2={t['chi2']:.2f}$, {pval(t['p'])}" if "p" in t else "--"
        out.append(
            f"{label} & "
            + " & ".join(cell(df.loc[df["condition"] == c, dv], d) for c in CONDITIONS)
            + f" & {fr} \\\\\n"
        )
    out.append("\\bottomrule\\end{tabular}\n\\end{table*}\n\n")

    m = df.groupby("condition").mean(numeric_only=True)

    def get(dv, c, d=2):
        v = m.loc[c, dv] if c in m.index and dv in m else np.nan
        return "--" if pd.isna(v) else f"{v:.{d}f}"

    out.append(
        "\\paragraph{Accuracy and speed.} "
        f"Mean sensitivity $d'$ was {get('d_prime', 'A')} with citations (A), {get('d_prime', 'B')} with PDF "
        f"provenance (B) and {get('d_prime', 'C')} with XAI-RA (C). Participants spent "
        f"{get('sec_per_claim', 'A', 1)}, {get('sec_per_claim', 'B', 1)} and {get('sec_per_claim', 'C', 1)} seconds "
        "per claim respectively. "
    )
    sig = [dv for dv, t in tests.items() if t.get("p", 1) < 0.05]
    out.append(
        (
            "Differences across conditions were significant for "
            + ", ".join(dict((r[0], r[1][0].lower() + r[1][1:]) for r in ROWS)[s] for s in sig)
            + ". "
        )
        if sig
        else "No difference across conditions reached significance at $\\alpha=.05$, as expected at this sample size. "
    )
    out.append("Figure~\\ref{fig:speedacc} shows each participant's speed--accuracy position per condition.\n\n")

    if "unflagged_errors" in df:
        c = df[df["condition"] == "C"]
        total, missed = int(c["unflagged_errors"].sum()), int(c["unflagged_errors_missed"].sum())
        out.append(
            "\\paragraph{Check allocation and the cost of triage.} "
            f"In C, {100 * c['share_opens_on_flagged'].mean():.0f}\\% of evidence opens went to flagged claims, "
            f"and the share of checks spent on claims that were actually wrong was "
            f"{get('check_precision', 'C')} (A: {get('check_precision', 'A')}, B: {get('check_precision', 'B')}). "
            f"Across all C sessions, {total} seeded error{'s were' if total != 1 else ' was'} unflagged when decided; "
            f"participants accepted {missed} of {total} as correct. "
            f"Participants moved the skepticism slider {c['slider_moves'].mean():.1f} times per task on average.\n\n"
        )

    klm_path = Path(args.analysis) / "klm.json"
    if klm_path.exists():
        klm = json.loads(klm_path.read_text())["per_claim_s"]
        out.append(
            "\\paragraph{Model versus behaviour.} Observed time per claim compared with the KLM prediction: "
            f"A {get('sec_per_claim', 'A', 1)}\\,s observed vs.\\ {klm['A1 quote only']:.1f}--"
            f"{klm['A2 quote + find in PDF']:.1f}\\,s predicted; B {get('sec_per_claim', 'B', 1)}\\,s vs.\\ "
            f"{klm['B PDF provenance']:.1f}\\,s; C {get('sec_per_claim', 'C', 1)}\\,s vs.\\ "
            f"{klm['C skipped claim']:.1f}--{klm['C checked claim']:.1f}\\,s.\n\n"
        )

    fig_src = Path(args.analysis) / "fig_speed_accuracy.png"
    if fig_src.exists():
        shutil.copy(fig_src, figs / "speed_accuracy.png")
        out.append(
            "\\begin{figure}[t]\\centering\n\\includegraphics[width=\\columnwidth]{figures/speed_accuracy.png}\n"
            "\\caption{Speed--accuracy trade-off. Small points: one participant in one condition; "
            "large points: condition means.}\\label{fig:speedacc}\n\\end{figure}\n"
        )

    qual = Path(args.analysis) / "qualitative.md"
    if qual.exists():
        out.append(
            "\\paragraph{Participants' strategies.} Participants' own accounts of how they chose which "
            "claims to check are listed in the repository (\\texttt{analysis/output/qualitative.md}).\n"
        )

    study_tex.write_text("".join(out))
    m2 = df.groupby("condition")[["d_prime", "sec_per_claim"]].mean()
    abstract_tex.write_text(
        f"In a within-subjects pilot study (N={n}) comparing XAI-RA with sentence citations and PDF highlighting, "
        f"mean sensitivity $d'$ was {m2.loc['A', 'd_prime']:.2f}, {m2.loc['B', 'd_prime']:.2f} "
        f"and {m2.loc['C', 'd_prime']:.2f} "
        f"and time per claim {m2.loc['A', 'sec_per_claim']:.0f}, {m2.loc['B', 'sec_per_claim']:.0f} and "
        f"{m2.loc['C', 'sec_per_claim']:.0f}\\,s for citations, PDF highlighting and XAI-RA.\n"
    )
    print(f"wrote {sys_tex} and {study_tex} ({n} participants)")


if __name__ == "__main__":
    main()
