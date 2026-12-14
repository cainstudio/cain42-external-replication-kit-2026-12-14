"""RSI-PRIM-22 — does a discovered efficiency compound into better decisions at fixed budget?

PRIM-21 showed the online recency policy cuts the selector's cost ~3x end-to-end on a protected
family. The RSI question is the next one: if one generation's *component* got 3x cheaper, does the
next generation's *decision* get better or cheaper when the budget is held fixed?

Setup. A new protected G1 family (combos never used anywhere in PRIM-6..21) and a policy-search
task: choose one of the 24 selector policies on dev rows, then deploy it on held-out rows.
Evaluating a candidate policy is not free — it costs the ops the selector spends on the dev sample.
Both lineages receive the same total search budget B0; only the fitter differs.

  BUDGET_DEFAULT   default fitter; evaluate policies in a fixed order until B0 is exhausted
  BUDGET_RECENCY   recency fitter; same B0, so more policies fit
  FULL_DEFAULT     all 24 policies, default fitter (unbudgeted reference)
  FULL_RECENCY     all 24 policies, recency fitter
  NO_SEARCH        a fixed policy, zero search cost (control: is search worth anything here?)

B0 is frozen as 6 x the cost of evaluating the first policy under the default fitter.

Preregistered:
  Y0 PREMISE   NO_SEARCH solve < max budgeted solve (the policy choice must matter at all)
  Y1 COVERAGE  n_eval(RECENCY) >= 1.5*n_eval(DEFAULT) at the same B0
  Y2 COMPOUND  chosen policy: solve(RECENCY)>=solve(DEFAULT) and
               deployment ops <=0.80*deployment ops(DEFAULT) at equal search budget
  Y3 FULL      all-24 selection: recency solve>=default solve and total ops <=0.80*default
  Y4 SAFETY    0 false accepts in every deployed selection
Decision: SEARCH_PREMISE_FAILS if not Y0; else EFFICIENCY_COMPOUNDS_AT_FIXED_BUDGET iff
Y1-Y4; PARTIAL iff Y1,Y2. Attempt 1 was invalid: its Y2 compared total spend, which is equal by
construction under a fixed budget.
Diagnostic (reported, not gated): whether the extra coverage changes the selected policy at all.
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
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402
from cain.meta_evo_v10.prereg_guard import freeze  # noqa: E402

P3 = P5.P3
OUT = REPO / "CAIN42_RSI_PRIM22_COMPOUND_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
PROTECTED = [(6, 7, "last"), (10, -5, "max_prefix_zero"), (13, 3, "longest_pos_run"),
             (19, -7, "sign_changes"), (23, 5, "distinct")]
MIX_G1_SLOTS = 6
MIX_G2 = [("G2", 0), ("G2", 1)]
MIX_G3 = [("G3", 0), ("G3", 1)]
DECAY = 0.25
N_SEEDS = 8
BUDGET_POLICIES = 6


def grammar_entry(g, fit_task, full, hid, val):
    try:
        fn, _k, fops = P3.GRAMMARS[g](fit_task)
    except Exception:
        return {"fit_ok": False, "val": 0.0, "fit_ops": 0, "refit_ops": 0, "hidden_ok": False}
    acc = sum(1 for x, y in val if P3._safe_eq(fn, x, y)) / max(1, len(val)) if fn else 0.0
    rops, hok = 0, False
    if fn is not None:
        try:
            rf, _rk, rops = P3.GRAMMARS[g](full)
            hok = bool(rf is not None and all(P3._safe_eq(rf, x, y) for x, y in hid))
        except Exception:
            pass
    return {"fit_ok": fn is not None, "val": acc, "fit_ops": fops, "refit_ops": rops,
            "hidden_ok": hok}


class Fitter:
    def __init__(self, arm):
        self.arm = arm
        self.tw, self.kw, self.rw = {}, {}, {}
        self.order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))

    def update(self, p):
        if self.arm != "RECENCY" or p is None:
            return
        if DECAY < 1.0:
            for d in (self.tw, self.kw, self.rw):
                for key in list(d):
                    d[key] *= DECAY
        self.tw[p[0]] = self.tw.get(p[0], 0) + 1
        self.kw[p[1]] = self.kw.get(p[1], 0) + 1
        self.rw[p[2]] = self.rw.get(p[2], 0) + 1
        self.order = P10.order_from_weights(self.tw, self.kw, self.rw)


def g1_entry(t, fitter):
    tr, adv, te = t["train"], t["adv"], t["test"]
    fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
    val = tr[4:] + te[:2]
    full = {**t, "train": tr, "adv": adv, "test": te}
    hid = t["hidden_eval"]
    Tord, Kord, Redord = fitter.order
    p1, fops = P8.fit_order(fit_task, Tord, Kord, Redord)
    acc = 0.0
    if p1 is not None:
        a, b, rn = p1
        rf = P8.RED[rn]
        fn = lambda x, _T=a, _k=b, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
        acc = sum(1 for x, y in val if fn(x) == y) / max(1, len(val))
    p2, rops = P8.fit_order(full, Tord, Kord, Redord)
    hok = False
    if p2 is not None:
        a, b, rn = p2
        rf = P8.RED[rn]
        fn = lambda x, _T=a, _k=b, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
        hok = bool(all(fn(x) == y for x, y in hid))
    fitter.update(p2)
    return {"fit_ok": p1 is not None, "val": acc, "fit_ops": fops, "refit_ops": rops,
            "hidden_ok": hok}


def build_mix_rows(seed, fitter, shared):
    rows = []
    for slot in range(MIX_G1_SLOTS):
        T, k, red = PROTECTED[slot % len(PROTECTED)]
        t, _ = I4.build(T, k, red, seed)
        tr, adv, te = t["train"], t["adv"], t["test"]
        fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
        val = tr[4:] + te[:2]
        full = {**t, "train": tr, "adv": adv, "test": te}
        hid = t["hidden_eval"]
        rec = {"family": "G1", "seed": seed, "vid": slot, "combo": [T, k, red],
               "val_n": len(val), "hidden_n": len(hid), "grammars": {}}
        rec["grammars"]["G1"] = g1_entry(t, fitter)
        for g in ("G2", "G3"):
            rec["grammars"][g] = grammar_entry(g, fit_task, full, hid, val)
        rec.update(base=False, base_ops=0)
        rows.append(rec)
    for fam, vid in MIX_G2 + MIX_G3:
        rows.append(json.loads(json.dumps(shared[(fam, seed, vid)])))
    return rows


def simulate_audit(rec, policy):
    order, thr = policy
    ops = 0
    for g in order:
        c = rec["grammars"][g]
        ops += c["fit_ops"]
        if not c["fit_ok"]:
            continue
        ops += rec["val_n"]
        if c["val"] >= thr:
            ops += c["refit_ops"] + rec["hidden_n"]
            return bool(c["hidden_ok"]), ops, g, True
    ops += rec["base_ops"]
    return bool(rec["base"]), ops, None, False


def eval_audit(rows, policy):
    out = [simulate_audit(r, policy) for r in rows]
    return (sum(1 for o in out if o[0]) / len(out), sum(o[1] for o in out),
            sum(1 for o in out if o[3] and not o[0]))


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim22|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 32000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]
    shared = {(fam, s, vid): P5.precompute((fam, s, vid))
              for s in seeds for fam, vid in MIX_G2 + MIX_G3}

    rows = {"dev": {}, "test": {}}
    for arm in ("DEFAULT", "RECENCY"):
        f = Fitter(arm)
        rows["dev"][arm] = [r for s in dev_seeds for r in build_mix_rows(s, f, shared)]
        rows["test"][arm] = [r for s in test_seeds for r in build_mix_rows(s, f, shared)]

    # per-policy cost on the dev sample, for each lineage
    dev_cost = {a: {str(p): eval_audit(rows["dev"][a], p)[1] for p in P5.POLICIES}
                for a in ("DEFAULT", "RECENCY")}
    b0 = BUDGET_POLICIES * dev_cost["DEFAULT"][str(P5.POLICIES[0])]

    def budget_search(arm):
        spent, chosen = 0.0, []
        for p in P5.POLICIES:
            c = dev_cost[arm][str(p)]
            if spent + c > b0:
                break
            spent += c
            chosen.append(p)
        best = max(chosen, key=lambda p: (eval_audit(rows["dev"][arm], p)[0],
                                          -eval_audit(rows["dev"][arm], p)[1], str(p)))
        return {"evaluated": len(chosen), "search_ops": spent, "policy": best}

    budget = {a: budget_search(a) for a in ("DEFAULT", "RECENCY")}
    full = {a: max(P5.POLICIES, key=lambda p: (eval_audit(rows["dev"][a], p)[0],
                                               -eval_audit(rows["dev"][a], p)[1], str(p)))
            for a in ("DEFAULT", "RECENCY")}

    def deploy(arm, policy):
        s, o, fp = eval_audit(rows["test"][arm], policy)
        return {"solve": s, "test_ops": o, "false_accepts": fp}

    res_arms = {}
    for a in ("DEFAULT", "RECENCY"):
        d = deploy(a, budget[a]["policy"])
        res_arms[a] = {"evaluated": budget[a]["evaluated"],
                       "search_ops": budget[a]["search_ops"],
                       "policy": [list(budget[a]["policy"][0]), budget[a]["policy"][1]],
                       **d, "total_ops": budget[a]["search_ops"] + d["test_ops"]}
    full_arms = {}
    for a in ("DEFAULT", "RECENCY"):
        d = deploy(a, full[a])
        full_arms[a] = {"policy": [list(full[a][0]), full[a][1]],
                        "search_ops": sum(dev_cost[a].values()), **d,
                        "total_ops": sum(dev_cost[a].values()) + d["test_ops"]}
    no_search_pol = P5.POLICIES[0]
    ns = deploy("RECENCY", no_search_pol)
    no_search = {"policy": [list(no_search_pol[0]), no_search_pol[1]], "search_ops": 0,
                 **ns, "total_ops": ns["test_ops"]}

    pre = {"schema": "cain42.rsi_prim22.compound.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-22-FIXED-BUDGET-COMPOUNDING", "attempt": 2,
           "supersedes_invalid_attempt": {
               "sha256": hashlib.sha256(
                   (OUT / "ATTEMPT1_INVALID" / "PRIM22_PREREGISTRATION.json").read_bytes()
               ).hexdigest(),
               "defect": "Y2 compared total spend (search+test), which is equal by construction "
                         "under a fixed search budget; no premise gate for a vacuous search task"},
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does a 3x cheaper component let the next decision reach equal or better "
                       "quality at the same total op budget, or is the saving merely local?",
           "protected_g1_combos": [list(c) for c in PROTECTED],
           "mix": {"g1_slots": MIX_G1_SLOTS, "g2": MIX_G2, "g3": MIX_G3},
           "decay": DECAY, "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "budget_policies": BUDGET_POLICIES, "b0_ops": b0,
           "policy_order": [str(p) for p in P5.POLICIES],
           "hypotheses": {"Y0": "NO_SEARCH solve < max budgeted solve",
                          "Y1": "n_eval(RECENCY)>=1.5*n_eval(DEFAULT)",
                          "Y2": "chosen: solve(R)>=solve(D) and total ops <=0.80*D",
                          "Y3": "all-24: solve(R)>=solve(D) and total ops <=0.80*D",
                          "Y4": "0 false accepts in every deployed selection"},
           "decision": "SEARCH_PREMISE_FAILS if not Y0; else EFFICIENCY_COMPOUNDS_AT_FIXED_BUDGET "
                       "iff Y1-Y4; PARTIAL iff Y1,Y2.",
           "prediction": "recency fits ~3x more policies in B0. If the policy space is flat the "
                         "extra coverage changes nothing; that is the honest null.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim22_compound.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/prim5_policy_select.py")}}
    pp = freeze(OUT / "PRIM22_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    D, R = res_arms["DEFAULT"], res_arms["RECENCY"]
    Y0 = no_search["solve"] < max(D["solve"], R["solve"])
    Y1 = R["evaluated"] >= 1.5 * D["evaluated"]
    Y2 = R["solve"] >= D["solve"] and R["test_ops"] <= 0.80 * D["test_ops"]
    FD, FR = full_arms["DEFAULT"], full_arms["RECENCY"]
    Y3 = FR["solve"] >= FD["solve"] and FR["total_ops"] <= 0.80 * FD["total_ops"]
    Y4 = all(v["false_accepts"] == 0 for v in
             (D, R, FD, FR, no_search))
    F = {"Y0": bool(Y0), "Y1": bool(Y1), "Y2": bool(Y2), "Y3": bool(Y3), "Y4": bool(Y4)}
    v = ("SEARCH_PREMISE_FAILS" if not Y0 else
         "EFFICIENCY_COMPOUNDS_AT_FIXED_BUDGET" if all(F.values()) else
         "PARTIAL" if (Y1 and Y2) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim22.compound.v2", "status_line": STATUS,
           "study_id": pre["study_id"], "attempt": 2, "prereg_sha256": sha,
           "rfc3161_verified": ts_ok,
           "b0_ops": b0, "budget_arms": res_arms, "full_arms": full_arms,
           "no_search": no_search,
           "same_policy_chosen": D["policy"] == R["policy"],
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM22_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM22_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim22.rows.v1", "seeds": seeds, "dev_seeds": dev_seeds,
         "test_seeds": test_seeds, "protected": [list(c) for c in PROTECTED],
         "dev_cost": dev_cost, "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "B0", round(b0, 1))
    for a in ("DEFAULT", "RECENCY"):
        x = res_arms[a]
        print(f"BUDGET {a:8s} eval {x['evaluated']:2d} search {x['search_ops']:8.1f} "
              f"solve {x['solve']:.3f} test_ops {x['test_ops']:8.1f} total {x['total_ops']:8.1f} "
              f"policy {x['policy'][0]}@{x['policy'][1]}")
    for a in ("DEFAULT", "RECENCY"):
        x = full_arms[a]
        print(f"FULL   {a:8s}              search {x['search_ops']:8.1f} solve {x['solve']:.3f} "
              f"test_ops {x['test_ops']:8.1f} policy {x['policy'][0]}@{x['policy'][1]}")
    print("NO_SEARCH", round(no_search["solve"], 3), round(no_search["test_ops"], 1),
          "same policy as budget:", D["policy"] == R["policy"])
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
