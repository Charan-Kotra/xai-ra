"""Analyze the study results.

Reads every results/P*_results.json plus app/data/materials.json (the ground truth) and writes:
  analysis/output/per_block.csv     one row per participant x condition
  analysis/output/summary.md        descriptive statistics and tests, ready for the report
  analysis/output/qualitative.md    open-ended answers, grouped by question
  analysis/output/fig_*.png         figures

Dependent variables
  Appropriate reliance, scored with signal detection theory. A seeded error is the "signal".
    hit           an error marked Incorrect (caught)
    miss          an error marked Correct (over-reliance on the AI)
    false alarm   a correct claim marked Incorrect (under-reliance)
    d'            sensitivity, z(hit rate) - z(false-alarm rate), log-linear corrected
  Efficiency      task time, seconds per claim, evidence opens per claim
  Check allocation  share of evidence opens spent on claims that are actually wrong
  Cost of triage    wrong claims accepted while they were labeled "Likely supported" (condition C)
  Effort (logs)     PDF scroll events and find (Cmd/Ctrl+F) uses per claim
  Model vs. data    observed seconds per claim vs. the KLM prediction
  Trust             three 7-point items, plus each participant's own account of how they chose what to check

Tests: Friedman test across A, B, C (non-parametric, repeated measures, suits small N),
Kendall's W as effect size, then pairwise Wilcoxon signed-rank tests with Holm correction.
With a pilot-sized sample, read the tests as exploratory and lead with the descriptives.

Usage:
    python analysis/analyze.py
    python analysis/analyze.py --results tests/simulated_results   # pipeline check only
"""

import argparse
import json
from itertools import combinations
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

CONDITIONS = ["A", "B", "C"]
CONDITION_NAMES = {"A": "A: Sentence citations", "B": "B: PDF provenance", "C": "C: XAI-RA (risk map + slider)"}
DVS = [
    ("d_prime", "Sensitivity d'", "higher is better"),
    ("hit_rate", "Errors caught (hit rate)", "higher is better"),
    ("false_alarm_rate", "Correct claims rejected (false-alarm rate)", "lower is better"),
    ("accuracy", "Decision accuracy", "higher is better"),
    ("sec_per_claim", "Seconds per claim", "lower is better"),
    ("errors_per_min", "Errors caught per minute", "higher is better"),
    ("check_precision", "Check allocation: share of checks on wrong claims", "higher is better"),
    ("opens_per_claim", "Evidence opens per claim", "descriptive"),
    ("scrolls_per_claim", "PDF scroll events per claim", "lower is better"),
    ("finds_per_claim", "Find (Cmd/Ctrl+F) uses per claim", "lower is better"),
    ("trust_summary", "Trust in AI claims (1-7)", "calibrated is better"),
    ("knew_what_to_check", "Knew what to check (1-7)", "higher is better"),
]


def d_prime(hits, n_signal, fas, n_noise):
    hr = (hits + 0.5) / (n_signal + 1)  # log-linear correction (Hautus, 1995)
    far = (fas + 0.5) / (n_noise + 1)
    return stats.norm.ppf(hr) - stats.norm.ppf(far), -(stats.norm.ppf(hr) + stats.norm.ppf(far)) / 2


def score_block(block, labels, position):
    decisions = block["decisions"]
    errs = [c for c in block["claimOrder"] if labels[c] == "error"]
    oks = [c for c in block["claimOrder"] if labels[c] == "correct"]
    hits = sum(decisions.get(c, {}).get("decision") == "incorrect" for c in errs)
    fas = sum(decisions.get(c, {}).get("decision") == "incorrect" for c in oks)
    dp, crit = d_prime(hits, len(errs), fas, len(oks))
    n = len(block["claimOrder"])
    opens = [e for e in block["events"] if e["type"] == "evidence_open"]
    checked = {e["claim"] for e in opens}
    row = {
        "condition": block["condition"],
        "paper": block["paper"],
        "position": position,
        "n_claims": n,
        "n_errors": len(errs),
        "hits": hits,
        "misses": len(errs) - hits,
        "false_alarms": fas,
        "correct_rejections": len(oks) - fas,
        "hit_rate": hits / len(errs) if errs else np.nan,
        "false_alarm_rate": fas / len(oks) if oks else np.nan,
        "accuracy": (hits + len(oks) - fas) / n,
        "d_prime": dp,
        "criterion": crit,
        "task_time_s": block["durationMs"] / 1000,
        "sec_per_claim": block["durationMs"] / 1000 / n,
        "opens_per_claim": len(opens) / n,
        "share_claims_checked": len(checked) / n,
        "errors_per_min": hits / (block["durationMs"] / 60000),
        "check_precision": (sum(labels[e["claim"]] == "error" for e in opens) / len(opens)) if opens else np.nan,
        "scrolls_per_claim": sum(e["type"] == "scroll" for e in block["events"]) / n,
        "finds_per_claim": sum(e["type"] == "find_shortcut" for e in block["events"]) / n,
        "share_errors_checked": len(checked & set(errs)) / len(errs) if errs else np.nan,
        "decision_changes": sum(d.get("changes", 0) for d in decisions.values()),
    }
    if block["condition"] == "C":
        flagged_opens = [e for e in opens if e.get("flagged")]
        row["share_opens_on_flagged"] = len(flagged_opens) / len(opens) if opens else np.nan
        row["slider_moves"] = sum(e["type"] == "skepticism" for e in block["events"])
        row["skepticism_end"] = block.get("skepticismEnd")
        # Did participants skip unflagged errors? (the main risk of a triage interface)
        unflagged_errors = [c for c in errs if not decisions.get(c, {}).get("flaggedAtDecision", True)]
        row["unflagged_errors_missed"] = sum(decisions[c]["decision"] == "correct" for c in unflagged_errors)
        row["unflagged_errors"] = len(unflagged_errors)
    q = block.get("questionnaire") or {}
    if q:
        row.update(q.get("trust", {}))
    return row


def holm(pvals):
    order = np.argsort(pvals)
    adjusted = np.empty(len(pvals))
    running = 0
    for rank, i in enumerate(order):
        running = max(running, min(1, (len(pvals) - rank) * pvals[i]))
        adjusted[i] = running
    return adjusted


def test_dv(df, dv):
    wide = df.pivot_table(index="participant", columns="condition", values=dv).dropna()
    wide = wide[[c for c in CONDITIONS if c in wide.columns]]
    result = {"n": len(wide)}
    if len(wide) < 3 or wide.shape[1] < 3 or wide.nunique().max() <= 1:
        return result
    chi2, p = stats.friedmanchisquare(*[wide[c] for c in wide.columns])
    result.update(chi2=chi2, p=p, kendall_w=chi2 / (len(wide) * (wide.shape[1] - 1)))
    pairs, ps = [], []
    for a, b in combinations(wide.columns, 2):
        diff = wide[a] - wide[b]
        if (diff == 0).all():
            pairs.append((a, b, np.nan))
            ps.append(1.0)
            continue
        pairs.append((a, b, stats.wilcoxon(wide[a], wide[b]).statistic))
        ps.append(stats.wilcoxon(wide[a], wide[b]).pvalue)
    result["pairwise"] = [(a, b, w, p_adj) for (a, b, w), p_adj in zip(pairs, holm(np.array(ps)))]
    return result


def risk_auc(materials):
    """How well the automatic risk score separates seeded errors from correct claims (ROC AUC)."""
    out = {}
    for paper in materials["papers"]:
        if paper["role"] != "task":
            continue
        err = [c["risk"] for c in paper["claims"] if c["label"] == "error"]
        ok = [c["risk"] for c in paper["claims"] if c["label"] == "correct"]
        if err and ok:
            out[paper["id"]] = float(np.mean([(e > o) + 0.5 * (e == o) for e in err for o in ok]))
    return out


def fmt(x, digits=2):
    return "" if pd.isna(x) else f"{x:.{digits}f}"


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--results", default="results")
    parser.add_argument("--materials", default="app/data/materials.json")
    parser.add_argument("--klm", default="analysis/output/klm.json")
    parser.add_argument("--out", default="analysis/output")
    args = parser.parse_args()

    materials = json.loads(Path(args.materials).read_text())
    labels = {c["id"]: c["label"] for p in materials["papers"] for c in p["claims"]}

    files = sorted(Path(args.results).glob("P*_results.json"))
    if not files:
        raise SystemExit(f"No P*_results.json files in {args.results}/")
    rows, qual, strategies = [], [], []
    for f in files:
        s = json.loads(f.read_text())
        task_blocks = [b for b in s["blocks"] if not b["practice"] and b.get("endedAt")]
        for pos, b in enumerate(task_blocks, start=1):
            rows.append(
                {"participant": s["participant"], "order": "".join(s["order"]), **score_block(b, labels, pos)}
            )
        if s.get("final"):
            qual.append((s["participant"], "".join(s["order"]), s["final"]))
        for b in task_blocks:
            if (b.get("questionnaire") or {}).get("strategy"):
                strategies.append((s["participant"], b["condition"], b["questionnaire"]["strategy"]))
    df = pd.DataFrame(rows)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    df.to_csv(out / "per_block.csv", index=False)

    n = df["participant"].nunique()
    lines = [
        "# XAI-RA study results\n",
        f"Participants: **{n}** (orders: "
        + ", ".join(f"{o} x{c}" for o, c in df.groupby("order")["participant"].nunique().items())
        + ")\n",
    ]
    simulated = any("simulated" in str(f) for f in files)
    if simulated:
        lines.append("> **SIMULATED DATA. For checking the analysis only. Do not report these numbers.**\n")

    lines.append("## Descriptive statistics (mean ± SD)\n")
    lines.append("| Measure | " + " | ".join(CONDITION_NAMES[c] for c in CONDITIONS) + " | Friedman | Kendall's W |")
    lines.append("|---|" + "---|" * (len(CONDITIONS) + 2))
    tests = {}
    for dv, label, direction in DVS:
        if dv not in df:
            continue
        g = df.groupby("condition")[dv]
        cells = [f"{fmt(g.mean().get(c))} ± {fmt(g.std().get(c))}" for c in CONDITIONS]
        t = test_dv(df, dv)
        tests[dv] = t
        fr = f"χ²={t['chi2']:.2f}, p={t['p']:.3f}" if "p" in t else "n/a"
        lines.append(
            f"| {label} ({direction}) | " + " | ".join(cells) + f" | {fr} | {fmt(t.get('kendall_w', np.nan))} |"
        )

    lines.append("\n## Pairwise comparisons (Wilcoxon signed-rank, Holm-corrected)\n")
    for dv, label, _ in DVS:
        t = tests.get(dv, {})
        if "pairwise" in t:
            pairs = "; ".join(f"{a} vs {b}: p={p:.3f}" for a, b, _, p in t["pairwise"])
            lines.append(f"- **{label}**: {pairs}")

    lines.append("\n## Order (learning) effects\n")
    lines.append(
        "Mean by task position, pooled over conditions. A strong trend suggests practice or fatigue effects.\n"
    )
    for dv in ["d_prime", "sec_per_claim"]:
        by_pos = df.groupby("position")[dv].mean()
        lines.append(f"- {dv}: " + ", ".join(f"task {int(p)} = {v:.2f}" for p, v in by_pos.items()))

    if "share_opens_on_flagged" in df:
        c = df[df["condition"] == "C"]
        lines.append("\n## Condition C: how people used the risk map\n")
        lines.append(f"- Share of evidence opens on flagged claims: {fmt(c['share_opens_on_flagged'].mean())}")
        lines.append(
            f"- Slider moves per task: {fmt(c['slider_moves'].mean())}; "
            f"final skepticism: {fmt(c['skepticism_end'].mean(), 0)}"
        )
        lines.append(
            f"- Errors that were NOT flagged when decided: {int(c['unflagged_errors'].sum())}; "
            f"of those, accepted as correct: {int(c['unflagged_errors_missed'].sum())} "
            "(cost of trusting the triage)"
        )

    auc = risk_auc(materials)
    if auc:
        lines.append("\n## Risk signal quality (system-level)\n")
        lines.append(
            "ROC AUC of the automatic risk score for separating seeded errors from correct claims "
            "(0.5 = chance, 1.0 = perfect): " + ", ".join(f"{k} = {v:.2f}" for k, v in auc.items())
        )

    if Path(args.klm).exists():
        klm = json.loads(Path(args.klm).read_text())["per_claim_s"]
        lines.append("\n## KLM prediction vs. observed time per claim (seconds)\n")
        lines.append("| Condition | KLM prediction | Observed mean |")
        lines.append("|---|---|---|")
        obs = df.groupby("condition")["sec_per_claim"].mean()
        lines.append(
            f"| A | {klm['A1 quote only']:.1f} (quote only) to {klm['A2 quote + find in PDF']:.1f} (find in PDF) "
            f"| {fmt(obs.get('A'), 1)} |"
        )
        lines.append(f"| B | {klm['B PDF provenance']:.1f} | {fmt(obs.get('B'), 1)} |")
        lines.append(
            f"| C | {klm['C skipped claim']:.1f} (skip) to {klm['C checked claim']:.1f} (check) "
            f"| {fmt(obs.get('C'), 1)} |"
        )

    rank_rows = [{"participant": p, **{f"rank_{k}": v for k, v in fin["ranking"].items()}} for p, _, fin in qual]
    if rank_rows:
        ranks = pd.DataFrame(rank_rows)
        lines.append("\n## Preference (1 = most preferred)\n")
        for c in CONDITIONS:
            col = f"rank_{c}"
            if col in ranks:
                lines.append(
                    f"- {CONDITION_NAMES[c]}: mean rank {ranks[col].mean():.2f}, "
                    f"ranked first by {(ranks[col] == 1).sum()}"
                )

    (out / "summary.md").write_text("\n".join(lines) + "\n")

    q_lines = ["# Open-ended answers\n"]
    for key, title in [
        ("why", "Why did you rank the interfaces this way?"),
        ("how", "How did you decide which claims to check?"),
        ("other", "Anything else?"),
    ]:
        q_lines.append(f"## {title}\n")
        for p, order, fin in qual:
            if fin.get(key):
                q_lines.append(f"- P{p} (order {order}): {fin[key]}")
        q_lines.append("")
    q_lines.append("## How did you decide which claims to check? (after each condition)\n")
    for p, cond, text in sorted(strategies, key=lambda x: (x[1], x[0])):
        q_lines.append(f"- P{p}, condition {cond}: {text}")
    (out / "qualitative.md").write_text("\n".join(q_lines))

    make_figures(df, out)
    print((out / "summary.md").read_text())


def make_figures(df, out):
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"A": "#8a94a6", "B": "#2a5db0", "C": "#c8590f"}
    panels = [
        ("d_prime", "Sensitivity d'"),
        ("sec_per_claim", "Seconds per claim"),
        ("check_precision", "Share of checks on wrong claims"),
        ("errors_per_min", "Errors caught per minute"),
    ]
    panels = [p for p in panels if p[0] in df]
    fig, axes = plt.subplots(1, len(panels), figsize=(4 * len(panels), 3.6))
    for ax, (dv, title) in zip(np.atleast_1d(axes), panels):
        for i, c in enumerate(CONDITIONS):
            vals = df.loc[df["condition"] == c, dv].dropna()
            ax.bar(i, vals.mean(), color=colors[c], alpha=0.85, width=0.6)
            ax.errorbar(i, vals.mean(), yerr=vals.sem() if len(vals) > 1 else 0, color="#14213d", capsize=4)
            ax.scatter(
                np.full(len(vals), i) + np.linspace(-0.12, 0.12, len(vals)), vals, s=12, color="#14213d", zorder=3
            )
        # connect each participant's three values (within-subjects design)
        wide = df.pivot_table(index="participant", columns="condition", values=dv)
        for _, r in wide.iterrows():
            ax.plot(range(3), [r.get(c, np.nan) for c in CONDITIONS], color="#14213d", alpha=0.15, lw=1)
        ax.set_xticks(range(3), CONDITIONS)
        ax.set_title(title, fontsize=11)
        ax.spines[["top", "right"]].set_visible(False)
    fig.suptitle(
        "A = sentence citations, B = PDF provenance, C = XAI-RA. Bars: mean ± SE; dots: participants",
        fontsize=9,
        y=0.02,
    )
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    fig.savefig(out / "fig_main.png", dpi=200)
    plt.close(fig)

    # Speed-accuracy trade-off: one point per participant x condition, condition means as large markers
    fig, ax = plt.subplots(figsize=(5.5, 4.2))
    for c in CONDITIONS:
        d = df[df["condition"] == c]
        ax.scatter(d["sec_per_claim"], d["d_prime"], color=colors[c], alpha=0.45, s=28)
        ax.scatter(
            d["sec_per_claim"].mean(),
            d["d_prime"].mean(),
            color=colors[c],
            s=170,
            edgecolor="#14213d",
            label=CONDITION_NAMES[c],
            zorder=3,
        )
    ax.set_xlabel("Seconds per claim (faster \u2190)")
    ax.set_ylabel("Sensitivity d\u2032 (more accurate \u2191)")
    ax.set_title("Speed\u2013accuracy trade-off", fontsize=11)
    ax.legend(fontsize=8, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(out / "fig_speed_accuracy.png", dpi=200)
    plt.close(fig)


if __name__ == "__main__":
    main()
