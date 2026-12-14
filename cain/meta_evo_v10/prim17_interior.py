"""RSI-PRIM-17 — locate the interior optimum instead of assuming it.

PRIM-16 showed every earlier "learned" rate was the minimum of its grid, so the decay constant was
never actually identified. This study extends the grid downward to 0.02 and adds an explicit
NO_MEMORY arm (weights cleared before every fit -> always the default order), then tests whether
the located optimum transfers across three stream structures.

  grid: 0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50   + NO_MEMORY

Streams (96 tasks, 2 seeds/position):
  S1  one shift      X 48 | Y 48
  S2  four phases    reducer-only, then k, then T (PRIM-15 staggered)
  S3  sixteen shifts X,Y,X,Y,... (6-task segments)

Dev = S1. Held-out = S1 (fresh seeds), S2, S3.

Preregistered:
  K1 INTERIOR   dev minimum is not one of the two lowest grid values nor the highest, and
                cost(d*) <=0.90*cost(NO_MEMORY)
  K2 TRANSFER   dev d* <=1.10*the held-out best on S1/S2/S3
  K3 GAIN       dev cost(d*) <=0.95*cost(0.6)
  K4 SAFETY     solve >=0.95 and 0 false accepts at d* on every stream
Decision: INTERIOR_OPTIMUM_IDENTIFIED iff K1-K4; PARTIAL iff K2,K3.
Prediction (from PRIM-16): an interior minimum in (0.02,0.3), worse for NO_MEMORY.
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
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM17_INTERIOR_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
X = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
Y = [(T, k, r) for T in (9, 22) for k in (5, -5) for r in ("max", "last")]
Z1 = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
Z2 = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("max", "last")]
Z3 = [(T, k, r) for T in (14, 18) for k in (5, -5) for r in ("max", "last")]
Z4 = [(T, k, r) for T in (9, 22) for k in (5, -5) for r in ("max", "last")]
DECAYS = (0.02, 0.05, 0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50)
N = 96
REPS = 2


def cycle(xs, n):
    return [xs[i % len(xs)] for i in range(n)]


def make_stream(kind):
    if kind == "S1":
        return cycle(X, 48) + cycle(Y, 48)
    if kind == "S2":
        return cycle(Z1, 12) + cycle(Z2, 12) + cycle(Z3, 12) + cycle(Z4, 12)
    if kind == "S3":
        out = []
        for i in range(16):
            out += cycle((X, Y)[i % 2], 6)
        return out
    raise ValueError(kind)


def draw_seeds(bb, tag, n):
    out, i = [], 0
    while len(out) < n:
        h = int.from_bytes(hashlib.sha256(bb + b"|prim17|" + tag.encode() +
                                          b"|" + str(i).encode()).digest()[:4], "big")
        h = h % 90000 + 26000
        if h not in out:
            out.append(h)
        i += 1
    return out


def spos_for(bb, tag, n):
    reps = [draw_seeds(bb, f"{tag}r{r}", n) for r in range(REPS)]
    return [[reps[r][j] for r in range(REPS)] for j in range(n)]


def run(stream, spos, decay):
    """decay=None -> NO_MEMORY (default order every fit, weights never used)."""
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    rows = []
    for j, (T, k, r) in enumerate(stream):
        for s in spos[j]:
            t, _ = I4.build(T, k, r, s)
            used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
            p, ops = P8.fit_order(t, order[0], order[1], order[2])
            ok, oo = P8.score(t, p, ops)
            rows.append({"pos": j, "combo": [T, k, r], "seed": s,
                         "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "order_used": used, "decay": decay})
            if p is None:
                continue
            if decay is None:
                continue  # weights never accumulate: order stays default
            if decay < 1.0:
                for d in (tw, kw, rw):
                    for key in list(d):
                        d[key] *= decay
            tw[p[0]] = tw.get(p[0], 0) + 1
            kw[p[1]] = kw.get(p[1], 0) + 1
            rw[p[2]] = rw.get(p[2], 0) + 1
            order = P10.order_from_weights(tw, kw, rw)
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def metrics(rows, n=N):
    return {"ops": mean([r["ops"] for r in rows]),
            "ops_last24": mean([r["ops"] for r in rows if r["pos"] >= n - 12]),
            "solve": sum(1 for r in rows if r["solve"]) / len(rows),
            "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    kinds = ("S1", "S2", "S3")
    dev_stream = make_stream("S1")
    dev_sp = spos_for(bb, "devS1", N)
    test_sp = {k: spos_for(bb, f"test{k}", N) for k in kinds}
    test_stream = {k: make_stream(k) for k in kinds}

    dev_rows = {d: run(dev_stream, dev_sp, d) for d in DECAYS}
    dev_no = run(dev_stream, dev_sp, None)
    dev_m = {d: metrics(dev_rows[d]) for d in DECAYS}
    dev_no_m = metrics(dev_no)
    d_star = min(DECAYS, key=lambda d: dev_m[d]["ops"])

    pre = {"schema": "cain42.rsi_prim17.interior.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-17-INTERIOR-OPTIMUM",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Where is the interior optimum of the forgetting rate, given that every "
                       "previous value was the floor of its grid?",
           "families": {"X": X, "Y": Y, "stagger": [Z1, Z2, Z3, Z4]},
           "streams": {"S1": "one shift", "S2": "staggered reducer->k->T", "S3": "16 shifts"},
           "stream_length": N, "reps": REPS, "decays": list(DECAYS),
           "no_memory": "weights cleared every fit -> default order",
           "dev_stream": [list(c) for c in dev_stream],
           "dev_seeds": dev_sp, "test_seeds": {k: test_sp[k] for k in kinds},
           "dev_metrics": {str(d): dev_m[d] for d in DECAYS},
           "dev_no_memory": dev_no_m, "dev_best_decay": d_star,
           "hypotheses": {"K1": "interior dev minimum (not 2 lowest, not highest) and "
                                "cost(d*)<=0.90*cost(NO_MEMORY)",
                          "K2": "d* <=1.10*held-out best on S1/S2/S3",
                          "K3": "dev cost(d*) <=0.95*cost(0.6)",
                          "K4": "solve>=0.95 and 0 false accepts at d* on every stream"},
           "decision": "INTERIOR_OPTIMUM_IDENTIFIED iff K1-K4; PARTIAL iff K2,K3.",
           "prediction": "interior minimum in (0.02,0.3); NO_MEMORY clearly worse.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim17_interior.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM17_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    test_m, test_no, held_rows = {}, {}, {}
    for k in kinds:
        held_rows[k] = {"grid": {}, "no_memory": run(test_stream[k], test_sp[k], None)}
        for d in DECAYS:
            held_rows[k]["grid"][str(d)] = run(test_stream[k], test_sp[k], d)
        test_m[k] = {d: metrics(held_rows[k]["grid"][str(d)]) for d in DECAYS}
        test_no[k] = metrics(held_rows[k]["no_memory"])

    order = list(DECAYS)
    interior = d_star not in order[:2] and d_star != order[-1]
    K1 = bool(interior and dev_m[d_star]["ops"] <= 0.90 * dev_no_m["ops"])
    K2 = all(test_m[k][d_star]["ops"] <=
             1.10 * min([test_m[k][d]["ops"] for d in DECAYS] + [test_no[k]["ops"]])
             for k in kinds)
    K3 = dev_m[d_star]["ops"] <= 0.95 * dev_m[0.50]["ops"]
    K4 = all(test_m[k][d_star]["solve"] >= 0.95 and test_m[k][d_star]["visible_only"] == 0
             for k in kinds)
    F = {"K1": bool(K1), "K2": bool(K2), "K3": bool(K3), "K4": bool(K4)}
    v = ("INTERIOR_OPTIMUM_IDENTIFIED" if all(F.values()) else
         "PARTIAL" if (K2 and K3) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim17.interior.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "dev_best_decay": d_star, "dev_metrics": {str(d): dev_m[d] for d in DECAYS},
           "dev_no_memory": dev_no_m,
           "heldout": {k: {"grid": {str(d): test_m[k][d] for d in DECAYS},
                           "no_memory": test_no[k],
                           "best": min(DECAYS, key=lambda d: test_m[k][d]["ops"])}
                       for k in kinds},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM17_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM17_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim17.rows.v1",
         "dev_stream": [list(c) for c in dev_stream],
         "streams": {k: [list(c) for c in test_stream[k]] for k in kinds},
         "dev_seeds": dev_sp, "test_seeds": {k: test_sp[k] for k in kinds},
         "dev_rows": {str(d): dev_rows[d] for d in DECAYS}, "dev_no_memory": dev_no,
         "test_rows": {k: held_rows[k]["grid"] for k in kinds},
         "test_no_memory": {k: held_rows[k]["no_memory"] for k in kinds}},
        indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "d*", d_star)
    print("dev", {d: round(dev_m[d]["ops"], 1) for d in DECAYS},
          "NO_MEMORY", round(dev_no_m["ops"], 1))
    for k in kinds:
        print(f"{k} best {res['heldout'][k]['best']}",
              {d: round(test_m[k][d]["ops"], 1) for d in DECAYS},
              "NO_MEMORY", round(test_no[k]["ops"], 1))
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
