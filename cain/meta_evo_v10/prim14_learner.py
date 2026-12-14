"""RSI-PRIM-14 (Attempt 2) — is the learned forgetting rate a property of the learner?

PRIM-12/13 learned decay 0.6 on this bandit and found it optimal across two abrupt shifts and
one gradual shift. Every test held the LEARNER fixed (exponential weight decay) and the stream
length fixed (48 tasks). Two questions remained open:

  1. LEARNER: a sliding-window learner keeps only the last W fits and counts their components
     (no decay at all). If the memory policy, not the exponential form, is what matters, the
     best window should match the best decay's cost.
  2. LENGTH: 24, 48 and 96 task streams. If the rate is a learner property it should stay
     adequate as the stream doubles and halves.

Attempt 1 was INVALID: one fixed seed per combo made every length the same 8 tasks repeated,
so the length statistic was a tautology (see ATTEMPT1_INVALID/NOTE.md). Attempt 2 draws a
distinct beacon seed for every stream position, so longer streams are genuinely different
samples and late tasks use unseen seeds. Gate G0 explicitly fails the study if the lengths
produce identical aggregates.

Arms per length: LEARNED_DECAY (d*), LEARNED_WINDOW (W*), NO_FORGET, DEFAULT, OFFLINE_A.

Preregistered:
  G0 NON_DEGENERATE  DEFAULT B_last8 differs across the three lengths (design is live)
  G1 WINDOW_EQUIV    WINDOW last8 <=1.15*LEARNED_DECAY last8 at every length
  G2 LENGTH_STABLE   LEARNED_DECAY last8 <=1.15*best-grid last8 at every length
  G3 HOME            LEARNED_DECAY A <=1.10*NO_FORGET A at every length
  G4                 0 false accepts
Decision: LEARNER_AGNOSTIC_RATE iff G0-G4; PARTIAL iff G0,G2,G3.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import time
from collections import deque

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import inv4_range as I4  # noqa: E402
from cain.meta_evo_v10 import prim8_learned_order as P8  # noqa: E402
from cain.meta_evo_v10 import prim10_online_order as P10  # noqa: E402

OUT = REPO / "CAIN42_RSI_PRIM14_LEARNER_2026-12-13"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
A = [(T, k, r) for T in (14, 18) for k in (2, -2) for r in ("sum", "abs_max")]
B = [(T, k, r) for T in (9, 22) for k in (3, -3) for r in ("sum", "abs_max")]
DECAYS = (1.0, 0.95, 0.9, 0.8, 0.6)
WINDOWS = (2, 3, 5, 8, 13, 21)
LENGTHS = (24, 48, 96)
REPS = 2
DEV_LEN = 48


def cycle(xs, n):
    return [xs[i % len(xs)] for i in range(n)]


def split(n):
    """First half A (home family), second half B (transfer family)."""
    h = n // 2
    return cycle(A, h), cycle(B, n - h)


def draw_seeds(beacon_bytes, tag, n):
    """n distinct seeds, derived from the public beacon; every stream position gets its own."""
    out, i = [], 0
    while len(out) < n:
        s = int.from_bytes(hashlib.sha256(beacon_bytes + b"|prim14b|" + tag.encode() +
                                          b"|" + str(i).encode()).digest()[:4], "big")
        s = s % 90000 + 23000
        if s not in out:
            out.append(s)
        i += 1
    return out


def run(stream, seeds_per_pos, mode, param=1.0, offline=None):
    tw, kw, rw = {}, {}, {}
    order = offline if mode == "OFFLINE_A" else (list(P8.T_GRID), list(P8.K_GRID), list(P8.RED))
    window = deque(maxlen=int(param) if mode == "WINDOW" else 1)
    rows = []
    phase_of = lambda j, n: "A" if j < n // 2 else "B"  # noqa: E731
    n = len(stream)
    for j, (T, k, r) in enumerate(stream):
        for s in seeds_per_pos[j]:
            t, _ = I4.build(T, k, r, s)
            used = [list(order[0][:4]), list(order[1][:4]), list(order[2][:3])]
            p, ops = P8.fit_order(t, order[0], order[1], order[2])
            ok, oo = P8.score(t, p, ops)
            rows.append({"pos": j, "phase": phase_of(j, n), "combo": [T, k, r], "seed": s,
                         "fit": list(p) if p else None, "solve": bool(ok), "ops": oo,
                         "order_used": used, "mode": mode, "param": param})
            if p is None or mode == "OFFLINE_A":
                continue
            if mode == "WINDOW":
                window.append(tuple(p))
                tw, kw, rw = {}, {}, {}
                for (a, b, c) in window:
                    tw[a] = tw.get(a, 0) + 1
                    kw[b] = kw.get(b, 0) + 1
                    rw[c] = rw.get(c, 0) + 1
            else:
                if mode == "DECAY" and param < 1.0:
                    for d in (tw, kw, rw):
                        for key in list(d):
                            d[key] *= param
                tw[p[0]] = tw.get(p[0], 0) + 1
                kw[p[1]] = kw.get(p[1], 0) + 1
                rw[p[2]] = rw.get(p[2], 0) + 1
            order = P10.order_from_weights(tw, kw, rw)
    return rows


def mean(xs):
    return sum(xs) / len(xs) if xs else 0.0


def metrics(rows):
    a = [r for r in rows if r["phase"] == "A"]
    b = [r for r in rows if r["phase"] == "B"]
    return {"A": mean([r["ops"] for r in a]), "B": mean([r["ops"] for r in b]),
            "B_last8": mean([r["ops"] for r in b[-8:]]),
            "solveA": sum(1 for r in a if r["solve"]) / len(a),
            "solveB": sum(1 for r in b if r["solve"]) / len(b),
            "visible_only": sum(1 for r in rows if r["fit"] and not r["solve"])}


def main():
    OUT.mkdir(exist_ok=True)
    beacon = get_drand_beacon()
    bb = bytes.fromhex(beacon["randomness"])
    # distinct seeds per position, per repetition; dev uses its own namespace
    dev_seeds = [(draw_seeds(bb, f"dev{r}", DEV_LEN)) for r in range(REPS)]
    dev_spos = [[dev_seeds[r][j] for r in range(REPS)] for j in range(DEV_LEN)]
    test_spos = {}
    for n in LENGTHS:
        rep = [draw_seeds(bb, f"test{n}r{r}", n) for r in range(REPS)]
        test_spos[n] = [[rep[r][j] for r in range(REPS)] for j in range(n)]
    Tord, Kord, Redord, _ = P8.learn_order(A, [s for pair in dev_spos for s in pair])
    offline = (Tord, Kord, Redord)
    dev_stream = list(split(DEV_LEN)[0]) + list(split(DEV_LEN)[1])

    dev_decay = {d: metrics(run(dev_stream, dev_spos, "DECAY", d)) for d in DECAYS}
    dev_window = {w: metrics(run(dev_stream, dev_spos, "WINDOW", w)) for w in WINDOWS}
    baseA = dev_decay[1.0]["A"]
    elig = [d for d in DECAYS if dev_decay[d]["A"] <= 1.10 * baseA]
    learned_decay = min(elig, key=lambda d: dev_decay[d]["B_last8"]) if elig else 1.0
    learned_window = min(WINDOWS, key=lambda w: dev_window[w]["B_last8"])
    pre = {"schema": "cain42.rsi_prim14.learner.preregistration.v2",
           "organization": "FIRME AI CORPORATION", "status_line": STATUS,
           "study_id": "RSI-PRIM-14-LEARNER-AGNOSTIC-RATE", "attempt": 2,
           "supersedes_invalid_attempt": {
               "sha256": hashlib.sha256(
                   (OUT / "ATTEMPT1_INVALID" / "PRIM14_PREREGISTRATION.json").read_bytes()
               ).hexdigest(),
               "defect": "fixed one seed per combo -> every length was the same 8 tasks repeated; "
                         "G2 passed vacuously"},
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "question": "Is the learned forgetting rate a property of exponential decay, or does "
                       "an unrelated memory mechanism and a different stream length recover the "
                       "same cost?",
           "dev_stream": {"A": A, "B": B, "length": DEV_LEN, "reps_per_position": REPS},
           "decays": list(DECAYS), "windows": list(WINDOWS), "lengths": list(LENGTHS),
           "dev_seeds": dev_seeds, "test_seeds": {str(n): draw_seeds(bb, f"test{n}r0", n)
                                                  for n in LENGTHS},
           "offline_A_order": [list(Tord), list(Kord), list(Redord)],
           "dev_decay_metrics": {str(d): dev_decay[d] for d in DECAYS},
           "dev_window_metrics": {str(w): dev_window[w] for w in WINDOWS},
           "learned_decay": learned_decay, "learned_window": learned_window,
           "hypotheses": {"G0": "DEFAULT B_last8 differs across lengths",
                          "G1": "WINDOW last8 <=1.15*LEARNED_DECAY last8 at every length",
                          "G2": "LEARNED_DECAY last8 <=1.15*best-grid last8 at every length",
                          "G3": "LEARNED_DECAY A <=1.10*NO_FORGET A at every length",
                          "G4": "0 false accepts"},
           "decision": "LEARNER_AGNOSTIC_RATE iff G0-G4; PARTIAL iff G0,G2,G3.",
           "prediction": "A short window (2-5 fits) should match decay 0.6; if 0.6 is a learner "
                         "artifact the window learner should beat it at some length, or the "
                         "optimum should drift with length.",
           "randomness_beacon": beacon,
           "code_hashes": {f: hashlib.sha256((REPO / f).read_bytes()).hexdigest() for f in (
               "cain/meta_evo_v10/prim14_learner.py", "cain/meta_evo_v10/prim10_online_order.py",
               "cain/meta_evo_v10/prim8_learned_order.py", "cain/meta_evo_v10/inv4_range.py")}}
    pp = OUT / "PRIM14_PREREGISTRATION.json"
    pp.write_text(json.dumps(pre, indent=1) + "\n")
    ts_ok, tsa = tsr_stamp(pp)
    sha = hashlib.sha256(pp.read_bytes()).hexdigest()

    rows, report = {}, {}
    for n in LENGTHS:
        A_, B_ = split(n)
        stream = list(A_) + list(B_)
        spos = test_spos[n]
        rows[n] = {"DECAY": {}, "WINDOW": {}, "DEFAULT": {}, "OFFLINE_A": {}}
        for d in DECAYS:
            rows[n]["DECAY"][str(d)] = run(stream, spos, "DECAY", d)
        for w in WINDOWS:
            rows[n]["WINDOW"][str(w)] = run(stream, spos, "WINDOW", w)
        rows[n]["DEFAULT"] = run(stream, spos, "DEFAULT")
        rows[n]["OFFLINE_A"] = run(stream, spos, "OFFLINE_A", offline=offline)
        dec = {d: metrics(rows[n]["DECAY"][str(d)]) for d in DECAYS}
        win = {w: metrics(rows[n]["WINDOW"][str(w)]) for w in WINDOWS}
        report[n] = {"decay": {str(d): dec[d] for d in DECAYS},
                     "window": {str(w): win[w] for w in WINDOWS},
                     "best_decay": min(DECAYS, key=lambda d: dec[d]["B_last8"]),
                     "best_window": min(WINDOWS, key=lambda w: win[w]["B_last8"]),
                     "NO_FORGET": dec[1.0],
                     "DEFAULT": metrics(rows[n]["DEFAULT"]),
                     "OFFLINE_A": metrics(rows[n]["OFFLINE_A"]),
                     "LEARNED_DECAY": dec[learned_decay],
                     "LEARNED_WINDOW": dec and win[learned_window]}
    g0vals = [report[n]["DEFAULT"]["B_last8"] for n in LENGTHS]
    G0 = len({round(x, 6) for x in g0vals}) == len(LENGTHS)
    G1 = all(report[n]["LEARNED_WINDOW"]["B_last8"] <=
             1.15 * report[n]["LEARNED_DECAY"]["B_last8"] for n in LENGTHS)
    G2 = all(report[n]["LEARNED_DECAY"]["B_last8"] <=
             1.15 * report[n]["decay"][str(report[n]["best_decay"])]["B_last8"] for n in LENGTHS)
    G3 = all(report[n]["LEARNED_DECAY"]["A"] <=
             1.10 * report[n]["NO_FORGET"]["A"] for n in LENGTHS)
    G4 = all(report[n]["LEARNED_DECAY"]["visible_only"] == 0 for n in LENGTHS)
    F = {"G0": bool(G0), "G1": bool(G1), "G2": bool(G2), "G3": bool(G3), "G4": bool(G4)}
    v = ("LEARNER_AGNOSTIC_RATE" if all(F.values()) else
         "PARTIAL" if (G0 and G2 and G3) else "NOT_SUPPORTED")
    res = {"schema": "cain42.rsi_prim14.learner.v2", "status_line": STATUS,
           "study_id": pre["study_id"], "attempt": 2, "prereg_sha256": sha,
           "rfc3161_verified": ts_ok, "learned_decay": learned_decay,
           "learned_window": learned_window, "lengths": list(LENGTHS),
           "per_length": {str(n): report[n] for n in LENGTHS},
           "flags": F, "verdict": v, "external_replications": 0}
    (OUT / "PRIM14_RESULTS.json").write_text(json.dumps(res, indent=1, default=float) + "\n")
    (OUT / "PRIM14_ROWS.json").write_text(json.dumps(
        {"schema": "cain42.rsi_prim14.rows.v2",
         "streams": {str(n): [list(c) for c in list(split(n)[0]) + list(split(n)[1])]
                     for n in LENGTHS},
         "seeds": {str(n): test_spos[n] for n in LENGTHS},
         "rows": rows}, indent=1, default=float) + "\n")
    print("prereg", sha[:16], "rfc3161", ts_ok, "decay", learned_decay, "window", learned_window)
    for n in LENGTHS:
        print("len", n, "decay",
              {d: round(report[n]["decay"][str(d)]["B_last8"], 1) for d in DECAYS},
              "win", {w: round(report[n]["window"][str(w)]["B_last8"], 1) for w in WINDOWS})
        print("   DEFAULT", round(report[n]["DEFAULT"]["B_last8"], 1),
              "OFFLINE_A", round(report[n]["OFFLINE_A"]["B_last8"], 1),
              "solveB", report[n]["LEARNED_DECAY"]["solveB"])
    print("flags", F, "verdict", v)


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "run":
    main()
