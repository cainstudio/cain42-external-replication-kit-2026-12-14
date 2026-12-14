"""RSI-PRIM-16 — turn the fixed forgetting constant into a self-tuning rule.

PRIM-15's negative result left one concrete observation: on a 4-phase staggered stream the best
uniform decay was 0.5 (the grid edge), while PRIM-14's single-shift stream selected 0.6. So the
optimal rate appears to respond to SHIFT FREQUENCY, not stream length. PRIM-14 tested length;
this tests rate-of-change.

Streams of 96 tasks with s alternating segments between two families:

  X = T 14/18, k +-2, red sum/abs_max      Y = T 9/22, k +-5, red max/last

  s in {1, 2, 4, 8, 16}   dev    (learn d* per shift count, fit d*(log s))
  s in {3, 6, 12}         test   (predicted rate vs the true grid-best rate)

Decay grid {0.3,0.4,0.5,0.6,0.7,0.8,0.9,0.95,1.0}. Rule: least-squares line of d* on log2(s),
fitted on dev only, clipped to [0.2, 1.0].

Preregistered:
  H1 MONOTONE   d* non-increasing in s, Pearson r(d*, log2 s) <= -0.70, >=3 distinct values
  H2 PREDICT    for every held-out s, cost(predicted rate) <=1.10*min-grid cost
  H3 RULE_WINS  on the highest-frequency dev stream, cost(d*) <=0.80*cost(0.6)
  H4 SAFETY     solve >=0.95 and 0 false accepts in every predicted arm
Decision: SHIFT_RATE_RULE iff H1-H4; PARTIAL iff H2,H3.
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import sys
import time

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM16_SHIFT_RATE_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
X = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
Y = [(T, k, r) for T in (9, 22) for k in (5, -5) for r in ("max", "last")]
DECAYS = (0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9, 0.95, 1.0)
DEV_SHIFTS = (1, 2, 4, 8, 16)
TEST_SHIFTS = (3, 6, 12)
N = 96
REPS = 2


def cycle(xs, n):
    return [xs[i % len(xs)] for i in range(n)]


def make_stream(s, n=N):
    seg = n // s
    out = []
    for i in range(s):
        out += cycle((X, Y)[i % 2], seg)
    return out


def draw_seeds(beacon_bytes, tag, n):
    out, i = [], 0
    while len(out) < n:
        h = int.from_bytes(hashlib.sha256(beacon_bytes + b"|prim16|" + tag.encode() +
                                          b"|" + str(i).encode()).digest()[:4], "big")
        h = h % 90000 + 25000
        if h not in out:
            out.append(h)
        i += 1
    return out


def spos_for(beacon_bytes, tag, n):
    reps = [draw_seeds(beacon_bytes, f"{tag}r{r}", n) for r in range(REPS)]
    return [[reps[r][j] for r in range(REPS)] for j in range(n)]


def run(stream, spos, decay):
    tw, kw, rw = {}, {}, {}
    order = (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    rows = []
    for j, (T, k, r) in enumerate(stream):
        for s in spos[j]:
            t, _ = I4.build(T, k, r, s)
            used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
            p, ops = P8.fit_order(t, order[0], order[1], order[2])
            ok, oo = P8.score(t, p, ops)
            rows.append({"pos": j, "combo": [T, k, r],
                         "seed": s, "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "order_used": used, "decay": decay})
            if p is None:
                continue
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


def fit_rule(points):
    """Least squares of d* on log2(s), clipped to [0.2, 1.0]."""
    xs = [math.log2(s) for s, _ in points]
    ys = [d for _, d in points]
    mx, my = mean(xs), mean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    b = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den if den else 0.0
    a = my - b * mx
    return a, b


def predict(a, b, s):
    return max(0.2, min(1.0, a + b * math.log2(s)))


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    dev_s = {s: make_stream(s) for s in DEV_SHIFTS}
    test_s = {s: make_stream(s) for s in TEST_SHIFTS}
    dev_sp = {s: spos_for(bb, f"dev{s}", N) for s in DEV_SHIFTS}
    test_sp = {s: spos_for(bb, f"test{s}", N) for s in TEST_SHIFTS}

    dev_rows = {s: {d: run(dev_s[s], dev_sp[s], d) for d in DECAYS} for s in DEV_SHIFTS}
    dev_grid = {s: {d: metrics(dev_rows[s][d]) for d in DECAYS} for s in DEV_SHIFTS}
    dev_best = {s: min(DECAYS, key=lambda d: dev_grid[s][d]["ops"]) for s in DEV_SHIFTS}
    a, b = fit_rule([(s, dev_best[s]) for s in DEV_SHIFTS])

    pre = {"schema": "cain42.rsi_prim16.shift_rate.preregistration.v1",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-16-SHIFT-RATE-RULE",
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Is the optimal forgetting rate a monotone function of shift frequency, "
                       "and can a rule fitted on one set of shift counts predict held-out ones?",
           "families": {"X": X, "Y": Y}, "stream_length": N, "reps": REPS,
           "dev_shifts": list(DEV_SHIFTS), "test_shifts": list(TEST_SHIFTS),
           "decays": list(DECAYS),
           "dev_streams": {str(s): [list(c) for c in dev_s[s]] for s in DEV_SHIFTS},
           "dev_seeds": {str(s): dev_sp[s] for s in DEV_SHIFTS},
           "test_seeds": {str(s): test_sp[s] for s in TEST_SHIFTS},
           "dev_grid": {str(s): {str(d): dev_grid[s][d] for d in DECAYS} for s in DEV_SHIFTS},
           "dev_best_decay": {str(s): dev_best[s] for s in DEV_SHIFTS},
           "rule": {"a": a, "b": b, "form": "d*(s) = a + b*log2(s), clipped to [0.2,1.0]"},
           "predicted_heldout": {str(s): predict(a, b, s) for s in TEST_SHIFTS},
           "hypotheses": {"H1": "d* non-increasing in s, r(d*,log2 s)<=-0.70, >=3 distinct",
                          "H2": "held-out cost(predicted)<=1.10*min-grid cost",
                          "H3": "cost(d*)<=0.80*cost(0.6) on the highest-frequency dev stream",
                          "H4": "solve>=0.95 and 0 false accepts in every predicted arm"},
           "decision": "SHIFT_RATE_RULE iff H1-H4; PARTIAL iff H2,H3.",
           "prediction": "d* falls as shifts get more frequent; the linear-in-log rule predicts "
                         "the held-out shift counts within 10%.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim16_shift_rate.py",
               "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py",
               "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM16_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    # held-out evaluation: full grid + the predicted rate (continuous, may be off-grid)
    test_rows = {s: {d: run(test_s[s], test_sp[s], d) for d in DECAYS} for s in TEST_SHIFTS}
    test_grid = {s: {d: metrics(test_rows[s][d]) for d in DECAYS} for s in TEST_SHIFTS}
    pred_rows = {s: run(test_s[s], test_sp[s], predict(a, b, s)) for s in TEST_SHIFTS}
    test_best = {s: min(DECAYS, key=lambda d: test_grid[s][d]["ops"]) for s in TEST_SHIFTS}
    pred_m = {s: metrics(pred_rows[s]) for s in TEST_SHIFTS}

    ds = [dev_best[s] for s in DEV_SHIFTS]
    ls = [math.log2(s) for s in DEV_SHIFTS]
    H1 = (all(ds[i] >= ds[i + 1] - 1e-12 for i in range(len(ds) - 1)) and
          len(set(ds)) >= 3)
    if H1:
        mx, my = mean(ls), mean(ds)
        num = sum((x - mx) * (y - my) for x, y in zip(ls, ds))
        den = math.sqrt(sum((x - mx) ** 2 for x in ls) * sum((y - my) ** 2 for y in ds))
        H1 = bool((num / den if den else 0.0) <= -0.70)
    H2 = all(pred_m[s]["ops"] <= 1.10 * test_grid[s][test_best[s]]["ops"] for s in TEST_SHIFTS)
    H3 = dev_grid[max(DEV_SHIFTS)][dev_best[max(DEV_SHIFTS)]]["ops"] <= \
        0.80 * dev_grid[max(DEV_SHIFTS)][0.6]["ops"]
    H4 = all(pred_m[s]["solve"] >= 0.95 and pred_m[s]["visible_only"] == 0 for s in TEST_SHIFTS)
    F = {"H1": bool(H1), "H2": bool(H2), "H3": bool(H3), "H4": bool(H4)}
    v = ("SHIFT_RATE_RULE" if all(F.values()) else
         "PARTIAL" if (H2 and H3) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim16.shift_rate.v1", "status_line": STATUS,
           "study_id": pre["study_id"], "prereg_sha256": sha, "rfc3161_verified": ts_ok,
           "dev_best_decay": {str(s): dev_best[s] for s in DEV_SHIFTS},
           "rule": {"a": a, "b": b},
           "predicted_heldout": {str(s): predict(a, b, s) for s in TEST_SHIFTS},
           "test_grid": {str(s): {str(d): test_grid[s][d] for d in DECAYS} for s in TEST_SHIFTS},
           "test_best_decay": {str(s): test_best[s] for s in TEST_SHIFTS},
           "predicted_arm": {str(s): pred_m[s] for s in TEST_SHIFTS},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM16_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM16_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim16.rows.v1",
         "dev_streams": {str(s): [list(c) for c in dev_s[s]] for s in DEV_SHIFTS},
         "test_streams": {str(s): [list(c) for c in test_s[s]] for s in TEST_SHIFTS},
         "dev_seeds": {str(s): dev_sp[s] for s in DEV_SHIFTS},
         "test_seeds": {str(s): test_sp[s] for s in TEST_SHIFTS},
         "dev_rows": {str(s): {str(d): dev_rows[s][d] for d in DECAYS} for s in DEV_SHIFTS},
         "test_rows": {str(s): {str(d): test_rows[s][d] for d in DECAYS} for s in TEST_SHIFTS},
         "pred_rows": {str(s): pred_rows[s] for s in TEST_SHIFTS}}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok)
    print("dev best", {s: dev_best[s] for s in DEV_SHIFTS}, "rule a,b", round(a, 3), round(b, 3))
    for s in DEV_SHIFTS:
        print(f"  dev s={s:2d}", {d: round(dev_grid[s][d]["ops"], 1) for d in DECAYS})
    for s in TEST_SHIFTS:
        print(f"  test s={s:2d} pred {predict(a, b, s):.2f}",
              {d: round(test_grid[s][d]["ops"], 1) for d in DECAYS},
              "| pred ops", round(pred_m[s]["ops"], 1),
              "best", round(test_grid[s][test_best[s]]["ops"], 1))
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
