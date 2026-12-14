"""RSI-HO-7 CM confirmatory: cold-start-selected M2 at 2 generations vs the
compute-matched nonrecursive control (CM).

Primary endpoint is deliberately vs CM, not vs the HO-6 selector:
    COLDSTART_2GEN - CM >= +0.03, 95% CI low > 0, ops ratio <= 1.10, 0 FP, Holm.
The 3-generation arm is retained as a compute ablation.
"""
from __future__ import annotations

import copy
import hashlib
import json
import multiprocessing as mp
import pathlib
import random
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.hda2_rsi.phase1_2_forensics import paired_stats
from cain.meta_evo_v3.meta_discovery_v3 import GovernanceGate
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, holm_bonferroni, tsr_stamp
from cain.meta_evo_v4.blinded_evaluator_v4 import IndependentBlindedEvaluatorV4
from cain.meta_evo_v4.domains_8_v4 import (
    UNSEEN_5_DOMAINS, build_task_with_hidden_split, list_domain_specs,
)
from cain.meta_evo_v4.empty_lib_engine_v4 import M0_EL_WEAK, attempt_empty_library_discovery_v4
from cain.meta_evo_v5.lodo_meta_evolver_v5 import (
    V5_BASE_ARCHITECTURES, draw_probes_v5, run_v5_meta_step,
)
from cain.meta_evo_v5.universal_nonrec_control_v5 import run_universal_nonrecursive_search
from cain.meta_evo_v5.phase_rsi_ho7_coldstart_confirm import select_coldstart

OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
ARMS = ("COLDSTART_2GEN", "COLDSTART_3GEN", "LEVEL3_STATIC_Q1",
        "HO6_SELECTED", "LEVEL2_STATIC_Q0", "COMPUTE_MATCHED_UNIVERSAL_NONREC")


def _run(arm, seed, arch, gens):
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    gate = GovernanceGate()
    bid = ev.blind_arm_id(f"HO7CM_{arm}")
    cur = copy.deepcopy(M0_EL_WEAK)
    bstate = {}
    meta_ops = fps = 0
    if arch is not None:
        for g in range(1, gens + 1):
            probes = draw_probes_v5(seed, g, UNSEEN_5_DOMAINS, n_probes=8, tag="ho7cmc")
            rec = run_v5_meta_step(arch, cur, probes, 850, 5200, seed, g,
                                   random.Random(f"ho7cmc|{arm}|{seed}|g{g}"),
                                   gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate)
            meta_ops += rec["meta_ops"]; fps += rec["false_positives"]
            if rec["adopted"] is not None:
                cur = rec["adopted"]
    eval_ops = tot_s = tot_n = 0
    per_dom = {}
    for dom in UNSEEN_5_DOMAINS:
        ds = dn = 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7cmc")
            if arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC":
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=760,
                    rng=random.Random(f"ho7cmc|cm|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            else:
                r = attempt_empty_library_discovery_v4(
                    inst, cur, 850,
                    random.Random(f"ho7cmc|fe|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            eval_ops += r["total_ops"]; fps += r["false_positives"]
            dn += 1; tot_n += 1
            if r["solved"]:
                ds += 1; tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)
    full = meta_ops + eval_ops
    sr = tot_s / max(1, tot_n)
    return {"arm": arm, "seed": seed, "unseen_5dom_solve": round(sr, 6),
            "levers_discovered": sum(1 for v in cur.values() if v),
            "full_ops": full, "meta_ops": meta_ops, "eval_ops": eval_ops,
            "cap_per_10k_ops": round(sr / max(0.1, full / 10000.0), 6),
            "false_positives": fps, "per_domain": per_dom,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def _job(a):
    arm, seed, arch, gens = a
    try:
        return _run(arm, seed, arch, gens)
    except Exception as e:  # noqa: BLE001
        return {"arm": arm, "seed": seed, "error": f"{type(e).__name__}: {e}"}


def main(n_seeds: int = 24):
    sel = select_coldstart()
    selected = sel["selected"]
    print("selected:", selected, flush=True)
    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1300000
        if s not in seeds:
            seeds.append(s)
        i += 1
    arches = {
        "COLDSTART_2GEN": V5_BASE_ARCHITECTURES[selected],
        "COLDSTART_3GEN": V5_BASE_ARCHITECTURES[selected],
        "LEVEL3_STATIC_Q1": V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"],
        "HO6_SELECTED": V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"],
        "LEVEL2_STATIC_Q0": V5_BASE_ARCHITECTURES["L2_Q0_GREEDY"],
        "COMPUTE_MATCHED_UNIVERSAL_NONREC": None,
    }
    gens = {"COLDSTART_2GEN": 2, "COLDSTART_3GEN": 3, "LEVEL3_STATIC_Q1": 3,
            "HO6_SELECTED": 3, "LEVEL2_STATIC_Q0": 3,
            "COMPUTE_MATCHED_UNIVERSAL_NONREC": 0}
    hashed = [
        "cain/meta_evo_v5/phase_rsi_ho7_cm_confirm.py",
        "cain/meta_evo_v5/phase_rsi_ho7_coldstart_confirm.py",
        "cain/meta_evo_v5/ho7_cm_pilot.py",
        "cain/meta_evo_v5/phase_rsi_ho6_confirmatory.py",
        "cain/meta_evo_v5/lodo_meta_evolver_v5.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho7.cm.preregistration.v1",
        "organization": "FIRME AI CORPORATION", "status_line": STATUS,
        "study_id": "RSI-HO-7-CM", "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "selection_rule": "cold-start adaptation on combinatorial_number_theory (M2)",
        "selection_board": sel["board"], "selected_architecture_name": selected,
        "selected_architecture": V5_BASE_ARCHITECTURES[selected],
        "n_seeds": n_seeds, "randomness_beacon": dr, "seeds": seeds, "arms": list(ARMS),
        "generations": gens,
        "primary": {"contrast": "COLDSTART_2GEN - COMPUTE_MATCHED_UNIVERSAL_NONREC",
                    "sesoi": 0.03, "max_ops_ratio": 1.10, "require_zero_fp": True,
                    "multiplicity": "Holm across 3 hypotheses, alpha=0.05"},
        "decision_rule": "HO7_CM_SELECTOR_SUPPORTED iff primary mean >= +0.03, CI low > 0, ops ratio <= 1.10, 0 FP, Holm p<0.05; else NOT_SUPPORTED.",
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed},
    }
    pre_p = OUT / "RSI_HO7_CM_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print("prereg", pre_sha[:16], "rfc3161", ts_ok, flush=True)

    jobs = [(a, sd, arches[a], gens[a]) for a in ARMS for sd in seeds]
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(_job, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)
    by = {}
    for r in rows:
        if "error" not in r:
            by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]
    summary = {}
    for a in ARMS:
        sv = val(a, "unseen_5dom_solve")
        summary[a] = {"n": len(sv), "unseen_5dom_mean": round(st.fmean(sv), 6),
                      "unseen_5dom_sd": round(st.stdev(sv), 6),
                      "levers_mean": round(st.fmean(val(a, "levers_discovered")), 2),
                      "full_ops_mean": round(st.fmean(val(a, "full_ops")), 1),
                      "cap_per_10k_ops_mean": round(st.fmean(val(a, "cap_per_10k_ops")), 6),
                      "false_positives": sum(val(a, "false_positives")),
                      "per_domain_mean": {d: round(st.fmean(by[a][s]["per_domain"][d] for s in seeds), 4) for d in UNSEEN_5_DOMAINS}}
    hyps = {
        "H1_2GEN_vs_CM": paired_stats(val("COLDSTART_2GEN", "unseen_5dom_solve"), val("COMPUTE_MATCHED_UNIVERSAL_NONREC", "unseen_5dom_solve")),
        "H2_2GEN_vs_Q1": paired_stats(val("COLDSTART_2GEN", "unseen_5dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_5dom_solve")),
        "H3_2GEN_vs_3GEN": paired_stats(val("COLDSTART_2GEN", "unseen_5dom_solve"), val("COLDSTART_3GEN", "unseen_5dom_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]
    ratio = summary["COLDSTART_2GEN"]["full_ops_mean"] / max(1.0, summary["COMPUTE_MATCHED_UNIVERSAL_NONREC"]["full_ops_mean"])
    fp = summary["COLDSTART_2GEN"]["false_positives"]
    e1 = bool(hyps["H1_2GEN_vs_CM"]["mean"] >= 0.03 and hyps["H1_2GEN_vs_CM"]["holm"]["significant_alpha_005"] and ratio <= 1.10 and fp == 0)
    verdict = "HO7_CM_SELECTOR_SUPPORTED" if e1 else "HO7_CM_SELECTOR_NOT_SUPPORTED"
    res = {"schema": "cain42.rsi_ho7.cm.results.v1", "organization": "FIRME AI CORPORATION",
           "status_line": STATUS, "study_id": "RSI-HO-7-CM", "prereg_sha256": pre_sha,
           "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa, "wall_seconds": wall,
           "n_seeds": n_seeds, "selection": sel, "selected_name": selected,
           "arms": summary, "hypotheses_holm_corrected": hyps,
           "ops_ratio_vs_cm": round(ratio, 4), "primary_passed": e1,
           "verdict": verdict, "raw_rows": rows}
    (OUT / "RSI_HO7_CM_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== HO-7 CM VERDICT:", verdict, "===")
    for a, s in summary.items():
        print(f"  {a:34s} unseen={s['unseen_5dom_mean']:.4f} lev={s['levers_mean']:.2f} ops={s['full_ops_mean']:.0f} fp={s['false_positives']}")
    for k, v in hyps.items():
        print(f"  {k:20s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm={v['holm']['holm_adjusted_p']:.5f}")


if __name__ == "__main__":
    main()
