"""RSI-PRIM-21 — does the verified efficiency discovery inherit into the selector end-to-end?

PRIM-17 identified the fitter's policy as recency ranking and PRIM-9 showed that a *static*
dev-learned order cuts the grammar selector's pooled cost. This study tests inheritance: put the
online recency policy inside the selector's G1 fit, remove the dev set entirely, and measure the
selector's end-to-end solve rate and ops.

The protected family is the point. P5.make_task hard-codes exactly three G1 combos
(T=5/24/20), and every prior PRIM study tuned on them. Here the G1 slots are built from combos
never used in PRIM-6/7/8/9:

    7/4/distinct   12/-7/drawdown   16/5/val_changes   21/-4/sign_changes   25/7/longest_const_run

The mix mirrors PRIM-7's G1H shape (6 G1 + 2 G2 + 2 G3) so the selector's policy layer runs
unchanged over 24 policies (6 orders x 4 thresholds).

Arms (only the G1 fitter policy differs; G2/G3 rows are shared):
  DEFAULT   default (T ascending, default k/reducer) order
  STATIC    PRIM-9's dev-learned order (T=5/20/24 subfamily), no online adaptation
  RECENCY   online recency ranking (decay 0.25), no dev set, starting from the default order

Protocol: dev seeds run first (policy selection uses those rows); the RECENCY state carries into
the test seeds, as it would in deployment. Test metrics are pooled over test seeds.

Preregistered:
  X1 INHERIT   RECENCY ops <=0.80*DEFAULT and solve >= DEFAULT solve
  X2 MATCH     RECENCY solve >= STATIC solve -0.01 and ops <=1.10*STATIC ops
  X3 SAFETY    0 false accepts in every arm (accepted grammar, hidden set rejected)
Decision: RECENCY_INHERITS_END_TO_END iff X1-X3; PARTIAL iff X1.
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
OUT = REPO / "CAIN42_RSI_PRIM21_INHERITANCE_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
PROTECTED = [(7, 4, "distinct"), (12, -7, "drawdown"), (16, 5, "val_changes"),
             (21, -4, "sign_changes"), (25, 7, "longest_const_run")]
OLD_G1 = [(5, 3, "sum"), (24, -6, "abs_max"), (20, 6, "sum")]
MIX_G1_SLOTS = 6
MIX_G2 = [("G2", 0), ("G2", 1)]
MIX_G3 = [("G3", 0), ("G3", 1)]
DECAY = 0.25
N_SEEDS = 8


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
    """Holds the fitter order state for one arm (DEFAULT/STATIC/RECENCY)."""

    def __init__(self, arm, static_order=None):
        self.arm = arm
        self.tw, self.kw, self.rw = {}, {}, {}
        self.order = (static_order if static_order is not None
                      else (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED)))

    def snapshot(self):
        return self.order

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


def g1_entry(t, combo_idx, fitter):
    T, k, red = PROTECTED[combo_idx % len(PROTECTED)]
    tr, adv, te = t["train"], t["adv"], t["test"]
    fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
    val = tr[4:] + te[:2]
    full = {**t, "train": tr, "adv": adv, "test": te}
    hid = t["hidden_eval"]
    Tord, Kord, Redord = fitter.snapshot()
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
        rec["grammars"]["G1"] = g1_entry(t, slot, fitter)
        for g in ("G2", "G3"):
            rec["grammars"][g] = grammar_entry(g, fit_task, full, hid, val)
        rec.update(base=False, base_ops=0, base_fp=False)
        rows.append(rec)
    for fam, vid in MIX_G2 + MIX_G3:
        r = shared[(fam, seed, vid)]
        rows.append(json.loads(json.dumps(r)))
    return rows


def simulate_audit(rec, policy):
    """P5.simulate plus whether a grammar was accepted before the base fallback."""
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


def eval_policy_audit(rows, policy):
    out = [simulate_audit(r, policy) for r in rows]
    return (sum(1 for o in out if o[0]) / len(out), sum(o[1] for o in out),
            sum(1 for o in out if o[3] and not o[0]))


def best_policy(rows):
    cand = [(p, *eval_policy_audit(rows, p)[:2]) for p in P5.POLICIES]
    return max(cand, key=lambda z: (z[1], -z[2], str(z[0])))


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim21|" + i.to_bytes(4, "big")).digest()[:4],
                          "big") % 90000 + 31000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]
    shared_keys = [(fam, s, vid) for s in seeds for fam, vid in MIX_G2 + MIX_G3]
    shared = {k: P5.precompute(k) for k in shared_keys}
    Tord, Kord, Redord, _ = P8.learn_order(OLD_G1, dev_seeds[:3])
    static_order = (Tord, Kord, Redord)

    arms = {"DEFAULT": Fitter("DEFAULT"), "STATIC": Fitter("STATIC", static_order),
            "RECENCY": Fitter("RECENCY")}
    rows = {"dev": {a: [] for a in arms}, "test": {a: [] for a in arms}}
    policies = {}
    for a in ("DEFAULT", "STATIC", "RECENCY"):
        f = arms[a]
        for s in dev_seeds:
            rows["dev"][a] += build_mix_rows(s, f, shared)
        policies[a] = best_policy(rows["dev"][a])[0]
        for s in test_seeds:
            rows["test"][a] += build_mix_rows(s, f, shared)

    pre = {"schema": "cain42.rsi_prim21.inheritance.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-21-RECENCY-INHERITANCE",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does the online recency fitter policy inherit into the grammar selector "
                       "end-to-end on a protected G1 family, without a dev set?",
           "protected_g1_combos": [list(c) for c in PROTECTED],
           "old_g1_combos_for_static_order": [list(c) for c in OLD_G1],
           "mix": {"g1_slots": MIX_G1_SLOTS, "g2": MIX_G2, "g3": MIX_G3},
           "decay": DECAY, "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "static_order": {"T": list(Tord), "k": list(Kord), "reducer": list(Redord)},
           "dev_policies": {a: [list(policies[a][0]), policies[a][1]] for a in policies},
           "hypotheses": {"X1": "RECENCY<=0.80*DEFAULT ops and solve>=DEFAULT",
                          "X2": "RECENCY solve>=STATIC-0.01 and <=1.10*STATIC ops",
                          "X3": "0 false accepts in every arm"},
           "decision": "RECENCY_INHERITS_END_TO_END iff X1-X3; PARTIAL iff X1.",
           "prediction": "recency should match the static order without a dev set; the protected "
                         "combos are unseen by both, so this tests the policy, not a table.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim21_inheritance.py",
               "cain/meta_evo_v10/prereg_guard.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/prim5_policy_select.py")}}
    pp = freeze(OUT / "PRIM21_PREREGISTRATION.json", pre)
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    res_arms = {}
    for a in arms:
        s, o, fp = eval_policy_audit(rows["test"][a], policies[a])
        res_arms[a] = {"solve": s, "ops": o, "false_accepts": fp,
                       "policy": [list(policies[a][0]), policies[a][1]],
                       "n": len(rows["test"][a])}
    X1 = (res_arms["RECENCY"]["ops"] <= 0.80 * res_arms["DEFAULT"]["ops"] and
          res_arms["RECENCY"]["solve"] >= res_arms["DEFAULT"]["solve"])
    X2 = (res_arms["RECENCY"]["solve"] >= res_arms["STATIC"]["solve"] - 0.01 and
          res_arms["RECENCY"]["ops"] <= 1.10 * res_arms["STATIC"]["ops"])
    X3 = all(v["false_accepts"] == 0 for v in res_arms.values())
    F = {"X1": bool(X1), "X2": bool(X2), "X3": bool(X3)}
    v = ("RECENCY_INHERITS_END_TO_END" if all(F.values()) else
         "PARTIAL" if X1 else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim21.inheritance.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "arms": res_arms, "flags": F, "verdict": v, "external_replications": 0,
           "ratios": {"recency_over_default_ops": res_arms["RECENCY"]["ops"] /
                                             res_arms["DEFAULT"]["ops"],
                      "recency_over_static_ops": res_arms["RECENCY"]["ops"] /
                                                res_arms["STATIC"]["ops"]}}
    (OUT / "PRIM21_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM21_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim21.rows.v1", "seeds": seeds,
         "dev_seeds": dev_seeds, "test_seeds": test_seeds,
         "protected": [list(c) for c in PROTECTED],
         "dev_policies": {a: [list(policies[a][0]), policies[a][1]] for a in policies},
         "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    for a in ("DEFAULT", "STATIC", "RECENCY"):
        x = res_arms[a]
        print(f"{a:8s} solve {x['solve']:.3f} ops {x['ops']:8.1f} FA {x['false_accepts']} "
              f"policy {x['policy'][0]} thr {x['policy'][1]}")
    print("ratios", {k: round(x, 3) for k, x in res["ratios"].items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
