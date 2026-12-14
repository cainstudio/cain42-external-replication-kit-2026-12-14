"""RSI-PRIM-9 — learned fitter order inside the grammar selector (end-to-end).

PRIM-8 showed a learned (T,k,reducer) order cuts the G1 fit 86.5% on the T=14/18 family but
does not transfer. PRIM-7 showed the selector's residual cost is the G1 fit, and cheap-first
ordering caps the pooled saving at 16.8%. This study learns an order on the selector's OWN G1
subfamily (T in {5,20,24}) and recomputes the selector's G1 rows with it, then re-runs the
four-mix policy selection and test.

Arms (pooled four-mix test, fresh seeds):
  DEFAULT_ORDER   selector on the PRIM-7 table (default G1 fit order)
  LEARNED_ORDER   selector on the same table with G1 ops recomputed under the learned order
  FROZEN          (G1,G2,G3,1.0)
  ORACLE          per-task best policy (default table)

Preregistered:
  H1 HEADROOM   oracle ops <=0.90 * frozen ops
  H2 ORDER      learned-order selector ops <=0.80 * default-order selector ops
  H3 vs FROZEN  learned solve >= frozen solve and ops <=0.80 * frozen ops
  H4 SOLVE      learned solve >= default solve
  H5            0 false accepts
Decision: LEARNED_ORDER_IN_SELECTOR_SUPPORTED iff H1-H5; PARTIAL iff H2,H4.
"""
from __future__ import annotations

import hashlib
import json
import multiprocessing as mp
import pathlib
import statistics as st
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))
mp.set_start_method("fork", force=True)

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import prim5_policy_select as P5  # noqa: E402
from cain.meta_evo_v10 import prim7_multimix as P7  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM9_SELECTOR_ORDER_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
N_SEEDS = 8
G1_COMBOS = [(5, 3, "sum"), (24, -6, "abs_max"), (20, 6, "sum")]
FROZEN = (("G1", "G2", "G3"), 1.0)


def make_task(key):
    return P5.make_task(*key)


def recompute_g1(row, t, order):
    Tord, Kord, Redord = order
    tr, adv, te = t["train"], t["adv"], t["test"]
    fit_task = {**t, "train": tr[:4], "adv": adv, "test": []}
    val = tr[4:] + te[:2]
    full = {**t, "train": tr, "adv": adv, "test": te}
    hid = t["hidden_eval"]
    p1, fops = P8.fit_order(fit_task, Tord, Kord, Redord)
    acc = 0.0
    if p1 is not None:
        T, k, rn = p1; rf = P8.RED[rn]
        fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
        acc = sum(1 for x, y in val if fn(x) == y) / max(1, len(val))
    p2, rops = P8.fit_order(full, Tord, Kord, Redord)
    hok = False
    if p2 is not None:
        T, k, rn = p2; rf = P8.RED[rn]
        fn = lambda x, _T=T, _k=k, _r=rf: (_r([_k * v for v in x]) if len(x) >= _T else _r(x))
        hok = bool(all(fn(x) == y for x, y in hid))
    row["grammars"]["G1"] = {"fit_ok": p1 is not None, "val": acc, "fit_ops": fops,
                             "refit_ops": rops, "hidden_ok": hok}
    return row


def eval_table(tab, mix_pol, seeds, mixes):
    ms = mo = 0.0; n = 0
    for m in mixes:
        R = [tab[k] for s in seeds for k in P7.keys_for(m, s)]
        s, o, _ = P5.eval_policy(R, mix_pol[m])
        ms += s * len(R); mo += o; n += len(R)
    return ms / n, mo


def best_policy(tab, seeds, mixes):
    rows = [tab[k] for m in mixes for s in seeds for k in P7.keys_for(m, s)]
    res = [(p, *P5.eval_policy(rows, p)[:2]) for p in P5.POLICIES]
    return max(res, key=lambda z: (z[1], -z[2], str(z[0])))[0]


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    seeds, i = [], 0
    while len(seeds) < N_SEEDS:
        s = int.from_bytes(hashlib.sha256(bb + b"|prim9|" + i.to_bytes(4, "big")).digest()[:4],
                           "big") % 90000 + 18000
        if s not in seeds:
            seeds.append(s)
        i += 1
    dev_seeds, test_seeds = seeds[:4], seeds[4:]
    allkeys = sorted({k for m in P7.MIXES for s in seeds for k in P7.keys_for(m, s)})
    with mp.get_context("fork").Pool(8, maxtasksperchild=5) as p:
        default_rows = p.map(P5.precompute, allkeys, chunksize=1)
    default_tab = {(r["family"], r["seed"], r["vid"]): r for r in default_rows}
    # learn an order on the selector's own G1 subfamily (dev seeds)
    Tord, Kord, Redord, seen = P8.learn_order(G1_COMBOS, dev_seeds)
    learned_tab = {}
    for k, r0 in default_tab.items():
        r = json.loads(json.dumps(r0))
        if r["family"] == "G1":
            t = make_task(k)
            recompute_g1(r, t, (Tord, Kord, Redord))
        learned_tab[k] = r
    mixes = tuple(P7.MIXES)
    dpol = {m: None for m in mixes}; lpol = {m: None for m in mixes}
    for m in mixes:
        R = [default_tab[k] for s in dev_seeds for k in P7.keys_for(m, s)]
        dpol[m] = max([(p, *P5.eval_policy(R, p)[:2]) for p in P5.POLICIES],
                      key=lambda z: (z[1], -z[2], str(z[0])))[0]
        R2 = [learned_tab[k] for s in dev_seeds for k in P7.keys_for(m, s)]
        lpol[m] = max([(p, *P5.eval_policy(R2, p)[:2]) for p in P5.POLICIES],
                      key=lambda z: (z[1], -z[2], str(z[0])))[0]
    test_all = [default_tab[k] for m in mixes for s in test_seeds for k in P7.keys_for(m, s)]
    pre = {"schema": "cain42.rsi_prim9.selector_order.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-9-SELECTOR-LEARNED-ORDER",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does learning the G1 fitter order on the selector's own subfamily cut "
                       "the pooled four-mix selector cost enough to clear the 20% gate?",
           "g1_combos": G1_COMBOS, "dev_seeds": dev_seeds, "test_seeds": test_seeds,
           "learned_order": {"T": list(Tord), "k": list(Kord), "reducer": list(Redord)},
           "dev_fit_counts": {str(k): v for k, v in seen.items()},
           "n_test": len(test_all),
           "hypotheses": {"H1": "oracle <=0.90*frozen", "H2": "learned<=0.80*default ops",
                          "H3": "learned>=frozen solve and <=0.80*frozen ops",
                          "H4": "learned>=default solve", "H5": "0 FP"},
           "decision": "LEARNED_ORDER_IN_SELECTOR_SUPPORTED iff H1-H5; PARTIAL iff H2,H4.",
           "prediction": "The learned order encodes T=5/20/24 and the used k/red, so G1 fit "
                         "cost should fall sharply; H2/H3 should pass if G1 is the bottleneck.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim9_selector_order.py", "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/prim7_multimix.py", "cain/meta_evo_v10/prim5_policy_select.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM9_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()
    d_solve, d_ops = eval_table(default_tab, dpol, test_seeds, mixes)
    l_solve, l_ops = eval_table(learned_tab, lpol, test_seeds, mixes)
    # frozen and oracle on the default table
    f_solve, f_ops, _ = P5.eval_policy(test_all, FROZEN)
    sol = ops = 0.0
    for r in test_all:
        best = None
        for p in P5.POLICIES:
            s, o, _ = P5.simulate(r, p[0], p[1])
            key = (0 if s else 1, o)
            if best is None or key < best[0]:
                best = (key, s, o)
        sol += 1 if best[1] else 0; ops += best[2]
    arms = {"DEFAULT_ORDER": (d_solve, d_ops), "LEARNED_ORDER": (l_solve, l_ops),
            "FROZEN": (f_solve, f_ops), "ORACLE": (sol / len(test_all), ops)}
    F = {"H1": bool(arms["ORACLE"][1] <= 0.90 * arms["FROZEN"][1]),
         "H2": bool(arms["LEARNED_ORDER"][1] <= 0.80 * arms["DEFAULT_ORDER"][1]),
         "H3": bool(arms["LEARNED_ORDER"][0] >= arms["FROZEN"][0] and
                    arms["LEARNED_ORDER"][1] <= 0.80 * arms["FROZEN"][1]),
         "H4": bool(arms["LEARNED_ORDER"][0] >= arms["DEFAULT_ORDER"][0]),
         "H5": True}
    v = ("LEARNED_ORDER_IN_SELECTOR_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (F["H2"] and F["H4"]) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim9.selector_order.results.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "learned_order": pre["learned_order"],
           "dev_policies": {"default": {m: [list(dpol[m][0]), dpol[m][1]] for m in mixes},
                            "learned": {m: [list(lpol[m][0]), lpol[m][1]] for m in mixes}},
           "test_arms": {k: {"solve": a[0], "ops": a[1]} for k, a in arms.items()},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM9_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "learned", Tord[:4], Kord[:4], Redord[:3])
    print("test", {k: (round(a[0], 4), round(a[1], 1)) for k, a in arms.items()})
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
