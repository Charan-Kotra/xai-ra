"""Model-based simulation of verification strategies on the real study materials.

No participants are involved. For every task paper, a simulated reader checks the k claims the risk score ranks
highest (k = 0..8) and accepts the rest unchecked. We assume a checked claim's error is always found (an upper
bound on human verification) and an unchecked error is always missed. Time per task comes from the KLM
(analysis/klm.py): a checked claim in XAI-RA costs the "C checked claim" time, an unchecked one the "C skipped
claim" time. Three rankings are compared:

  system   the risk scores in app/data/materials.json (whichever scorer produced them)
  oracle   a perfect ranking: every seeded error above every correct claim (best possible triage)
  random   no information: the expected result of checking k claims at random

Outputs:
  analysis/output/triage.json            curves and summary numbers
  report/figures/triage.pdf (.png)       errors caught vs. predicted time
  report/generated/simulation_results.tex

Usage:
    python analysis/klm.py --json analysis/output/klm.json
    python analysis/simulate_triage.py
"""

import argparse
import json
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK, MUTED, GRID = "#1F2430", "#6B7280", "#E5E7EB"
COLORS = {"oracle": "#2A5DB0", "system": "#C8590F", "random": "#A3AAB8"}
LABELS = {"oracle": "Perfect risk ranking", "system": "Prototype risk score", "random": "Random checking"}


def auc(errors, corrects):
    return float(np.mean([(e > c) + 0.5 * (e == c) for e in errors for c in corrects]))


def caught_top_k(risks, labels, k):
    order = sorted(range(len(risks)), key=lambda i: -risks[i])
    return sum(labels[i] == "error" for i in order[:k])


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--materials", default="app/data/materials.json")
    parser.add_argument("--klm", default="analysis/output/klm.json")
    parser.add_argument("--out", default="analysis/output/triage.json")
    parser.add_argument("--report", default="report")
    parser.add_argument("--bootstrap", type=int, default=5000)
    args = parser.parse_args()

    materials = json.loads(Path(args.materials).read_text())
    klm = json.loads(Path(args.klm).read_text())["per_claim_s"]
    t_check, t_skip, t_b = klm["C checked claim"], klm["C skipped claim"], klm["B PDF provenance"]
    papers = [p for p in materials["papers"] if p["role"] == "task"]
    n = len(papers[0]["claims"])
    total_errors = sum(c["label"] == "error" for p in papers for c in p["claims"])
    backend = ",".join(sorted({p["scoring_backend"] for p in papers}))

    curves = {name: [] for name in LABELS}
    for k in range(n + 1):
        time = k * t_check + (n - k) * t_skip
        caught = {"system": 0.0, "oracle": 0.0, "random": 0.0}
        for p in papers:
            risks = [c["risk"] for c in p["claims"]]
            labels = [c["label"] for c in p["claims"]]
            errs = labels.count("error")
            caught["system"] += caught_top_k(risks, labels, k)
            caught["oracle"] += min(k, errs)
            caught["random"] += k * errs / n
        for name in curves:
            curves[name].append(
                {
                    "checked": k,
                    "seconds": round(time, 1),
                    "caught": caught[name],
                    "caught_pct": round(100 * caught[name] / total_errors, 1),
                }
            )

    aucs = {
        p["id"]: auc(
            [c["risk"] for c in p["claims"] if c["label"] == "error"],
            [c["risk"] for c in p["claims"] if c["label"] == "correct"],
        )
        for p in papers
    }
    default_flags = []
    for p in papers:
        flagged = [c for c in p["claims"] if c["risk"] >= 0.5]
        default_flags.append((len(flagged), sum(c["label"] == "error" for c in flagged)))
    summary = {
        "backend": backend,
        "total_errors": total_errors,
        "claims_per_task": n,
        "auc": aucs,
        "mean_auc": float(np.mean(list(aucs.values()))),
        "check_all_B_seconds": round(n * t_b, 1),
        "check_none_seconds": round(n * t_skip, 1),
        "default_threshold": {
            "flagged_per_task": float(np.mean([f for f, _ in default_flags])),
            "errors_caught": sum(e for _, e in default_flags),
        },
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps({"summary": summary, "curves": curves}, indent=1))

    # ---------------------------------------------------------------- figure
    plt.rcParams.update({"font.family": "serif", "font.size": 8})
    fig, ax = plt.subplots(figsize=(3.4, 2.35))
    for name in ["random", "system", "oracle"]:
        xs = [r["seconds"] for r in curves[name]]
        ys = [r["caught_pct"] for r in curves[name]]
        ax.plot(
            xs,
            ys,
            color=COLORS[name],
            lw=2,
            marker="o",
            ms=3.2,
            label=LABELS[name],
            ls="--" if name == "random" else "-",
        )
    ax.scatter([n * t_b], [100], color=INK, s=22, zorder=4)
    ax.annotate(
        "B: check every claim\n(216 s, all errors)",
        (n * t_b, 100),
        xytext=(190, 38),
        ha="center",
        fontsize=7,
        color=INK,
        arrowprops={"arrowstyle": "-", "color": MUTED, "lw": 0.6},
    )
    ax.set_xlabel("Predicted seconds per 8-claim task (KLM)", color=MUTED)
    ax.set_ylabel("Seeded errors caught (%)", color=MUTED)
    ax.set_ylim(-3, 106)
    ax.set_xlim(60, 250)
    ax.grid(True, color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for s in ["top", "right"]:
        ax.spines[s].set_visible(False)
    for s in ["left", "bottom"]:
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0)
    ax.legend(frameon=False, fontsize=7, loc="lower right")
    fig.tight_layout(pad=0.3)
    figs = Path(args.report) / "figures"
    figs.mkdir(parents=True, exist_ok=True)
    fig.savefig(figs / "triage.pdf")
    fig.savefig(figs / "triage.png", dpi=220)

    # ---------------------------------------------------------------- report text
    def at(name, k):
        return curves[name][k]

    k3 = 3
    sysname = "the lexical test scorer" if backend == "lexical" else "the NLI and LLM risk score"
    flagged = summary["default_threshold"]["flagged_per_task"]
    found = summary["default_threshold"]["errors_caught"]
    auc_list = ", ".join(f"{v:.2f}" for v in aucs.values())
    t_all, t_none = n * t_b, n * t_skip
    t_or = at("oracle", k3)["seconds"]
    tex = (
        f"Figure~\\ref{{fig:triage}} plots, for each number of claims checked ($k=0$ to {n}), the share of the "
        f"{total_errors} seeded errors caught against the KLM-predicted time per task. Checking every claim "
        f"catches all errors at {t_all:.0f}\\,s per task with PDF provenance (B); checking none takes "
        f"{t_none:.0f}\\,s and catches none. Between these extremes the value of triage depends entirely on the "
        f"ranking. With a perfect ranking, checking the top {k3} claims catches every error in {t_or:.0f}\\,s, "
        f"{100 * (1 - t_or / t_all):.0f}\\% less time than checking everything. Random checking of {k3} claims "
        f"catches {at('random', k3)['caught_pct']:.0f}\\% of errors in the same time.\n\n"
        f"The current materials are scored by {sysname}. Its ROC AUC for ranking seeded errors above correct "
        f"claims is {auc_list} for the three task papers (mean {summary['mean_auc']:.2f}), and checking its top "
        f"{k3} claims catches {at('system', k3)['caught']:.0f} of {total_errors} errors "
        f"({at('system', k3)['caught_pct']:.0f}\\%), between random and perfect. At the default threshold "
        f"(risk $\\geq 0.5$) it flags {flagged:.1f} claims per task and {found} of the {total_errors} errors. "
        f"A reader who trusts these labels would therefore accept {total_errors - found} wrong claims unchecked: "
        "the cost of triage that the user study is designed to measure. The word-overlap scorer succeeds when a "
        "seeded error introduces a word the evidence lacks (``low'' for ``high'', ``204'' for ``404'') and fails "
        "when the error rearranges the source's own words, as in the swapped attributions of the third paper; "
        "detecting those is what the entailment model in the full pipeline is for.\n\n"
        "\\begin{figure}[t]\\centering\n\\includegraphics[width=\\columnwidth]{figures/triage.pdf}\n"
        "\\caption{Simulated triage on the study materials (no participants): seeded errors caught versus "
        "predicted time when a reader checks the $k$ highest-risk claims, assuming every checked error is found.}\n"
        "\\label{fig:triage}\n\\end{figure}\n"
    )
    # ---------------------------------------------------------------- uncertainty and error types
    # With only 24 task claims (9 seeded errors), every number above is uncertain. A stratified bootstrap
    # resamples errors and correct claims within each paper and recomputes AUC and errors caught in the top 3.
    rng = np.random.default_rng(518)
    boot_auc, boot_top3 = [], []
    for _ in range(args.bootstrap):
        aucs_b, caught_b, total_b = [], 0, 0
        for p in papers:
            errs = [c for c in p["claims"] if c["label"] == "error"]
            oks = [c for c in p["claims"] if c["label"] == "correct"]
            e = [errs[i] for i in rng.integers(0, len(errs), len(errs))]
            o = [oks[i] for i in rng.integers(0, len(oks), len(oks))]
            aucs_b.append(auc([c["risk"] for c in e], [c["risk"] for c in o]))
            sample = e + o
            caught_b += caught_top_k([c["risk"] for c in sample], [c["label"] for c in sample], k3)
            total_b += len(e)
        boot_auc.append(np.mean(aucs_b))
        boot_top3.append(100 * caught_b / total_b)
    auc_ci = np.percentile(boot_auc, [2.5, 97.5])
    top3_ci = np.percentile(boot_top3, [2.5, 97.5])
    summary["bootstrap"] = {
        "reps": args.bootstrap,
        "mean_auc_ci95": auc_ci.round(2).tolist(),
        "top3_caught_pct_ci95": top3_ci.round(0).tolist(),
    }

    by_type = {}
    for p in papers:
        order = sorted(p["claims"], key=lambda c: -c["risk"])
        top = {c["id"] for c in order[:k3]}
        for c in p["claims"]:
            if c["label"] != "error":
                continue
            t = by_type.setdefault(c["error_type"], {"n": 0, "top3": 0, "flagged": 0})
            t["n"] += 1
            t["top3"] += c["id"] in top
            t["flagged"] += c["risk"] >= 0.5
    summary["by_error_type"] = by_type
    Path(args.out).write_text(json.dumps({"summary": summary, "curves": curves}, indent=1))

    names = {
        "number": "Wrong number",
        "direction": "Reversed direction",
        "overgeneralization": "Over-generalization",
        "attribution": "Wrong attribution",
    }
    rows = "".join(
        f"{names.get(t, t)} & {v['n']} & {v['top3']} & {v['flagged']} \\\\\n" for t, v in sorted(by_type.items())
    )
    tex += (
        "\n\\paragraph{How certain are these numbers?} The test set is small: 24 task claims, 9 of them seeded "
        f"errors. A stratified bootstrap ({args.bootstrap} resamples of errors and correct claims within each paper) "
        f"gives a 95\\% interval of {auc_ci[0]:.2f}--{auc_ci[1]:.2f} for the mean AUC and "
        f"{top3_ci[0]:.0f}--{top3_ci[1]:.0f}\\% for errors caught in the top {k3}. The scorer is reliably better "
        "than random on these materials, but the intervals are wide, and Table~\\ref{tab:types} shows where it "
        "fails: errors that add a new word are found, while errors that rearrange the source's own words are not.\n\n"
        "\\begin{table}[t]\\centering\\small\n\\caption{Seeded errors by type: how many the prototype's risk score "
        f"ranks in the top {k3} of their paper, and how many it flags at the default threshold.}}\\label{{tab:types}}\n"
        "\\begin{tabular}{@{}lccc@{}}\\toprule\nError type & Errors & In top 3 & Flagged \\\\\\midrule\n"
        + rows
        + "\\bottomrule\\end{tabular}\n\\end{table}\n"
    )

    gen = Path(args.report) / "generated"
    gen.mkdir(parents=True, exist_ok=True)
    (gen / "simulation_results.tex").write_text(tex)
    print(json.dumps(summary, indent=1))
    for name in curves:
        print(name, [(r["checked"], r["seconds"], r["caught"]) for r in curves[name]])


if __name__ == "__main__":
    main()
