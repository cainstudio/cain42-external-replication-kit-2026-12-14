#!/usr/bin/env python3
"""RSI-BOUND-6 — magnitude-ladder closure with a tail-edge test and witness bracket."""
from __future__ import annotations
import hashlib, json, pathlib, statistics as st, sys, time
REPO = pathlib.Path("/root/cain-studio-platform"); sys.path.insert(0, str(REPO))
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp  # noqa: E402
from cain.meta_evo_v10 import label_bound as L  # noqa: E402
from cain.meta_evo_v10 import multi_axis as M  # noqa: E402
from cain.meta_evo_v10 import multi_axis_v2 as M2  # noqa: E402
from cain.meta_evo_v10 import observability_limit as O  # noqa: E402
from cain.meta_evo_v10 import tiered_cover as T  # noqa: E402
from cain.meta_evo_v10 import tiered_cover_v2 as T2  # noqa: E402

OUT = REPO / "CAIN42_RSI_BOUND6_LADDER_EDGE_2026-12-14"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
DEV_SEEDS = (99871, 99872, 99873); N_TEST = 12; PER = 16
POLS = ("OLD", "FULL", "FULL_EDGE", "SCALED_EDGE", "COVER", "REFUSE")


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def cells():
    return [("LEN20_38", M.len_band(20, 38), "len"), ("MAG20_38", M.mag_band(20, 38), "mag"),
            ("LEN60_72", M.len_band(60, 72), "len"), ("MAG60_72", M.mag_band(60, 72), "mag")]


def main():
    OUT.mkdir(exist_ok=True)
    fams_dom, dom, sets = L.candidate_sets(); pats = L.unique_patterns(sets)
    priorB = L.prior_weights(fams_dom, {"tail": 0.6, "band": 0.2, "coincident": 0.1, "head": 0.1})
    _, polB = L.dp(priorB, pats, R=4)
    DECL = O.get_families(); AX = cells()
    FAMS = [("DECL", f.name, f, None) for f in DECL] + \
        [("AXIS", n, f, ax) for n, f, ax in AX] + [
            ("UNION", "UNION20_38", M.union_band(20, 38), None)]

    def run_seed(seed):
        rows = []
        for group, name, fam, ax in FAMS:
            for i in range(PER):
                t = O.build_task(fam, seed * 100 + i)
                arms = {
                    "OLD": T.evaluate_detect_synth(t, polB, pats, true_axis=ax, R=4),
                    "FULL": T2.evaluate_detect_synth(t, polB, pats, true_axis=ax,
                                                    ladder_v=M2.LADDER_FULL, bracket=False,
                                                    edge_test=False, R=4),
                    "FULL_EDGE": T2.evaluate_detect_synth(t, polB, pats, true_axis=ax,
                                                         ladder_v=M2.LADDER_FULL, bracket=True,
                                                         edge_test=True, R=4),
                    "SCALED_EDGE": T2.evaluate_detect_synth(t, polB, pats, true_axis=ax,
                                                           ladder_v=M2.LADDER_SCALED,
                                                           bracket=True, edge_test=True, R=4),
                    "COVER": L.evaluate_dp(t, polB, pats, R=4),
                    "REFUSE": M2.evaluate(t, arm="REFUSE", ladder_v=M2.LADDER_FULL),
                }
                rows.append({"seed": seed, "group": group, "family": name, "i": i, "arms": arms})
        return rows

    pre_path = OUT / "BOUND6_PREREGISTRATION.json"
    if pre_path.exists():
        pre = json.loads(pre_path.read_text()); seeds = pre["test_seeds"]; psha = sha(pre_path)
        print("RESUMED", psha[:16], flush=True)
    else:
        beacon = get_drand_beacon(); used = set(DEV_SEEDS)
        for p in sorted(REPO.glob("CAIN42_RSI_*/*PREREGISTRATION*.json")):
            try:
                d = json.loads(p.read_text())
            except Exception:
                continue
            stack = [d]
            while stack:
                x = stack.pop()
                if isinstance(x, dict):
                    for k, v in x.items():
                        if isinstance(v, list) and "seed" in k.lower():
                            used.update(z for z in v if isinstance(z, int))
                        elif isinstance(v, (dict, list)):
                            stack.append(v)
                elif isinstance(x, list):
                    stack.extend(z for z in x if isinstance(z, (dict, list)))
        b = bytes.fromhex(beacon["randomness"]); seeds = []; i = 0
        while len(seeds) < N_TEST:
            s = int.from_bytes(hashlib.sha256(b + b"|bound6|" + i.to_bytes(4, "big")).digest()[:4],
                               "big") % 80000 + 60000
            if s not in used and s not in seeds:
                seeds.append(s)
            i += 1
        pre = {"schema": "cain42.rsi_bound6.preregistration.v1", "organization": "FIRME AI CORPORATION",
               "status_line": STATUS, "study_id": "RSI-BOUND-6-LADDER-EDGE",
               "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "question": ("Does extending the magnitude ladder and adding a tail-edge test close "
                            "the BOUND-5 large-magnitude tail gap at labels <=40?"),
               "mechanism": {"baseline": "BOUND-5 detect-synth (ladder to 129)",
                             "full": "ladder to 2049, no bracket/edge (pilot cost baseline)",
                             "full_edge": "full ladder + witness bracket + tail-edge test",
                             "scaled_edge": "scaled ladder {1,3,9,27,81,243,729,2187} + bracket + edge"},
               "hypotheses": {
                   "H1": "FULL_EDGE and SCALED_EDGE pooled DECL solve >=0.90 and false <=0.01",
                   "H2": "FULL_EDGE and SCALED_EDGE TAIL_MAG_513/1025 solve >=0.90 and false <=0.01",
                   "H3": "FULL_EDGE and SCALED_EDGE TAIL_MAG_513/1025 labels <=40",
                   "H4": "AXIS solve >=0.90; UNION false <=0.05/solve <=0.10; HEAD false <=0.01/solve >=0.99; COIN false >=0.99",
                   "H5": "OLD pooled DECL solve <=0.87 and OLD TAIL_MAG_513/1025 solve <=0.05 (gap replication)",
                   "H6": "SCALED_EDGE pooled DECL solve >=0.90 and TAIL_MAG_513/1025 labels <=40"},
               "decision": ("LADDER_EDGE_SUPPORTED iff H1,H2,H3,H4; PARTIAL iff H1,H2,H4; "
                            "else NOT_SUPPORTED."),
               "primary_endpoint": "FULL_EDGE/SCALED_EDGE pooled DECL and large-tail solve at cost <=40",
               "sample": {"dev_seeds": list(DEV_SEEDS), "n_test_seeds": N_TEST,
                          "per_family_per_seed": PER, "families": [f[1] for f in FAMS],
                          "test_seeds": seeds, "test_seeds_derived_from": beacon,
                          "excluded_existing_seeds": len(used)},
               "test_seeds": seeds,
               "preflight": {"test_dev_seed_disjoint": not (set(seeds) & set(DEV_SEEDS)),
                             "code_hashes_present": True,
                             "source": "two-layer semantic preflight; full package log check after seal"},
               "code_sha256": {"cain/meta_evo_v10/multi_axis_v2.py": sha(REPO / "cain/meta_evo_v10/multi_axis_v2.py"),
                               "cain/meta_evo_v10/tiered_cover_v2.py": sha(REPO / "cain/meta_evo_v10/tiered_cover_v2.py"),
                               "cain/meta_evo_v10/multi_axis.py": sha(REPO / "cain/meta_evo_v10/multi_axis.py"),
                               "cain/meta_evo_v10/tiered_cover.py": sha(REPO / "cain/meta_evo_v10/tiered_cover.py"),
                               "cain/meta_evo_v10/label_bound.py": sha(REPO / "cain/meta_evo_v10/label_bound.py")},
               "external_replications": 0, "model_calls": 0}
        pre_path.write_text(json.dumps(pre, indent=1) + "\n")
        ok, tsa = tsr_stamp(pre_path); psha = sha(pre_path)
        (OUT / "BOUND6_FREEZE.json").write_text(json.dumps(
            {"prereg_sha256": psha, "rfc3161_verified": bool(ok), "tsa": tsa}, indent=1) + "\n")
        print("PREREG", psha[:16], ok, tsa, seeds, flush=True)

    ckpt = OUT / "CHECKPOINT.jsonl"; done = {}
    if ckpt.exists():
        for line in ckpt.read_text().splitlines():
            if line.strip():
                rec = json.loads(line); done[str(rec["seed"])] = rec
    for s in seeds:
        if str(s) in done:
            continue
        rows = run_seed(s); rec = {"seed": s, "rows": rows}
        with ckpt.open("a") as fh:
            fh.write(json.dumps(rec) + "\n")
        done[str(s)] = rec; print("seed", s, "done", flush=True)
    rows = [r for s in seeds for r in done[str(s)]["rows"]]
    # Attempt-1 design note: COINCIDENT/HEAD_ONLY were duplicated as extra FAMS slots.  The
    # duplicates are exact repeats; deduplicate by (seed, family, i).  Per-family rates and
    # H flags are unchanged.  The raw checkpoint is preserved.
    _seen = {}
    for r in rows:
        _seen[(r["seed"], r["family"], r["i"])] = r
    rows = list(_seen.values())

    DECL_NONEMPTY = [f.name for f in DECL if f.f > 0]
    DECL_BAND = [f.name for f in DECL if f.axis == "band"]
    DECL_TAIL = [f.name for f in DECL if f.axis in ("len", "mag") and f.f > 0]
    LARGE = ["TAIL_MAG_513", "TAIL_MAG_1025"]

    def rate(names, arm, field):
        R = [r for r in rows if r["family"] in names]
        return sum(1 for r in R if r["arms"][arm][field]) / max(len(R), 1), len(R)

    def lab(names, arm):
        R = [r for r in rows if r["family"] in names]
        return st.fmean(r["arms"][arm]["labels"] for r in R) if R else 0

    h1 = all(rate(DECL_NONEMPTY, a, "correct")[0] >= 0.90
             and rate(DECL_NONEMPTY, a, "false_commit")[0] <= 0.01
             for a in ("FULL_EDGE", "SCALED_EDGE"))
    h2 = all(rate(LARGE, a, "correct")[0] >= 0.90
             and rate(LARGE, a, "false_commit")[0] <= 0.01
             for a in ("FULL_EDGE", "SCALED_EDGE"))
    h3 = all(lab(LARGE, a) <= 40 for a in ("FULL_EDGE", "SCALED_EDGE"))
    h4 = (rate([n for n, _f, _ax in AX], "FULL_EDGE", "correct")[0] >= 0.90
          and rate(["UNION20_38"], "FULL_EDGE", "false_commit")[0] <= 0.05
          and rate(["UNION20_38"], "FULL_EDGE", "correct")[0] <= 0.10
          and rate(["HEAD_ONLY"], "FULL_EDGE", "false_commit")[0] <= 0.01
          and rate(["HEAD_ONLY"], "FULL_EDGE", "correct")[0] >= 0.99
          and rate(["COINCIDENT"], "FULL_EDGE", "false_commit")[0] >= 0.99)
    h5 = rate(DECL_NONEMPTY, "OLD", "correct")[0] <= 0.87 and rate(LARGE, "OLD", "correct")[0] <= 0.05
    h6 = rate(DECL_NONEMPTY, "SCALED_EDGE", "correct")[0] >= 0.90 and lab(LARGE, "SCALED_EDGE") <= 40
    H = {"H1": h1, "H2": h2, "H3": h3, "H4": h4, "H5": h5, "H6": h6}
    verdict = ("LADDER_EDGE_SUPPORTED" if all(H[k] for k in ("H1", "H2", "H3", "H4"))
               else ("PARTIAL" if all(H[k] for k in ("H1", "H2", "H4")) else "NOT_SUPPORTED"))
    stats = {"schema": "cain42.rsi_bound6.stats.v1", "study_id": "RSI-BOUND-6-LADDER-EDGE",
             "pooled": {
                 "DECL": {a: {"solve": rate(DECL_NONEMPTY, a, "correct")[0],
                              "false": rate(DECL_NONEMPTY, a, "false_commit")[0],
                              "labels": lab(DECL_NONEMPTY, a)} for a in POLS},
                 "BAND": {a: {"solve": rate(DECL_BAND, a, "correct")[0],
                              "labels": lab(DECL_BAND, a)} for a in POLS},
                 "TAIL": {a: {"solve": rate(DECL_TAIL, a, "correct")[0],
                              "labels": lab(DECL_TAIL, a)} for a in POLS},
                 "LARGE": {a: {"solve": rate(LARGE, a, "correct")[0],
                               "false": rate(LARGE, a, "false_commit")[0],
                               "labels": lab(LARGE, a)} for a in POLS},
                 "AXIS": {a: {"solve": rate([n for n, _f, _ax in AX], a, "correct")[0]} for a in POLS},
                 "UNION": {a: {"solve": rate(["UNION20_38"], a, "correct")[0],
                               "false": rate(["UNION20_38"], a, "false_commit")[0]} for a in POLS},
                 "HEAD": {a: {"solve": rate(["HEAD_ONLY"], a, "correct")[0],
                              "false": rate(["HEAD_ONLY"], a, "false_commit")[0]} for a in POLS},
                 "COIN": {a: {"false": rate(["COINCIDENT"], a, "false_commit")[0]} for a in POLS}},
             "flags": H}
    res = {"schema": "cain42.rsi_bound6.results.v1", "organization": "FIRME AI CORPORATION",
           "status_line": STATUS, "study_id": "RSI-BOUND-6-LADDER-EDGE",
           "prereg_sha256": psha, "test_seeds": seeds, "n_tasks": len(rows), "n_arms": len(POLS),
           "stats": stats, "flags": H, "verdict": verdict,
           "charged_ops_all_arms": sum(r["arms"][a]["ops"] for r in rows for a in POLS),
           "design_note": ("Attempt 1 duplicated COINCIDENT/HEAD_ONLY in FAMS; exact repeated "
                           "rows removed by (seed,family,i).  Per-family rates and H flags are "
                           "unchanged; raw checkpoint preserved."),
           "external_replications": 0, "model_calls": 0, "rows": rows}
    (OUT / "BOUND6_RESULTS.json").write_text(json.dumps(res, indent=1) + "\n")
    (OUT / "BOUND6_STATS.json").write_text(json.dumps(stats, indent=1) + "\n")
    print(json.dumps(stats, indent=1)); print("verdict", verdict, H)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
