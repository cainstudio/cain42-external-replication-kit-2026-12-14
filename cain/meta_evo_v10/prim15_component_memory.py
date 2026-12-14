"""RSI-PRIM-15 — per-component forgetting horizons on a staggered shift.

PRIM-11..14 established that forgetting helps and that one rate (0.6) is stable across families,
learners, stream lengths and shift dynamics. All of it used ONE horizon for all three components.
But the fitter is not symmetric:

  fit_order   for T in Tord:        # a wrong T costs ~|Red|*|K| = 11*12 combos
                for rn in Redord:   # a wrong reducer costs ~|K| = 12 combos
                  for k in Kord:    # a wrong k costs 1 combo

So a T error is ~130x more expensive than a k error. A single horizon cannot be optimal for
both: T should be remembered long (its prior is valuable and stable), k can be forgotten fast
(re-identifying it is nearly free).

Test stream (staggered shift, 4 phases x 12 tasks):
  P1  T 14/18, k +-2, red sum/abs_max
  P2  T 14/18, k +-2, red max/last      <-- only the reducer changes (cheap component)
  P3  T 14/18, k +-5, red max/last      <-- k changes
  P4  T 9/22,  k +-5, red max/last      <-- T changes (expensive component)

Arms: PER_COMP (learned vector), UNIFORM_0.6 (PRIM-11..14 winner), UNIFORM_BEST, NO_FORGET,
PHASE_RESET, DEFAULT. Primary endpoint: mean ops over P2-P4 (all post-first-shift tasks).

Preregistered:
  P1 PREMISE    best dev per-component vector beats best dev uniform vector by >=10%
  P2 TEST_GAIN  learned vector P2-P4 ops <=0.95*UNIFORM_0.6 P2-P4 ops
  P3 MECHANISM  learned vector P2 ops < UNIFORM_0.6 P2 ops (retained T pays at a reducer-only shift)
  P4 SAFETY     solve >= UNIFORM_0.6 and 0 false accepts
Decision: COMPONENT_HORIZONS_SUPPORTED iff P1-P4; PARTIAL iff P2,P4.
Predicted asymmetry: d_T > d_k (remember the expensive component, forget the cheap one).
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

OUT = REPO / "CAIN42_RSI_PRIM15_COMPONENT_MEMORY_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
P1 = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
P2 = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("max", "last")]
P3 = [(T, k, r) for T in (14, 18) for k in (5, -5) for r in ("max", "last")]
P4 = [(T, k, r) for T in (9, 22) for k in (5, -5) for r in ("max", "last")]
PHASES = (P1, P2, P3, P4)
BLOCK = 12
DECAYS = (1.0, 0.9, 0.7, 0.5)
REPS = 2


def cycle(xs, n):
    return [xs[i % len(xs)] for i in range(n)]


def stream():
    return [c for ph in PHASES for c in cycle(ph, BLOCK)]


def draw_seeds(beacon_bytes, tag, n):
    out, i = [], 0
    while len(out) < n:
        s = int.from_bytes(hashlib.sha256(beacon_bytes + b"|prim15|" + tag.encode() +
                                          b"|" + str(i).encode()).digest()[:4], "big")
        s = s % 90000 + 24000
        if s not in out:
            out.append(s)
        i += 1
    return out


def run(stream_, spos, dec=(1.0, 1.0, 1.0), mode="PER_COMP"):
    """dec = (dT, dK, dR). PHASE_RESET clears weights at every block boundary."""
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    rows = []
    for j, (T, k, r) in enumerate(stream_):
        ph = j // BLOCK
        if mode == "PHASE_RESET" and j % BLOCK == 0 and j > 0:
            tw, kw, rw = {}, {}, {}
            order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
        for s in spos[j]:
            t, _ = I4.build(T, k, r, s)
            used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
            p, ops = P8.fit_order(t, order[0], order[1], order[2])
            ok, oo = P8.score(t, p, ops)
            rows.append({"pos": j, "phase": ph, "combo": [T, k, r], "seed": s,
                         "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "order_used": used, "mode": mode, "dec": list(dec)})
            if p is None:
                continue
            dT, dK, dR = dec
            for d, w in ((dT, tw), (dK, kw), (dR, rw)):
                if d < 1.0:
                    for key in list(w):
                        w[key] *= d
            tw[p[0]] = tw.get(p[0], 0) + 1
            kw[p[1]] = kw.get(p[1], 0) + 1
            rw[p[2]] = rw.get(p[2], 0) + 1
            order = P10.order_from_weights(tw, kw, rw)
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def metrics(rows):
    out = {"by_phase": {}, "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"]),
           "solve": sum(1 for r in rows if r["solve"]) / len(rows)}
    post = [r for r in rows if r["phase"] >= 1]
    out["post"] = mean([r["ops"] for r in post])
    out["overall"] = mean([r["ops"] for r in rows])
    for ph in range(4):
        rr = [r for r in rows if r["phase"] == ph]
        out["by_phase"][str(ph)] = {"ops": mean([r["ops"] for r in rr]),
                                    "solve": sum(1 for r in rr if r["solve"]) / len(rr)}
    return out


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    stream_ = stream()
    n = len(stream_)
    dev_spos = [[draw_seeds(bb, f"dev{r}", n)[j] for r in range(REPS)] for j in range(n)]
    test_spos = [[draw_seeds(bb, f"test{r}", n)[j] for r in range(REPS)] for j in range(n)]

    grid = [(a, b, c) for a in DECAYS for b in DECAYS for c in DECAYS]
    dev = {v: metrics(run(stream_, dev_spos, v, "PER_COMP")) for v in grid}
    uniform = {d: dev[(d, d, d)] for d in DECAYS}
    best_vec = min(grid, key=lambda v: dev[v]["post"])
    best_uni = min(DECAYS, key=lambda d: uniform[d]["post"])
    premise = uniform[best_uni]["post"] > 0

    pre = {"schema": "cain42.rsi_prim15.component_memory.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-15-COMPONENT-HORIZONS",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Does the fitter need per-component forgetting horizons, given that a "
                       "wrong T costs ~130x more than a wrong k?",
           "phases": {"P1": P1, "P2": P2, "P3": P3, "P4": P4}, "block": BLOCK,
           "decay_grid": list(DECAYS), "n_vectors": len(grid), "reps": REPS,
           "dev_stream_combos": [list(c) for c in stream_],
           "dev_seeds": dev_spos, "test_seeds": test_spos,
           "dev_best_vector": list(best_vec), "dev_best_uniform": best_uni,
           "dev_metrics_best_vector": dev[best_vec], "dev_metrics_uniform": uniform,
           "cost_model": {"T_error_combos": 132, "reducer_error_combos": 12, "k_error_combos": 1},
           "hypotheses": {
               "P1": "best dev per-component vector beats best dev uniform by >=10% on post",
               "P2": "learned vector test post <=0.95*UNIFORM_0.6 test post",
               "P3": "learned vector P2 ops < UNIFORM_0.6 P2 ops",
               "P4": "solve >= UNIFORM_0.6 and 0 false accepts"},
           "decision": "COMPONENT_HORIZONS_SUPPORTED iff P1-P4; PARTIAL iff P2,P4.",
           "prediction": "d_T > d_k: remember the expensive component, forget the cheap one.",
           "primary_endpoint": "mean ops/task over phases P2-P4",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim15_component_memory.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM15_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    arms = {
        "PER_COMP": run(stream_, test_spos, best_vec, "PER_COMP"),
        "UNIFORM_0.6": run(stream_, test_spos, (0.6, 0.6, 0.6), "PER_COMP"),
        "UNIFORM_BEST": run(stream_, test_spos, (best_uni,) * 3, "PER_COMP"),
        "NO_FORGET": run(stream_, test_spos, (1.0, 1.0, 1.0), "PER_COMP"),
        "PHASE_RESET": run(stream_, test_spos, (1.0, 1.0, 1.0), "PHASE_RESET"),
        "DEFAULT": run(stream_, test_spos, (1.0, 1.0, 1.0), "DEFAULT"),
    }
    m = {a: metrics(r) for a, r in arms.items()}
    P1ok = premise and dev[best_vec]["post"] <= 0.90 * uniform[best_uni]["post"]
    P2ok = m["PER_COMP"]["post"] <= 0.95 * m["UNIFORM_0.6"]["post"]
    P3ok = m["PER_COMP"]["by_phase"]["1"]["ops"] < m["UNIFORM_0.6"]["by_phase"]["1"]["ops"]
    P4ok = (m["PER_COMP"]["solve"] >= m["UNIFORM_0.6"]["solve"] and
            m["PER_COMP"]["visible_only"] == 0)
    F = {"P1": bool(P1ok), "P2": bool(P2ok), "P3": bool(P3ok), "P4": bool(P4ok)}
    v = ("COMPONENT_HORIZONS_SUPPORTED" if all(F.values()) else
         "PARTIAL" if (P2ok and P4ok) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim15.component_memory.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "learned_vector": list(best_vec), "best_uniform": best_uni,
           "dev_best_vector_post": dev[best_vec]["post"],
           "dev_best_uniform_post": uniform[best_uni]["post"],
           "asymmetry_dT_gt_dk": bool(best_vec[0] > best_vec[1]),
           "arms": m, "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM15_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM15_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim15.rows.v1",
         "stream": [list(c) for c in stream_],
         "dev_seeds": dev_spos, "test_seeds": test_spos,
         "dev_rows": {str(v_): dev[v_] for v_ in grid},
         "arms": arms}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "vector", best_vec, "uniform", best_uni)
    print("dev post: vector", round(dev[best_vec]["post"], 1),
          "uniform", round(uniform[best_uni]["post"], 1))
    for a in ("PER_COMP", "UNIFORM_0.6", "UNIFORM_BEST", "NO_FORGET", "PHASE_RESET", "DEFAULT"):
        print(f"{a:13s} post {m[a]['post']:7.1f}  phases",
              [round(m[a]["by_phase"][str(p)]["ops"], 1) for p in range(4)],
              "solve", round(m[a]["solve"], 3))
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
