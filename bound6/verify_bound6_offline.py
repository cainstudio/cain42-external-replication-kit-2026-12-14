#!/usr/bin/env python3
"""Independent verifier for RSI-BOUND-6.

Re-runs all six arms on all 4,032 tasks, compares decisions, recomputes the pooled rates,
the BOUND-5 gap replication and every H flag, and checks integrity.
"""
from __future__ import annotations
import hashlib, json, pathlib, statistics as st, subprocess, sys
HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(REPO))
from cain.meta_evo_v10 import label_bound as L  # noqa: E402
from cain.meta_evo_v10 import multi_axis as M  # noqa: E402
from cain.meta_evo_v10 import multi_axis_v2 as M2  # noqa: E402
from cain.meta_evo_v10 import observability_limit as O  # noqa: E402
from cain.meta_evo_v10 import tiered_cover as T  # noqa: E402
from cain.meta_evo_v10 import tiered_cover_v2 as T2  # noqa: E402

STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
POLS = ("OLD", "FULL", "FULL_EDGE", "SCALED_EDGE", "COVER", "REFUSE")
FAILS = []; CHECKS = 0


def check(c, m):
    global CHECKS
    CHECKS += 1
    if not c:
        FAILS.append(m); print("FAIL:", m)


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def cells():
    return [("LEN20_38", M.len_band(20, 38), "len"), ("MAG20_38", M.mag_band(20, 38), "mag"),
            ("LEN60_72", M.len_band(60, 72), "len"), ("MAG60_72", M.mag_band(60, 72), "mag")]


def main():
    res = json.loads((HERE / "BOUND6_RESULTS.json").read_text())
    pre = json.loads((HERE / "BOUND6_PREREGISTRATION.json").read_text())
    stats = json.loads((HERE / "BOUND6_STATS.json").read_text())
    rows = res["rows"]
    print("study", res["study_id"], "verdict", res["verdict"])
    check(res.get("status_line") == STATUS, "status line")
    check(res["prereg_sha256"] == sha(HERE / "BOUND6_PREREGISTRATION.json"), "prereg sha")
    for p, w in pre.get("code_sha256", {}).items():
        check(sha(REPO / p) == w, f"code hash {p}")
    seeds = pre["test_seeds"]
    DECL = O.get_families(); AX = cells()
    FAMS = [("DECL", f.name, f, None) for f in DECL] + \
        [("AXIS", n, f, ax) for n, f, ax in AX] + [
            ("UNION", "UNION20_38", M.union_band(20, 38), None)]
    expected = len(seeds) * len(FAMS) * pre["sample"]["per_family_per_seed"]
    check(len(rows) == expected, f"row count {len(rows)} != {expected}")
    check(len(rows) == len({(r["seed"], r["family"], r["i"]) for r in rows}), "duplicate rows")
    seen = set()
    for r in rows:
        key = (r["seed"], r["family"], r["i"])
        check(key not in seen, f"dup {key}"); seen.add(key)
        check(set(r["arms"]) == set(POLS), f"arms {key}")
        for a, v in r["arms"].items():
            check(v["abstained"] == (not v["identified"]), f"abstain {key} {a}")
            check(v["false_commit"] == (v["identified"] and not v["correct"]), f"fc {key} {a}")
            check(int(v["labels"]) >= 0 and int(v["ops"]) >= 0, f"counts {key} {a}")

    fams_dom, dom, sets = L.candidate_sets(); pats = L.unique_patterns(sets)
    priorB = L.prior_weights(fams_dom, {"tail": 0.6, "band": 0.2, "coincident": 0.1, "head": 0.1})
    _, polB = L.dp(priorB, pats, R=4)

    def replay(t, arm, ax):
        if arm == "OLD":
            return T.evaluate_detect_synth(t, polB, pats, true_axis=ax, R=4)
        if arm == "COVER":
            return L.evaluate_dp(t, polB, pats, R=4)
        if arm == "REFUSE":
            return M2.evaluate(t, arm="REFUSE", ladder_v=M2.LADDER_FULL)
        if arm == "FULL":
            return T2.evaluate_detect_synth(t, polB, pats, true_axis=ax, ladder_v=M2.LADDER_FULL,
                                            bracket=False, edge_test=False, R=4)
        if arm == "FULL_EDGE":
            return T2.evaluate_detect_synth(t, polB, pats, true_axis=ax, ladder_v=M2.LADDER_FULL,
                                            bracket=True, edge_test=True, R=4)
        return T2.evaluate_detect_synth(t, polB, pats, true_axis=ax,
                                        ladder_v=M2.LADDER_SCALED, bracket=True, edge_test=True, R=4)

    # build a family lookup
    lookup = {name: (f, ax) for _g, name, f, ax in FAMS}
    replay_fail = 0
    for r in rows:
        fam, ax = lookup[r["family"]]
        t = O.build_task(fam, r["seed"] * 100 + r["i"])
        for a in POLS:
            got = replay(t, a, ax); want = r["arms"][a]
            same = all(got.get(k) == want.get(k) for k in
                       ("identified", "correct", "false_commit", "abstained", "labels", "ops", "status"))
            if not same:
                replay_fail += 1
                if replay_fail <= 5:
                    print("replay mismatch", r["seed"], r["family"], r["i"], a,
                          {k: (got.get(k), want.get(k)) for k in
                           ("identified", "correct", "false_commit", "abstained", "labels", "ops", "status")
                           if got.get(k) != want.get(k)})
    check(replay_fail == 0, f"replay {replay_fail}")

    DECL_NONEMPTY = [f.name for f in DECL if f.f > 0]
    LARGE = ["TAIL_MAG_513", "TAIL_MAG_1025"]

    def rate(names, arm, field):
        R = [r for r in rows if r["family"] in names]
        return sum(1 for r in R if r["arms"][arm][field]) / max(len(R), 1)

    def lab(names, arm):
        R = [r for r in rows if r["family"] in names]
        return st.fmean(r["arms"][arm]["labels"] for r in R) if R else 0

    H = {
        "H1": all(rate(DECL_NONEMPTY, a, "correct") >= 0.90 and rate(DECL_NONEMPTY, a, "false_commit") <= 0.01
                  for a in ("FULL_EDGE", "SCALED_EDGE")),
        "H2": all(rate(LARGE, a, "correct") >= 0.90 and rate(LARGE, a, "false_commit") <= 0.01
                  for a in ("FULL_EDGE", "SCALED_EDGE")),
        "H3": all(lab(LARGE, a) <= 40 for a in ("FULL_EDGE", "SCALED_EDGE")),
        "H4": (rate([n for n, _f, _ax in AX], "FULL_EDGE", "correct") >= 0.90
               and rate(["UNION20_38"], "FULL_EDGE", "false_commit") <= 0.05
               and rate(["UNION20_38"], "FULL_EDGE", "correct") <= 0.10
               and rate(["HEAD_ONLY"], "FULL_EDGE", "false_commit") <= 0.01
               and rate(["HEAD_ONLY"], "FULL_EDGE", "correct") >= 0.99
               and rate(["COINCIDENT"], "FULL_EDGE", "false_commit") >= 0.99),
        "H5": rate(DECL_NONEMPTY, "OLD", "correct") <= 0.87 and rate(LARGE, "OLD", "correct") <= 0.05,
        "H6": rate(DECL_NONEMPTY, "SCALED_EDGE", "correct") >= 0.90 and lab(LARGE, "SCALED_EDGE") <= 40,
    }
    check(H == stats["flags"], "flags")
    check(H == res["flags"], "results flags")
    verdict = ("LADDER_EDGE_SUPPORTED" if all(H[k] for k in ("H1", "H2", "H3", "H4"))
               else ("PARTIAL" if all(H[k] for k in ("H1", "H2", "H4")) else "NOT_SUPPORTED"))
    check(verdict == res["verdict"], "verdict")
    check(rate(LARGE, "OLD", "correct") <= 0.05, "old large-tail gap not replicated")

    mp = HERE / "MERKLE_MANIFEST.json"
    if mp.exists():
        man = json.loads(mp.read_text())
        for e in man["files"]:
            check(sha(HERE / e["path"]) == e["sha256"], f"merkle {e['path']}")
            check((HERE / e["path"]).stat().st_size == e["bytes"], f"size {e['path']}")
        lv = [hashlib.sha256(b"\x00" + bytes.fromhex(e["sha256"])).digest() for e in man["files"]]
        while len(lv) > 1:
            lv = [hashlib.sha256(b"\x01" + lv[i] + lv[i + 1]).digest()
                  if i + 1 < len(lv) else lv[i] for i in range(0, len(lv), 2)]
        check(lv[0].hex() == man["merkle_root"], "merkle root")
        sig = HERE / "MERKLE_MANIFEST.json.sig"; pub = HERE / "SIGNING_PUBLIC_KEY.pem"
        if sig.exists() and pub.exists():
            v = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(pub),
                                "-rawin", "-in", str(mp), "-sigfile", str(sig)],
                               capture_output=True, text=True)
            check(v.returncode == 0 and "Signature Verified Successfully" in (v.stdout + v.stderr),
                  "signature")
        else:
            check(False, "manifest without signature")
    print("checks", CHECKS, "failures", len(FAILS))
    if FAILS:
        print("BOUND6 NOT VERIFIED")
        for f in FAILS[:20]: print(" -", f)
        return 1
    print("BOUND6 VERIFIED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
