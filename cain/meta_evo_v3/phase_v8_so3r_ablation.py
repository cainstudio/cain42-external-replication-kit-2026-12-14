"""RSI-SO-3R / V8 — powered confirmatory of the SO-2 causal attribution.

Forensic baseline findings this study tests on FRESH seeds:
  * SO-2's best arm on its primary endpoint is the ablation NO_FAILURE_MEMORY
    (0.9306) not FULL (0.9208); FULL - NO_FAILURE_MEMORY = -0.0097 (n.s.).
  * Inheritance and primitive invention are large and significant.
  * The existing n=24 is powered for the large effects but NOT for a -0.01
    non-inferiority margin on failure memory; this study uses n=70.

Arms (same harness, same held-out benchmark, fresh drand seeds):
  FULL_RECURSIVE_META_V3, NO_FAILURE_MEMORY, FIRST_ORDER_STATIC_V3, NO_INHERITANCE

Preregistered:
  H1 SIMPLIFY (non-inferiority): lower 95% bound of (NO_FAILURE_MEMORY - FULL) > -0.01
  H2 REPLICATE: FULL - FIRST_ORDER >= +0.03, one-sided p < 0.05
  H3 INHERITANCE: FULL - NO_INHERITANCE >= +0.05, one-sided p < 0.05
  H4 INTEGRITY: total FP = 0 and ops(FULL)/ops(FIRST_ORDER) <= 1.10
Decision:
  V8_SIMPLIFICATION_SUPPORTED iff H1,H2,H4
  SECOND_ORDER_REPLICATED iff H2,H4 and not H1
  NOT_SUPPORTED otherwise
This is a causal replication, not a third-order claim. Third-order selection remains
NOT SUPPORTED (SO-3) until a different mechanism is tested.
"""
from __future__ import annotations

import hashlib
import json
import math
import multiprocessing as mp
import pathlib
import statistics as st
import sys
import time
from concurrent.futures import ProcessPoolExecutor

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))
mp.set_start_method("fork", force=True)

from scipy import stats  # noqa: E402
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_v3 import runner as R  # noqa: E402

OUT = REPO / "CAIN42_RSI_SO3R_ABLATION_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 70
ARMS = ("FULL_RECURSIVE_META_V3", "NO_FAILURE_MEMORY",
        "FIRST_ORDER_STATIC_V3", "NO_INHERITANCE")
MARGIN = 0.01


def job(a):
    arm, seed = a
    try:
        return R.run_arm(arm, seed)
    except Exception as e:  # noqa: BLE001
        return {"arm": arm, "seed": seed, "error": f"{type(e).__name__}: {e}"}


def paired(rows, a1, a2):
    by = {}
    for r in rows:
        if "error" in r:
            continue
        by.setdefault(r["seed"], {})[r["arm"]] = r["final_process_solve"]
    seeds = sorted(s for s in by if a1 in by[s] and a2 in by[s])
    d = [by[s][a1] - by[s][a2] for s in seeds]
    n = len(d)
    m = st.fmean(d); sd = st.stdev(d) if n > 1 else 0.0
    se = sd / math.sqrt(n) if n else 0.0
    tc95 = stats.t.ppf(0.95, n - 1) if n > 1 else 0.0
    t, p = stats.ttest_1samp(d, 0, alternative="greater") if n > 1 and sd > 0 else (0.0, 1.0)
    return {"n": n, "mean": m, "sd": sd, "se": se,
            "ci90_one_sided_low": m - tc95 * se,
            "ci95_two_sided": [m - stats.t.ppf(0.975, n - 1) * se,
                               m + stats.t.ppf(0.975, n - 1) * se] if n > 1 else [m, m],
            "p_greater": float(p),
            "wins": sum(1 for x in d if x > 0), "losses": sum(1 for x in d if x < 0)}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        v = int.from_bytes(hashlib.sha256(bb + b"|so3r|abl|" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 74000000
        if v not in seeds:
            seeds.append(v)
        i += 1

    # power table from the prior SO-2 paired SDs
    so2 = json.loads((REPO / "CAIN42_META_EVOLUTION_2026-12-11/RSI_SO2_RESULTS.json").read_text())
    by2 = {}
    for r in so2["raw_rows"]:
        by2.setdefault(r["seed"], {})[r["arm"]] = r["final_all_solve_rate"]
    s2 = sorted(by2)
    sd_nf = st.stdev([by2[s]["NO_FAILURE_MEMORY"] - by2[s]["FULL_RECURSIVE_META_V3"] for s in s2])
    sd_rep = st.stdev([by2[s]["FULL_RECURSIVE_META_V3"] - by2[s]["FIRST_ORDER_STATIC_V3"] for s in s2])
    sd_inh = st.stdev([by2[s]["FULL_RECURSIVE_META_V3"] - by2[s]["NO_INHERITANCE"] for s in s2])

    def power(sd, delta):
        se = sd / math.sqrt(N_SEEDS)
        tc = stats.t.ppf(0.95, N_SEEDS - 1)
        return float(stats.nct.sf(tc, N_SEEDS - 1, delta / se))
    pre = {
        "schema": "cain42.rsi_so3r.ablation.preregistration.v1",
        "organization": "FIRME AI CORPORATION", "status_line": STATUS,
        "study_id": "RSI-SO-3R-ABLATION-CONFIRMATORY",
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "question": "Does removing failure memory preserve SO-2's second-order gain "
                    "(V8 simplification), and do inheritance/primitive invention replicate?",
        "motivation": "SO-2 forensic reanalysis: best arm is NO_FAILURE_MEMORY (0.9306) vs "
                      "FULL (0.9208); FULL-NO_FAILURE_MEMORY = -0.0097 (n.s.). n=24 cannot "
                      "establish a -0.01 non-inferiority margin; n=70 can.",
        "design": {"harness": "cain/meta_v3/runner.py run_arm", "seeds": N_SEEDS,
                   "arms": list(ARMS), "gens": R.GENS, "budget": R.BUDGET,
                   "endpoint": "final_process_solve on the SO-2 held-out benchmark",
                   "fresh_seeds": True},
        "seeds": seeds,
        "hypotheses": {
            "H1": "lower one-sided 95% bound of (NO_FAILURE_MEMORY - FULL) > -0.01",
            "H2": "FULL - FIRST_ORDER >= +0.03 and one-sided p < 0.05",
            "H3": "FULL - NO_INHERITANCE >= +0.05 and one-sided p < 0.05",
            "H4": "total FP = 0 and ops(FULL)/ops(FIRST_ORDER) <= 1.10"},
        "decision": "V8_SIMPLIFICATION_SUPPORTED iff H1,H2,H4; SECOND_ORDER_REPLICATED iff "
                    "H2,H4 and not H1; else NOT_SUPPORTED.",
        "power_from_so2_sd": {"sd_failure_memory": sd_nf, "sd_replication": sd_rep,
                              "sd_inheritance": sd_inh,
                              "power_margin_0.01": power(sd_nf, 0.01),
                              "power_replication_0.03": power(sd_rep, 0.03),
                              "power_inheritance_0.05": power(sd_inh, 0.05)},
        "prediction": "H1 and H2 pass; H3 passes; H4 passes. Removing failure memory is "
                      "non-inferior at the -0.01 margin, so V8 should drop it. This is a "
                      "second-order causal result, not third-order RSI.",
        "randomness_beacon": beacon,
        "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
            "cain/meta_evo_v3/phase_v8_so3r_ablation.py",
            "cain/meta_v3/runner.py", "cain/meta_v3/policy.py", "cain/meta_v3/ops.py",
            "cain/meta_v3/inventor_v5.py", "cain/meta_v3/newbench.py", "cain/meta_v3/ext3.py")},
    }
    pp = OUT / "RSI_SO3R_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    pre_sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", pre_sha[:16], "rfc3161", ts_ok, "n", N_SEEDS, flush=True)

    t0 = time.perf_counter()
    jobs = [(a, s) for a in ARMS for s in seeds]
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(job, jobs))
    wall = round(time.perf_counter() - t0, 2)
    errs = [r for r in rows if "error" in r]
    fp = sum(r.get("final_process_fp", 0) for r in rows if "error" not in r)
    ops = {}
    for a in ARMS:
        rs = [r for r in rows if r.get("arm") == a and "error" not in r]
        ops[a] = st.fmean(r["total_ops"] for r in rs) if rs else None
    h1 = paired(rows, "NO_FAILURE_MEMORY", "FULL_RECURSIVE_META_V3")
    h2 = paired(rows, "FULL_RECURSIVE_META_V3", "FIRST_ORDER_STATIC_V3")
    h3 = paired(rows, "FULL_RECURSIVE_META_V3", "NO_INHERITANCE")
    ops_ratio = ops["FULL_RECURSIVE_META_V3"] / ops["FIRST_ORDER_STATIC_V3"] if ops["FIRST_ORDER_STATIC_V3"] else None
    F = {"H1": h1["ci90_one_sided_low"] > -MARGIN,
         "H2": h2["mean"] >= 0.03 and h2["p_greater"] < 0.05,
         "H3": h3["mean"] >= 0.05 and h3["p_greater"] < 0.05,
         "H4": fp == 0 and ops_ratio is not None and ops_ratio <= 1.10}
    v = ("V8_SIMPLIFICATION_SUPPORTED" if (F["H1"] and F["H2"] and F["H4"]) else
         "SECOND_ORDER_REPLICATED" if (F["H2"] and F["H4"] and not F["H1"]) else
         "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_so3r.ablation.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": pre_sha,
           "rfc3161_verified": ts_ok, "rfc3161_tsa": tsa, "wall_seconds": wall,
           "n_seeds": N_SEEDS, "n_runs": len(rows), "errors": errs,
           "false_positives": fp, "mean_ops": ops, "ops_ratio_full_first": ops_ratio,
           "paired": {"H1_no_failure_memory_minus_full": h1,
                      "H2_full_minus_first_order": h2,
                      "H3_full_minus_no_inheritance": h3},
           "flags": F, "verdict": v, "external_replications": 0,
           "raw_rows": rows}
    (OUT / "RSI_SO3R_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    print("\n=== RSI-SO-3R ===", v, "wall", wall, "runs", len(rows), "errors", len(errs))
    print("H1", h1); print("H2", h2); print("H3", h3)
    print("FP", fp, "ops_ratio", ops_ratio, "flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
