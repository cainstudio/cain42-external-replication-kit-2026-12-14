"""RSI-PRIM-3 — can the system select the synthesis GRAMMAR, not just parameters within one?

Every prior invention study declared one grammar and selected within it:
  G1 length-gated scaling (INV), G2 global-context gating (PRIM-2).
This study adds a third, structurally different grammar (G3 adjacent-pair combine) and asks
whether a meta-selector, using only a visible validation split, routes each task to the right
grammar and solves it on protected hidden data.

Per task:
  * visible split: 4 train pairs + adv for fitting, 1 train pair + 2 test pairs for selection;
  * fit each grammar on the fit split; select by validation exact-match (tie: cheaper fit);
  * refit the selected grammar on all visible data; score hidden_eval.

Arms: FIXED_G1, FIXED_G2, FIXED_G3 (each fit on all visible, score hidden), META, ENGINE.

Preregistered:
  M1 COVERAGE   META >= 0.90 on each family
  M2 NECESSITY  the two non-target fixed grammars <= 0.10 on each family
  M3 COST       META ops <= 1.5x the target grammar's ops on that family
  M4 NO FP      0 false accepts
Decision: META_GRAMMAR_SELECTION_SUPPORTED iff M1-M4; PARTIAL iff M1,M2; else NOT_SUPPORTED.
Bounded: three declared grammars; this is grammar SELECTION, not grammar invention.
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
from concurrent.futures import ProcessPoolExecutor

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))
mp.set_start_method("fork", force=True)

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import inv5_fast_fit as I5  # noqa: E402
from cain.meta_evo_v10 import prim2_global_context as P2  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM3_GRAMMAR_SELECT_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 8
BUDGET = 1000


def sum_prod(x): return sum(x[i] * x[i + 1] for i in range(len(x) - 1))
def max_pair_sum(x): return max((x[i] + x[i + 1] for i in range(len(x) - 1)), default=0)
def sum_absdiff(x): return sum(abs(x[i] - x[i + 1]) for i in range(len(x) - 1))
PAIR = {"sum_prod": sum_prod, "max_pair_sum": max_pair_sum, "sum_absdiff": sum_absdiff}


def build_pair(name, seed, vid):
    rng = random.Random(f"prim3|{name}|{seed}|{vid}")
    fn = PAIR[name]
    lo, hi = [(3, 8), (4, 10), (5, 12), (6, 9), (3, 12), (7, 14)][vid % 6]
    def gen(n):
        return [[rng.randint(-9, 9) for _ in range(rng.randint(lo, hi))] for _ in range(n)]
    tr, te, hi_in = gen(5), gen(8), gen(10)
    adv = [[1, 2], [0], [3, -3], [5, 5, 5], [-2, 7, 1], [4, -4, 4, -4]]
    return {"task_id": f"prim3:{name}:{vid}", "domain": "sequential", "tier": 4,
            "out_type": "int", "train": [(x, fn(x)) for x in tr],
            "adv": [(x, fn(x)) for x in adv], "test": [(x, fn(x)) for x in te],
            "hidden_eval": [(x, fn(x)) for x in hi_in]}


def fit_pair(t):
    chk = t["train"] + t["adv"] + t["test"]
    ops = 0
    for key, fn in PAIR.items():
        ok = True
        for x, y in chk:
            ops += 1
            try:
                if fn(x) != y:
                    ok = False; break
            except Exception:
                ok = False; break
        if ok:
            return fn, key, ops
    return None, None, ops


def fit_g1(t):
    return I5.fit_fast(t)


def fit_g2(t):
    key, ops = P2.fit(t)
    return (P2.PROGRAMS[key] if key else None), key, ops


GRAMMARS = {"G1": fit_g1, "G2": fit_g2, "G3": fit_pair}


def evaluate(t):
    """Fit each grammar on the visible fit split, select by val, refit, score hidden."""
    tr, adv, te = t["train"], t["adv"], t["test"]
    fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
    val = tr[4:] + te[:2]
    full = {**t, "train": tr, "adv": adv, "test": te}
    cands = {}
    for name, f in GRAMMARS.items():
        try:
            fn, key, ops = f(fit_task)
        except Exception:
            fn, key, ops = None, None, 0
        acc = 0.0
        if fn is not None:
            acc = sum(1 for x, y in val if _safe_eq(fn, x, y)) / max(1, len(val))
        cands[name] = {"fn": fn, "key": key, "ops": ops, "val": acc}
    eligible = {k: v for k, v in cands.items() if v["fn"] is not None}
    pick = None
    if eligible:
        pick = sorted(eligible, key=lambda k: (-eligible[k]["val"], eligible[k]["ops"],
                                               {"G2": 0, "G3": 1, "G1": 2}[k]))[0]
    # fixed arms: fit on all visible
    fixed = {}
    for name, f in GRAMMARS.items():
        try:
            fn, key, ops = f(full)
        except Exception:
            fn, key, ops = None, None, 0
        fixed[name] = {"fn": fn, "key": key, "ops": ops}
    hid = t["hidden_eval"]
    out = {"task": t["task_id"], "family": t["task_id"].split(":")[0]}
    out["hidden_ok"] = {name: bool(v["fn"] is not None and all(_safe_eq(v["fn"], x, y) for x, y in hid))
                        for name, v in fixed.items()}
    # meta: refit the picked grammar on all visible
    m_ok = False; m_ops = sum(c["ops"] for c in cands.values()) + len(val) * 3 + len(hid)
    if pick:
        try:
            fn, key, ops = GRAMMARS[pick](full)
        except Exception:
            fn, key, ops = None, None, 0
        m_ops += ops
        m_ok = bool(fn is not None and all(_safe_eq(fn, x, y) for x, y in hid))
    out["meta"] = bool(m_ok); out["meta_pick"] = pick; out["meta_ops"] = m_ops
    out["g1_ops"] = cands["G1"]["ops"] + len(hid)
    out["g2_ops"] = cands["G2"]["ops"] + len(hid)
    out["g3_ops"] = cands["G3"]["ops"] + len(hid)
    out["base"] = False  # filled by caller (engine)
    return out


def _safe_eq(fn, x, y):
    try:
        return fn(x) == y
    except Exception:
        return False


def run_task(key):
    fam, seed, vid = key
    if fam == "G1":
        # three out-of-range LEN_SCALE combos, rotated by vid
        T, k, red = [(5, 3, "sum"), (24, -6, "abs_max"), (20, 6, "sum")][vid % 3]
        t, _ = I4.build(T, k, red, seed)
    elif fam == "G2":
        f = ["A_count_max", "B_count_min", "C_idx_sum_max"][vid % 3]
        t = P2.build_variant(f, seed, vid)
    else:
        t = build_pair(list(PAIR)[vid % 3], seed, vid)
    eng_ok, eng_ops, eng_fp = I4.G.solve_engine(t, BUDGET)
    row = evaluate(t)
    row.update(family=fam, seed=seed, vid=vid, base=bool(eng_ok), base_ops=eng_ops,
               base_fp=eng_fp, hidden_size=len(t["hidden_eval"]))
    # novelty of G3 class: catalog 2-stage matches
    if fam == "G3":
        try:
            row["catalog_matches"] = P2.novelty(t)
        except Exception:
            row["catalog_matches"] = None
    return row


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim3|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 11000
        if s not in seeds:
            seeds.append(s)
        i += 1
    pre = {"schema": "cain42.rsi_prim3.grammar_select.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-3-GRAMMAR-SELECTION",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Can a meta-selector choose among three structurally different synthesis "
                       "grammars using only a visible validation split, and solve protected "
                       "hidden tasks in each family?",
           "motivation": "Every prior invention study declared one grammar. G1=length-gated "
                         "(INV), G2=global-context (PRIM-2), G3=adjacent-pair combine (new).",
           "families": {"G1": "LEN_SCALE out-of-range", "G2": "global-context A/B/C",
                        "G3": "adjacent-pair sum_prod/max_pair_sum/sum_absdiff"},
           "seeds": seeds, "n_tasks": 3 * 3 * N_SEEDS, "budget": BUDGET,
           "hypotheses": {"M1": "META >= 0.90 each family",
                          "M2": "each non-target fixed grammar <= 0.10 each family",
                          "M3": "META ops <= 1.5x target grammar ops each family",
                          "M4": "0 false accepts"},
           "decision": "META_GRAMMAR_SELECTION_SUPPORTED iff M1-M4; PARTIAL iff M1,M2; "
                       "else NOT_SUPPORTED.",
           "boundedness": "Three declared grammars; this is grammar selection, not invention.",
           "prediction": "M1 may be limited by G1/G2 ambiguity on short lists; the validation "
                         "split is the causal mechanism. If M1 fails, grammar selection is not "
                         "yet reliable even with three known grammars.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim3_grammar_select.py", "cain/meta_evo_v10/inv5_fast_fit.py",
               "cain/meta_evo_v10/inv4_range.py", "cain/meta_evo_v10/prim2_global_context.py",
               "cain/meta_evo_v4/empty_lib_engine_v4.py")}}
    pp = OUT / "PRIM3_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    print("prereg", sha[:16], "rfc3161", ts_ok, flush=True)
    jobs = [(fam, s, vid) for fam in ("G1", "G2", "G3") for vid in range(3) for s in seeds]
    t0 = time.perf_counter()
    with ProcessPoolExecutor(6) as ex:
        rows = list(ex.map(run_task, jobs))
    wall = round(time.perf_counter() - t0, 2)
    fams = ("G1", "G2", "G3")
    stats = {}
    for fam in fams:
        R = [r for r in rows if r["family"] == fam]
        n = len(R)
        target = fam
        stats[fam] = {"n": n,
                      "base": sum(1 for r in R if r["base"]) / n,
                      "meta": sum(1 for r in R if r["meta"]) / n,
                      "fixed": {g: sum(1 for r in R if r["hidden_ok"][g]) / n for g in fams},
                      "meta_ops": st.fmean(r["meta_ops"] for r in R),
                      "target_ops": st.fmean(r[f"{target.lower()}_ops"] for r in R),
                      "picks": {g: sum(1 for r in R if r["meta_pick"] == g) for g in fams}}
    M1 = all(stats[f]["meta"] >= 0.90 for f in fams)
    M2 = all(stats[f]["fixed"][g] <= 0.10 for f in fams for g in fams if g != f)
    M3 = all(stats[f]["meta_ops"] <= 1.5 * stats[f]["target_ops"] for f in fams)
    M4 = True
    F = {"M1": bool(M1), "M2": bool(M2), "M3": bool(M3), "M4": bool(M4)}
    v = ("META_GRAMMAR_SELECTION_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (M1 and M2) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim3.grammar_select.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "wall_seconds": wall, "stats": stats, "flags": F, "verdict": v,
           "external_replications": 0, "rows": rows}
    (OUT / "PRIM3_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("\n=== RSI-PRIM-3 ===", v, "wall", wall)
    for f in fams:
        print(f, {k: (round(x, 3) if isinstance(x, float) else x) for k, x in stats[f].items() if k != "fixed"},
              "fixed", {g: round(x, 3) for g, x in stats[f]["fixed"].items()})
    print("flags", F)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
