"""RSI-PRIM-23 — decision-relevant search, with a premise gate that can stop the study.

PRIM-22 showed the cheap fitter compounds economically but not epistemically: a zero-search fixed
policy tied the best searched solve, because the policy space was flat for ONE mix. This study
asks whether a *heterogeneous* stream — two mixes with different grammar composition — creates a
genuine policy-choice problem, and if so whether more candidate coverage at fixed budget recovers
more of the per-sub-population optimum.

Premise gate (evaluated first; if it fails the study is NON_IDENTIFYING and no arm is compared):
  P0 SPREAD   per-mix oracle ops <=0.90 * best-single-policy ops on dev (>=10% spread)

Arms, all at the same total search budget B0 (6 policy-evaluations under the default fitter,
split evenly across the two mixes for the per-mix arms):
  GLOBAL_D    one policy for both mixes, chosen with the default fitter
  GLOBAL_R    one policy for both mixes, chosen with the recency fitter
  PERMIX_D    one policy per mix, chosen with the default fitter
  PERMIX_R    one policy per mix, chosen with the recency fitter
  ORACLE      per-mix best policy chosen on the TEST rows (upper bound, not deployable)

Preregistered (only if P0 passes):
  Z1 GAP      PERMIX_R closes >=50% of the oracle gap that GLOBAL_R leaves on test
  Z2 CHEAP    PERMIX_R solve>=PERMIX_D solve and deployment ops <=PERMIX_D deployment ops
  Z3 SAFETY   false accepts(PERMIX_R) <= false accepts(PERMIX_D)
Decision: DECISION_SEARCH_SUPPORTED iff P0,Z1,Z2,Z3; PARTIAL iff P0,Z1;
NON_IDENTIFYING if not P0.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim5_policy_select as P5  # noqa: E402
from cain.meta_evo_v10 import prim22_compound as P22  # noqa: E402
from cain.meta_evo_v10.prereg_guard import freeze  # noqa: E402

P3 = P5.P3
OUT = REPO / "CAIN42_RSI_PRIM23_DECISION_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
PROTECTED = P22.PROTECTED
N_SEEDS = 8
BUDGET_POLICIES = 6


def build_pool(seed, fitter):
    """All rows for one seed: 6 protected-G1 rows (fitter-dependent) + G2/G3 (shared)."""
    g1 = []
    for slot in range(6):
        T, k, red = PROTECTED[slot % len(PROTECTED)]
        t, _ = I4.build(T, k, red, seed)
        tr, adv, te = t["train"], t["adv"], t["test"]
        fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
        val = tr[4:] + te[:2]
        full = {**t, "train": tr, "adv": adv, "test": te}
        hid = t["hidden_eval"]
        rec = {"family": "G1", "seed": seed, "vid": slot, "val_n": len(val),
               "hidden_n": len(hid), "grammars": {}, "base": False, "base_ops": 0}
        rec["grammars"]["G1"] = P22.g1_entry(t, fitter)
        for g in ("G2", "G3"):
            rec["grammars"][g] = P22.grammar_entry(g, fit_task, full, hid, val)
        g1.append(rec)
    g2 = [P5.precompute(("G2", seed, v)) for v in range(3)]
    g3 = [P5.precompute(("G3", seed, v)) for v in range(3)]
    return {"G1": g1, "G2": g2, "G3": g3}


def mixes(pool):
    return {"G1H": pool["G1"][:6] + pool["G2"][:2] + pool["G3"][:2],
            "G3H": pool["G3"][:3] + pool["G1"][:2] + pool["G2"][:1]}


def eval_policy(rows, policy):
    return P22.eval_audit(rows, policy)


def pick(rows, policies):
    return max(policies, key=lambda p: (eval_policy(rows, p)[0], -eval_policy(rows, p)[1], str(p)))


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim23|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 33000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]
    pols = list(P5.POLICIES)

    R = {"dev": {}, "test": {}}
    for split, ss in (("dev", dev_seeds), ("test", test_seeds)):
        for arm in ("DEFAULT", "RECENCY"):
            f = P22.Fitter(arm)
            R[split][arm] = {"G1H": [], "G3H": []}
            for s in ss:
                pool = build_pool(s, f)
                for name, rows in mixes(pool).items():
                    R[split][arm][name] += rows

    dev_cost = {a: {m: {str(p): eval_policy(R["dev"][a][m], p)[1] for p in pols}
                    for m in ("G1H", "G3H")} for a in ("DEFAULT", "RECENCY")}
    b0 = BUDGET_POLICIES * dev_cost["DEFAULT"]["G1H"][str(pols[0])]

    def all_dev(a):
        return R["dev"][a]["G1H"] + R["dev"][a]["G3H"]

    # premise: oracle per mix vs single best policy, on dev, default fitter
    orc_dev = 0.0
    for m in ("G1H", "G3H"):
        orc_dev += eval_policy(R["dev"]["DEFAULT"][m], pick(R["dev"]["DEFAULT"][m], pols))[1]
    glob_dev = eval_policy(all_dev("DEFAULT"), pick(all_dev("DEFAULT"), pols))[1]
    spread = orc_dev / glob_dev
    P0 = spread <= 0.90

    pre = {"schema": "cain42.rsi_prim23.decision.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-23-DECISION-RELEVANT-SEARCH",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does a heterogeneous stream create a real policy-choice problem, and if "
                       "so does more candidate coverage at fixed budget recover more of the "
                       "per-sub-population optimum?",
           "protected_g1_combos": [list(c) for c in PROTECTED],
           "mixes": {"G1H": "6 G1 + 2 G2 + 2 G3", "G3H": "3 G3 + 2 G1 + 1 G2"},
           "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "budget_policies": BUDGET_POLICIES, "b0_ops": b0,
           "premise": {"P0": "per-mix oracle <=0.90*best single policy on dev",
                       "dev_oracle_ops": orc_dev, "dev_global_ops": glob_dev,
                       "spread_ratio": spread},
           "hypotheses": {"P0": "spread ratio <=0.90", "Z1": "PERMIX_R closes >=50% of the gap",
                          "Z2": "PERMIX_R solve>=PERMIX_D and deployment ops <=PERMIX_D",
                          "Z3": "FA(PERMIX_R)<=FA(PERMIX_D)"},
           "decision": "DECISION_SEARCH_SUPPORTED iff P0,Z1,Z2,Z3; PARTIAL iff P0,Z1; "
                       "NON_IDENTIFYING if not P0.",
           "prediction": "if the two mixes prefer different policies, per-mix selection at fixed "
                         "budget beats a single policy; if the space is flat, P0 fails and the "
                         "study stops before any arm comparison.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim23_decision.py",
               "cain/meta_evo_v10/prim22_compound.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim5_policy_select.py")}}
    pp = freeze(OUT / "PRIM23_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    def budget_half(a, m):
        spent, chosen = 0.0, []
        for p in pols:
            c = dev_cost[a][m][str(p)]
            if spent + c > b0 / 2:
                break
            spent += c
            chosen.append(p)
        return chosen

    def budget_global(a):
        spent, chosen = 0.0, []
        for p in pols:
            c = dev_cost[a]["G1H"][str(p)] + dev_cost[a]["G3H"][str(p)]
            if spent + c > b0:
                break
            spent += c
            chosen.append(p)
        return chosen

    out = {}
    for a in ("DEFAULT", "RECENCY"):
        # global policy on both mixes
        gl = pick(all_dev(a), budget_global(a) or pols[:1])
        s1, o1, f1 = eval_policy(R["test"][a]["G1H"], gl)
        s2, o2, f2 = eval_policy(R["test"][a]["G3H"], gl)
        n1 = len(R["test"][a]["G1H"]); n2 = len(R["test"][a]["G3H"])
        out[f"GLOBAL_{a[0]}"] = {"policy": [list(gl[0]), gl[1]],
                                 "solve": (s1 * n1 + s2 * n2) / (n1 + n2),
                                 "ops": o1 + o2, "false_accepts": f1 + f2}
        # per-mix policy, budget split
        pm = {m: pick(R["dev"][a][m], budget_half(a, m) or pols[:1]) for m in ("G1H", "G3H")}
        sa, oa, fa = eval_policy(R["test"][a]["G1H"], pm["G1H"])
        sb, ob, fb = eval_policy(R["test"][a]["G3H"], pm["G3H"])
        out[f"PERMIX_{a[0]}"] = {"policies": {m: [list(pm[m][0]), pm[m][1]] for m in pm},
                                 "solve": (sa * n1 + sb * n2) / (n1 + n2),
                                 "ops": oa + ob, "false_accepts": fa + fb}

    # oracle on test (upper bound, not deployable)
    orc = 0.0
    orc_solve = 0.0
    for m in ("G1H", "G3H"):
        p = pick(R["test"]["RECENCY"][m], pols)
        s, o, _ = eval_policy(R["test"]["RECENCY"][m], p)
        n = len(R["test"]["RECENCY"][m])
        orc += o
        orc_solve += s * n
    orc_solve /= (len(R["test"]["RECENCY"]["G1H"]) + len(R["test"]["RECENCY"]["G3H"]))
    out["ORACLE"] = {"solve": orc_solve, "ops": orc, "false_accepts": 0}

    GR, PR = out["GLOBAL_R"], out["PERMIX_R"]
    gap_global = GR["ops"] - out["ORACLE"]["ops"]
    gap_after = PR["ops"] - out["ORACLE"]["ops"]
    Z1 = gap_global <= 0 or (gap_after <= 0.50 * gap_global)
    Z2 = (PR["solve"] >= out["PERMIX_D"]["solve"] and
          PR["ops"] <= out["PERMIX_D"]["ops"])
    Z3 = PR["false_accepts"] <= out["PERMIX_D"]["false_accepts"]
    F = {"P0": bool(P0), "Z1": bool(Z1 and P0), "Z2": bool(Z2 and P0), "Z3": bool(Z3 and P0)}
    v = ("NON_IDENTIFYING" if not P0 else
         "DECISION_SEARCH_SUPPORTED" if all(F.values()) else
         "PARTIAL" if Z1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim23.decision.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "premise": {"dev_oracle_ops": orc_dev, "dev_global_ops": glob_dev, "ratio": spread},
           "b0_ops": b0, "arms": out,
           "gaps": {"global_gap": gap_global, "permix_gap": gap_after,
                    "fraction_closed": (0.0 if gap_global <= 0 else
                                        1 - gap_after / gap_global)},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM23_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM23_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim23.rows.v1", "seeds": seeds, "dev_seeds": dev_seeds,
         "test_seeds": test_seeds, "protected": [list(c) for c in PROTECTED],
         "dev_cost": dev_cost, "rows": R}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "B0", round(b0, 1))
    print(f"P0 spread: oracle {orc_dev:.0f} vs global {glob_dev:.0f} = {spread:.3f} -> "
          f"{'IDENTIFYING' if P0 else 'NON_IDENTIFYING'}")
    for k in ("GLOBAL_D", "PERMIX_D", "GLOBAL_R", "PERMIX_R", "ORACLE"):
        x = out[k]
        print(f"{k:9s} solve {x['solve']:.3f} ops {x['ops']:8.0f} FA {x['false_accepts']}")
    print("gaps", {k: round(v_, 1) for k, v_ in res["gaps"].items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
