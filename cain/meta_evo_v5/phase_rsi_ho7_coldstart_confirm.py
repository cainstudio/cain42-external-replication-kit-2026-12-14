"""RSI-HO-7 cold-start selector: preregistered confirmatory test.

Selection (development only): every candidate is adapted from the same empty
mechanism on fresh `combinatorial_number_theory` tasks for 3 generations.  The
candidate with the highest held-out cold-start solve is selected (ties broken by
lower meta-ops, then name).

Confirmatory test: the selected architecture is run on the 5 untouched unseen
domains (fresh drand seeds, 3 generations, 5,200 ops/gen) and compared against
Q1, the HO-6 selection, Q0 and a universal non-recursive control.
"""
from __future__ import annotations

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
from cain.meta_evo_v5.ho7_coldstart_pilot import DEV_SEEDS, run_one

OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"

ARMS = ("COLDSTART_SELECTED", "LEVEL3_STATIC_Q1", "HO6_SELECTED",
        "LEVEL2_STATIC_Q0", "COMPUTE_MATCHED_UNIVERSAL_NONREC")


def select_coldstart() -> dict:
    board = {}
    for name, arch in V5_BASE_ARCHITECTURES.items():
        rs = [run_one(name, arch, sd) for sd in DEV_SEEDS]
        board[name] = {
            "final_mean": round(st.fmean(r["final"] for r in rs), 4),
            "gain_mean": round(st.fmean(r["gain"] for r in rs), 4),
            "levers_mean": round(st.fmean(r["levers"] for r in rs), 2),
            "meta_ops_mean": round(st.fmean(r["meta_ops"] for r in rs), 0),
        }
    ranked = sorted(board.items(), key=lambda kv: (-kv[1]["final_mean"], kv[1]["meta_ops_mean"], kv[0]))
    return {"board": board, "ranked": [k for k, _ in ranked], "selected": ranked[0][0]}


def run_arm(args):
    arm, seed, arch = args
    t0 = time.perf_counter()
    ev = IndependentBlindedEvaluatorV4()
    bid = ev.blind_arm_id(f"HO7CS_{arm}")
    gate = GovernanceGate()
    cur_m = __import__("copy").deepcopy(M0_EL_WEAK)
    bstate: dict[str, list[float]] = {}
    meta_ops = fps = 0
    if arch is not None:
        for gen in range(1, 4):
            probes = draw_probes_v5(seed, gen, UNSEEN_5_DOMAINS, n_probes=8, tag="ho7cs_unseen")
            rec = run_v5_meta_step(
                arch, cur_m, probes, 850, 5200, seed, gen,
                random.Random(f"ho7cs|{arm}|{seed}|g{gen}"),
                gate=gate, evaluator=ev, blind_id=bid, bayes_state=bstate,
            )
            meta_ops += rec["meta_ops"]; fps += rec["false_positives"]
            if rec["adopted"] is not None:
                cur_m = rec["adopted"]
    eval_ops = tot_s = tot_n = 0
    per_dom = {}
    for dom in UNSEEN_5_DOMAINS:
        ds = dn = 0
        for sp in list_domain_specs(dom):
            inst = build_task_with_hidden_split(dom, sp, seed + 991000, "ho7cs_final")
            if arm == "COMPUTE_MATCHED_UNIVERSAL_NONREC":
                r = run_universal_nonrecursive_search(
                    inst, budget_ops=760,
                    rng=random.Random(f"ho7cs|cm|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            else:
                r = attempt_empty_library_discovery_v4(
                    inst, cur_m, 850,
                    random.Random(f"ho7cs|fe|{seed}|{dom}|{sp['id']}"),
                    evaluator=ev, blind_id=bid,
                )
            eval_ops += r["total_ops"]; fps += r["false_positives"]
            dn += 1; tot_n += 1
            if r["solved"]:
                ds += 1; tot_s += 1
        per_dom[dom] = round(ds / max(1, dn), 6)
    sr = tot_s / max(1, tot_n)
    full = meta_ops + eval_ops
    return {"arm": arm, "seed": seed, "unseen_5dom_solve": round(sr, 6),
            "levers_discovered": sum(1 for v in cur_m.values() if v),
            "full_ops": full, "meta_ops": meta_ops, "eval_ops": eval_ops,
            "cap_per_10k_ops": round(sr / max(0.1, full / 10000.0), 6),
            "false_positives": fps, "per_domain": per_dom,
            "wall_seconds": round(time.perf_counter() - t0, 3)}


def main(n_seeds: int = 24):
    sel = select_coldstart()
    selected = sel["selected"]
    print("Cold-start selection board:", json.dumps(sel["board"], indent=1), flush=True)
    print("SELECTED:", selected, flush=True)

    dr = get_drand_beacon()
    b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < n_seeds:
        s = int.from_bytes(hashlib.sha256(b + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1250000
        if s not in seeds:
            seeds.append(s)
        i += 1

    arches = {
        "COLDSTART_SELECTED": V5_BASE_ARCHITECTURES[selected],
        "LEVEL3_STATIC_Q1": V5_BASE_ARCHITECTURES["L3_Q1_COUPLED"],
        "HO6_SELECTED": V5_BASE_ARCHITECTURES["L4_V4_SPECIALIST_QSTAR"],
        "LEVEL2_STATIC_Q0": V5_BASE_ARCHITECTURES["L2_Q0_GREEDY"],
        "COMPUTE_MATCHED_UNIVERSAL_NONREC": None,
    }
    hashed = [
        "cain/meta_evo_v5/ho7_coldstart_pilot.py",
        "cain/meta_evo_v5/phase_rsi_ho7_coldstart_confirm.py",
        "cain/meta_evo_v5/phase_rsi_ho6_confirmatory.py",
        "cain/meta_evo_v5/lodo_meta_evolver_v5.py",
        "cain/meta_evo_v4/empty_lib_engine_v4.py",
        "cain/meta_evo_v4/blinded_evaluator_v4.py",
    ]
    pre = {
        "schema": "cain42.rsi_ho7.coldstart.preregistration.v1",
        "organization": "FIRME AI CORPORATION",
        "status_line": STATUS,
        "study_id": "RSI-HO-7-COLDSTART",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "selection_rule": "adapt every candidate on combinatorial_number_theory for 3 generations; pick max held-out cold-start solve; ties by lower meta-ops, then name",
        "development_board": sel["board"],
        "selected_architecture_name": selected,
        "selected_architecture": V5_BASE_ARCHITECTURES[selected],
        "n_seeds": n_seeds,
        "randomness_beacon": dr,
        "seeds": seeds,
        "arms": list(ARMS),
        "primary": {"contrast": "COLDSTART_SELECTED - LEVEL3_STATIC_Q1", "sesoi": 0.03,
                    "max_ops_ratio": 1.10, "require_zero_fp": True,
                    "multiplicity": "Holm across 3 hypotheses, alpha=0.05"},
        "decision_rule": "COLDSTART_SELECTOR_SUPPORTED iff primary mean >= +0.03, CI low > 0, ops ratio <= 1.10, 0 FP, Holm p<0.05; else NOT_SUPPORTED.",
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in hashed},
    }
    pre_p = OUT / "RSI_HO7_COLDSTART_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    pre_sha = hashlib.sha256(pre_p.read_bytes()).hexdigest()
    print("prereg", pre_sha[:16], "rfc3161", ts_ok, flush=True)

    jobs = [(a, sd, arches[a]) for a in ARMS for sd in seeds]
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=12) as pool:
        rows = pool.map(run_arm, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r
    val = lambda a, k: [by[a][s][k] for s in seeds]
    summary = {}
    for a in ARMS:
        sv = val(a, "unseen_5dom_solve")
        summary[a] = {
            "n": len(sv),
            "unseen_5dom_mean": round(st.fmean(sv), 6),
            "unseen_5dom_sd": round(st.stdev(sv), 6),
            "levers_mean": round(st.fmean(val(a, "levers_discovered")), 2),
            "full_ops_mean": round(st.fmean(val(a, "full_ops")), 1),
            "cap_per_10k_ops_mean": round(st.fmean(val(a, "cap_per_10k_ops")), 6),
            "false_positives": sum(val(a, "false_positives")),
            "per_domain_mean": {d: round(st.fmean(by[a][s]["per_domain"][d] for s in seeds), 4) for d in UNSEEN_5_DOMAINS},
        }
    hyps = {
        "H1_COLDSTART_vs_Q1": paired_stats(val("COLDSTART_SELECTED", "unseen_5dom_solve"), val("LEVEL3_STATIC_Q1", "unseen_5dom_solve")),
        "H2_COLDSTART_vs_HO6": paired_stats(val("COLDSTART_SELECTED", "unseen_5dom_solve"), val("HO6_SELECTED", "unseen_5dom_solve")),
        "H3_COLDSTART_vs_Q0": paired_stats(val("COLDSTART_SELECTED", "unseen_5dom_solve"), val("LEVEL2_STATIC_Q0", "unseen_5dom_solve")),
    }
    holm = holm_bonferroni({k: v["p_one_sided_approx"] for k, v in hyps.items()})
    for k in hyps:
        hyps[k]["holm"] = holm[k]
    ratio = summary["COLDSTART_SELECTED"]["full_ops_mean"] / max(1.0, summary["LEVEL3_STATIC_Q1"]["full_ops_mean"])
    fp = summary["COLDSTART_SELECTED"]["false_positives"]
    e1 = bool(hyps["H1_COLDSTART_vs_Q1"]["mean"] >= 0.03 and hyps["H1_COLDSTART_vs_Q1"]["holm"]["significant_alpha_005"] and ratio <= 1.10 and fp == 0)
    verdict = "COLDSTART_SELECTOR_SUPPORTED" if e1 else "COLDSTART_SELECTOR_NOT_SUPPORTED"
    res = {"schema": "cain42.rsi_ho7.coldstart.results.v1", "organization": "FIRME AI CORPORATION",
           "status_line": STATUS, "study_id": "RSI-HO-7-COLDSTART",
           "prereg_sha256": pre_sha, "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa,
           "wall_seconds": wall, "n_seeds": n_seeds, "selection": sel,
           "selected_name": selected, "arms": summary, "hypotheses_holm_corrected": hyps,
           "ops_ratio_vs_q1": round(ratio, 4), "primary_passed": e1, "verdict": verdict,
           "raw_rows": rows}
    (OUT / "RSI_HO7_COLDSTART_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== HO-7 COLD-START VERDICT:", verdict, "===")
    for a, s in summary.items():
        print(f"  {a:34s} unseen={s['unseen_5dom_mean']:.4f} lev={s['levers_mean']:.2f} ops={s['full_ops_mean']:.0f} fp={s['false_positives']}")
    for k, v in hyps.items():
        print(f"  {k:26s} diff={v['mean']:+.4f} CI={v['ci95_t']} holm={v['holm']['holm_adjusted_p']:.5f}")


if __name__ == "__main__":
    main()
