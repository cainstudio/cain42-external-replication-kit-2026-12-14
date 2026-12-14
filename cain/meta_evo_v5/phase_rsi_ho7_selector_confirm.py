"""RSI-HO-7 selector confirmatory test.

The HO6 forensic analysis found that a complexity-penalized validation selector
(score = validation solve - 0.03 * mean_levers) would have selected Q1 instead
of the V4 specialist. This script preregisters and tests that selector on fresh
drand seeds against the exact HO6 selector, from the same candidate pool and
five untouched evaluation domains.
"""
from __future__ import annotations

import hashlib, json, math, multiprocessing as mp, pathlib, statistics as st, time

from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import (
    HO6_ARMS, V4_CANDIDATE_POOL, V5_EXPANDED_POOL,
    run_ho6_arm_seed, select_on_new_validation_family,
)
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, holm_bonferroni, tsr_stamp
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
LAMBDA = 0.03
N_SEEDS = 48


def paired(a, b):
    d = [x - y for x, y in zip(a, b)]
    m, sd = st.fmean(d), st.stdev(d)
    se = sd / math.sqrt(len(d))
    q = 2.010  # n=48 two-sided 95% t approx
    t = m / se if se else float("inf")
    p = 0.5 * math.erfc(t / math.sqrt(2)) if se else (0.0 if m > 0 else 1.0)
    return {"n": len(d), "mean": round(m, 6), "sd": round(sd, 6),
            "ci95": [round(m - q * se, 6), round(m + q * se, 6)],
            "p_one_sided": p, "wins": sum(1 for x in d if x > 0),
            "losses": sum(1 for x in d if x < 0)}


def build_selector(board):
    # board entries: name, cnt_val_solve, mean_levers
    return max(board, key=lambda b: b["cnt_val_solve"] - LAMBDA * b["mean_levers"])


def job(args):
    label, arm, seed, qv5, qv4 = args
    try:
        r = run_ho6_arm_seed((arm, seed, qv5, qv4))
        r["arm"] = label
        return r
    except Exception as e:  # noqa: BLE001
        return {"arm": label, "seed": seed, "error": f"{type(e).__name__}: {e}"}


def main():
    OUT.mkdir(exist_ok=True)
    val_seeds = [9001, 9002, 9003, 9004]
    sel_ho6 = select_on_new_validation_family(V5_EXPANDED_POOL, val_seeds)
    ho6_arch = sel_ho6["selected_arch"]
    # complexity selector over the same board
    comp_name = build_selector(sel_ho6["board"])["name"]
    comp_arch = V5_BASE_ARCHITECTURES[comp_name]

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(b + b"ho7sel" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1200000
        if s not in seeds:
            seeds.append(s)
        i += 1

    pre = {
        "schema": "cain42.rsi_ho7.selector_preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS,
        "study_id": "RSI-HO-7-SELECTOR",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "forensic_basis": "HO6_FORENSIC_SELECTOR_ANALYSIS.json; lambda=0.03 chosen from development rows only",
        "selector_rule": "argmax(val_solve - 0.03 * mean_levers) over the frozen HO6 V5 validation board",
        "ho6_selector_arch": ho6_arch,
        "complexity_selector_arch": comp_arch,
        "validation_domain_family": "combinatorial_number_theory (8 tasks)",
        "untouched_evaluation_domains": ["dynamic", "automata_pattern", "symbolic_logic_boolean",
                                          "physics_conservation_ode", "information_theory_coding"],
        "n_seeds": N_SEEDS,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": ["COMPLEXITY_SELECTED", "HO6_SELECTED", "Q1_STATIC", "SPECIALIST_STATIC",
                 "LEVEL2_STATIC_Q0", "COMPUTE_MATCHED_UNIVERSAL_NONREC"],
        "primary": {"contrast": "COMPLEXITY_SELECTED - HO6_SELECTED", "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True,
                    "multiplicity": "Holm across 4 hypotheses, alpha=0.05"},
        "decision_rule": "SUPPORTED iff primary mean >= 0.03, CI low > 0, ops ratio <= 1.10, 0 FP, Holm p<0.05. Else NOT_SUPPORTED.",
        "code_hashes": {
            "cain/meta_evo_v5/phase_rsi_ho7_selector_confirm.py": hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
            "cain/meta_evo_v5/phase_rsi_ho6_confirmatory.py": hashlib.sha256((REPO / "cain/meta_evo_v5/phase_rsi_ho6_confirmatory.py").read_bytes()).hexdigest(),
            "CAIN42_RSI_HO6_2026-12-12/HO6_FORENSIC_SELECTOR_ANALYSIS.json": hashlib.sha256((REPO / "CAIN42_RSI_HO6_2026-12-12/HO6_FORENSIC_SELECTOR_ANALYSIS.json").read_bytes()).hexdigest(),
        },
    }
    pre_p = OUT / "RSI_HO7_SELECTOR_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)

    jobs = []
    for sd in seeds:
        jobs.append(("COMPLEXITY_SELECTED", "Q_STAR_VAL_V5_POOL", sd, comp_arch, comp_arch))
        jobs.append(("HO6_SELECTED", "Q_STAR_VAL_V5_POOL", sd, ho6_arch, ho6_arch))
        jobs.append(("Q1_STATIC", "LEVEL3_STATIC_Q1", sd, ho6_arch, ho6_arch))
        jobs.append(("SPECIALIST_STATIC", "LEVEL4_V4_TRAIN_SPECIALIST", sd, ho6_arch, ho6_arch))
        jobs.append(("LEVEL2_STATIC_Q0", "LEVEL2_STATIC_Q0", sd, ho6_arch, ho6_arch))
        jobs.append(("COMPUTE_MATCHED_UNIVERSAL_NONREC", "COMPUTE_MATCHED_UNIVERSAL_NONREC", sd, ho6_arch, ho6_arch))

    t0 = time.time()
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(job, jobs, chunksize=1)
    wall = round(time.time() - t0, 1)

    by = {}
    for r in rows:
        if "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    arms = {}
    for a, rs in by.items():
        arms[a] = {"n": len(rs),
                   "unseen_mean": round(st.fmean(r["unseen_5dom_solve"] for r in rs.values()), 6),
                   "ops": round(st.fmean(r["full_ops"] for r in rs.values()), 1),
                   "fp": sum(r["false_positives"] for r in rs.values())}
    v = lambda a: [by[a][s]["unseen_5dom_solve"] for s in seeds]
    hyps = {
        "P1_COMPLEXITY_vs_HO6": paired(v("COMPLEXITY_SELECTED"), v("HO6_SELECTED")),
        "P2_COMPLEXITY_vs_Q1": paired(v("COMPLEXITY_SELECTED"), v("Q1_STATIC")),
        "P3_COMPLEXITY_vs_CM": paired(v("COMPLEXITY_SELECTED"), v("COMPUTE_MATCHED_UNIVERSAL_NONREC")),
        "P4_COMPLEXITY_vs_Q0": paired(v("COMPLEXITY_SELECTED"), v("LEVEL2_STATIC_Q0")),
    }
    holm = holm_bonferroni({k: h["p_one_sided"] for k, h in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]
    p1 = hyps["P1_COMPLEXITY_vs_HO6"]
    ops_ratio = arms["COMPLEXITY_SELECTED"]["ops"] / max(1, arms["HO6_SELECTED"]["ops"])
    passed = bool(p1["mean"] >= 0.03 and p1["ci95"][0] > 0 and ops_ratio <= 1.10
                  and arms["COMPLEXITY_SELECTED"]["fp"] == 0 and p1["holm"]["significant_alpha_005"])
    verdict = "HO7_COMPLEXITY_SELECTOR_SUPPORTED" if passed else "HO7_COMPLEXITY_SELECTOR_NOT_SUPPORTED"

    res = {"schema": "cain42.rsi_ho7.selector_results.v1", "status_line": STATUS,
           "prereg_sha256": hashlib.sha256(pre_p.read_bytes()).hexdigest(),
           "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa, "wall_seconds": wall,
           "n_seeds": N_SEEDS, "selected_arches": {"complexity": comp_arch, "ho6": ho6_arch},
           "arms": arms, "hypotheses": hyps, "ops_ratio": round(ops_ratio, 4),
           "verdict": verdict, "raw_rows": rows}
    (OUT / "RSI_HO7_SELECTOR_RESULTS.json").write_text(json.dumps(res, indent=2) + "\n")
    print(json.dumps({"verdict": verdict, "arms": arms, "primary": p1, "ops_ratio": ops_ratio}, indent=1))


if __name__ == "__main__":
    main()
