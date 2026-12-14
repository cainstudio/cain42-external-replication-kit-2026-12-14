"""Forensic selector analysis of RSI-HO-6 raw rows.

Read-only over the frozen HO6 package. Tests whether alternate selectors, using
only information available before the untouched evaluation, would have chosen a
better architecture than the HO6 validation selector.
"""
from __future__ import annotations
import json, math, pathlib, statistics as st, time

REPO = pathlib.Path("/root/cain-studio-platform")
PKG = REPO / "CAIN42_RSI_HO6_2026-12-12"
OUT = PKG / "HO6_FORENSIC_SELECTOR_ANALYSIS.json"


def paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    q = 2.069  # n=24 two-sided 95%
    t = m / se if se else float("inf")
    p = 0.5 * math.erfc(t / math.sqrt(2)) if se else (0.0 if m > 0 else 1.0)
    return {"n": len(d), "mean": round(m, 6), "sd": round(sd, 6),
            "ci95": [round(m - q * se, 6), round(m + q * se, 6)],
            "p_one_sided": p, "wins": sum(1 for x in d if x > 0),
            "losses": sum(1 for x in d if x < 0)}


def main():
    res = json.loads((PKG / "RSI_HO6_RESULTS.json").read_text())
    pre = json.loads((PKG / "RSI_HO6_PREREGISTRATION.json").read_text())
    rows = res["raw_rows"]
    by = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    seeds = pre["seeds"]
    arms = pre["arms"]

    def v(arm, key):
        return [by[arm][s][key] for s in seeds]

    means = {a: {"unseen": round(st.fmean(v(a, "unseen_5dom_solve")), 6),
                 "levers": round(st.fmean(v(a, "levers_discovered")), 3),
                 "ops": round(st.fmean(v(a, "full_ops")), 1),
                 "fp": sum(v(a, "false_positives"))}
             for a in arms}

    # selector inputs from the HO6 validation board (aggregate over seeds)
    board = {b["name"]: b for b in res["validation_selection_v4_pool"]["board"]}
    board.update({b["name"]: b for b in res["validation_selection_v5_pool"]["board"]})
    # map validation-board architecture names to the corresponding frozen arms
    arch_to_arm = {
        "L4_V4_SPECIALIST_QSTAR": "Q_STAR_VAL_V5_POOL",
        "L3_Q1_COUPLED": "LEVEL3_STATIC_Q1",
        "L2_Q0_GREEDY": "LEVEL2_STATIC_Q0",
    }
    selectable = [a for a in board if a in arch_to_arm]

    def outcome(sel_fn):
        picks = {s: sel_fn(s) for s in seeds}
        finals = [by[picks[s]][s]["unseen_5dom_solve"] for s in seeds]
        # oracle best per seed over all arms
        oracle = [max(by[a][s]["unseen_5dom_solve"] for a in arms) for s in seeds]
        regret = [o - f for o, f in zip(oracle, finals)]
        counts = {}
        for p in picks.values():
            counts[p] = counts.get(p, 0) + 1
        return {"mean_final": round(st.fmean(finals), 6),
                "mean_regret_vs_oracle": round(st.fmean(regret), 6),
                "selection_counts": counts,
                "picks": picks}

    def val_max(s):
        return arch_to_arm[max(selectable, key=lambda a: board[a]["selection_score"])]

    def val_acc(s):
        return arch_to_arm[max(selectable, key=lambda a: board[a]["cnt_val_solve"])]

    def val_eff(s):
        return arch_to_arm[max(selectable, key=lambda a: board[a]["cnt_val_solve"] / max(1, board[a]["val_ops"]))]

    def lever_min(s):
        return arch_to_arm[min(selectable, key=lambda a: board[a]["mean_levers"])]

    def lever_max(s):
        return arch_to_arm[max(selectable, key=lambda a: board[a]["mean_levers"])]

    def complexity_penalized(lam):
        return lambda s: arch_to_arm[max(selectable, key=lambda a: board[a]["cnt_val_solve"] - lam * board[a]["mean_levers"])]

    selectors = {
        "VAL_MAX_HO6": outcome(val_max),
        "VAL_ACCURACY": outcome(val_acc),
        "VAL_EFFICIENCY": outcome(val_eff),
        "LEVER_MIN_SIMPLICITY": outcome(lever_min),
        "LEVER_MAX_COMPLEXITY": outcome(lever_max),
        "Q1_FIXED_HUMAN": outcome(lambda s: "LEVEL3_STATIC_Q1"),
        "SPECIALIST_FIXED": outcome(lambda s: "LEVEL4_V4_TRAIN_SPECIALIST"),
    }
    for lam in (0.01, 0.02, 0.021, 0.03, 0.05, 0.1):
        selectors[f"COMPLEXITY_PENALTY_{lam}"] = outcome(complexity_penalized(lam))

    # hold-one-domain-out selector: use the other 4 unseen domains as validation
    domains = list(res["arms"]["Q_STAR_VAL_V5_POOL"]["per_domain_mean"].keys())
    hodo = {}
    for held in domains:
        train_domains = [d for d in domains if d != held]
        picks = {}
        for s in seeds:
            score = {}
            for a in arms:
                score[a] = st.fmean(by[a][s]["per_domain"][d] for d in train_domains)
            picks[s] = max(arms, key=lambda a: score[a])
        held_scores = [by[picks[s]][s]["per_domain"][held] for s in seeds]
        oracle = [max(by[a][s]["per_domain"][held] for a in arms) for s in seeds]
        hodo[held] = {"mean_held": round(st.fmean(held_scores), 6),
                      "mean_oracle": round(st.fmean(oracle), 6),
                      "mean_regret": round(st.fmean(o - h for o, h in zip(oracle, held_scores)), 6),
                      "counts": {a: sum(1 for p in picks.values() if p == a) for a in arms}}

    # per-seed oracle over the six HO6 arms
    oracle_final = [max(by[a][s]["unseen_5dom_solve"] for a in arms) for s in seeds]

    payload = {
        "schema": "cain42.rsi_ho6.forensic_selector.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status_line": "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED",
        "source": "CAIN42_RSI_HO6_2026-12-12/RSI_HO6_RESULTS.json",
        "n_seeds": len(seeds),
        "arms": means,
        "paired": {
            "Q1_minus_specialist": paired(v("LEVEL3_STATIC_Q1", "unseen_5dom_solve"),
                                          v("LEVEL4_V4_TRAIN_SPECIALIST", "unseen_5dom_solve")),
            "Q1_minus_HO6_selected": paired(v("LEVEL3_STATIC_Q1", "unseen_5dom_solve"),
                                            v("Q_STAR_VAL_V5_POOL", "unseen_5dom_solve")),
        },
        "oracle_mean": round(st.fmean(oracle_final), 6),
        "selectors": selectors,
        "hold_one_domain_out": hodo,
        "interpretation": (
            "HO6's validation selector ranked the V4 specialist first because it maximized "
            "validation solve and lever count. On the untouched 5 domains, static Q1 was "
            "better. A simplicity or complexity-penalized selector would have chosen Q1; "
            "a pure validation selector does not. This is a selection-objective failure, "
            "not a task-solving failure."),
    }
    OUT.write_text(json.dumps(payload, indent=1) + "\n")

    md = [f"# RSI-HO-6 FORENSIC SELECTOR ANALYSIS", "",
          "Status: **AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED**", "",
          "Read-only reanalysis of the frozen 24-seed HO6 raw rows.", "",
          "## Main finding", "",
          f"HO6 selected `L4_V4_SPECIALIST_QSTAR` on an 8-task validation family. On 5 untouched domains, "
          f"`LEVEL3_STATIC_Q1` was better by **{payload['paired']['Q1_minus_specialist']['mean']:+.4f}** "
          f"(95% CI {payload['paired']['Q1_minus_specialist']['ci95']}, wins "
          f"{payload['paired']['Q1_minus_specialist']['wins']}/{len(seeds)}).", "",
          "## Selector counterfactuals", "",
          "| Selector | Mean final | Regret vs oracle | Selection |", "|---|---:|---:|---|"]
    for name, s in selectors.items():
        md.append(f"| {name} | {s['mean_final']:.4f} | {s['mean_regret_vs_oracle']:.4f} | {s['selection_counts']} |")
    md += ["", f"Per-seed oracle mean: **{payload['oracle_mean']:.4f}**.", "",
           "## Hold-one-domain-out", "",
           "| Held-out domain | Selector mean | Oracle mean | Regret |", "|---|---:|---:|---:|"]
    for d, h in hodo.items():
        md.append(f"| {d} | {h['mean_held']:.4f} | {h['mean_oracle']:.4f} | {h['mean_regret']:.4f} |")
    md += ["", "## Causal conclusion", "",
           "The failure is in the **selection objective**, not in the candidate pool. "
           "Validation solve and lever count both reward the specialist. A complexity penalty "
           "of about 0.021 per lever flips the choice to Q1, and a simplicity rule does so directly. "
           "This motivates RSI-HO-7 selectors that measure cold-start discovery and penalize "
           "architecture complexity, rather than selecting the best current validation performer.", "",
           "This is exploratory reanalysis of already-confirmatory rows; it is not a new confirmation."]
    (PKG / "HO6_FORENSIC_SELECTOR_ANALYSIS.md").write_text("\n".join(md) + "\n")
    print(json.dumps({"paired": payload["paired"], "selectors": {k: v["mean_final"] for k, v in selectors.items()}}, indent=1))


if __name__ == "__main__":
    main()
