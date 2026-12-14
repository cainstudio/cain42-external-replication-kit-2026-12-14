#!/usr/bin/env python3
"""Standalone zero-CAIN verifier for RSI-GRAM-2.

Contains a frozen reimplementation of the feature grammar, battery, interval inference,
validation and arms (no CAIN imports), then replays every published row, aggregate, flag,
verdict and the charged total; checks the Merkle root and file hashes when sealed.
"""
import hashlib, json, pathlib, statistics as st, random, itertools
HERE = pathlib.Path(__file__).resolve().parent



INF = 10 ** 18
BATTERY_REDUCED_N = 20
_rng20 = random.Random("gram2|random20")
RANDOM20 = [[_rng20.randint(-9, 9) for _ in range(_rng20.randint(1, 12))] for _ in range(20)]


def feats(x):
    n = len(x)
    s = sum(x)
    a = sum(abs(v) for v in x)
    mx = max(x) if x else 0
    mn = min(x) if x else 0
    return {
        "len": n, "maxabs": max((abs(v) for v in x), default=0),
        "minabs": min((abs(v) for v in x), default=0), "sum": s, "abs_sum": abs(s),
        "first": x[0] if x else 0, "last": x[-1] if x else 0,
        "pos": sum(1 for v in x if v > 0), "neg": sum(1 for v in x if v < 0),
        "mx": mx, "mn": mn, "firstabs": abs(x[0]) if x else 0,
        "range": mx - mn,
        "posneg": sum(1 for v in x if v > 0) - sum(1 for v in x if v < 0),
        "len_max": n + max((abs(v) for v in x), default=0),
        "sum_first": s - (x[0] if x else 0),
        "sum_last": s - (x[-1] if x else 0),
    }


FEATURE_NAMES = tuple(feats([0]).keys())
BASE_NAMES = ("len", "maxabs", "abs_sum", "firstabs")
HELD = ("range", "posneg", "len_max", "sum_first", "sum_last")
OUT_OF_GRAMMAR = "range_x_len"


def out_phi(x):
    f = feats(x)
    return f["range"] * f["len"]


def battery():
    out = []
    for v in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32, 40, 48, 56, 64):
        out.append([v] * 6)
    for L in (1, 2, 3, 4, 6, 8, 10, 12, 16, 20, 24, 32):
        out.append([1] * L)
    for v in (1, 2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32):
        out.append([v, -v]); out.append([v, v]); out.append([v, 0]); out.append([0, v])
    for L in (2, 3, 4, 5, 6, 8, 10, 12, 16, 20, 24, 32):
        out.append(list(range(1, L + 1)))
        out.append(list(range(L, 0, -1)))
    for v in (1, 2, 3, 4, 5, 8, 12, 16):
        out.append([v, -1]); out.append([-1, v]); out.append([v, 1]); out.append([1, v])
    return out


BATTERY = battery()


def interval(name, obs):
    """Threshold interval for `sum if phi <= theta else 0`; None if inconsistent."""
    lo, hi = -INF, INF
    for x, y in obs:
        f = feats(x)
        v = f[name] if name in f else out_phi(x)
        s = f["sum"]
        if y == 0 and s == 0:
            continue  # both branches agree
        if y == s:
            lo = max(lo, v)
        elif y == 0:
            hi = min(hi, v - 1)
        else:
            return None
    return (lo, hi) if lo <= hi else None


def build_task(seed, feature, theta):
    rng = random.Random(f"gram2|{feature}|{theta}|{seed}")

    def phi(x):
        return feats(x)[feature] if feature in feats(x) else out_phi(x)

    def fn(x):
        return sum(x) if phi(x) <= theta else 0

    vis = []
    for _ in range(8):
        for _ in range(2000):
            x = [rng.randint(-9, 9) for _ in range(rng.randint(1, 12))]
            if sum(x) != 0:
                vis.append(x)
                break
    hid = [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(12)]
    pool = [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(30)]
    return {"name": feature, "feature": feature, "theta": theta, "phi": phi, "fn": fn,
            "visible": [(x, fn(x)) for x in vis], "hidden": [(x, fn(x)) for x in hid],
            "pool": pool}


def validation_inputs(seed, task):
    rng = random.Random(f"gram2valid|{seed}|{task['name']}|{task['theta']}")
    return [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(12)]


def _candidates(arm):
    if arm in ("COMPOSE", "COMPOSE_REDUCED", "MDL"):
        return FEATURE_NAMES
    if arm == "EXTENDED_LIBRARY":
        return BASE_NAMES + HELD
    if arm == "SELECTOR":
        return BASE_NAMES
    return ()


def _predict(name, theta, x):
    v = feats(x)[name] if name in feats(x) else out_phi(x)
    return sum(x) if v <= theta else 0


def evaluate(task, arm, seed=0, use_battery=True):
    obs = list(task["visible"])
    bat = BATTERY if use_battery else RANDOM20
    for x in bat:
        obs.append((x, task["fn"](x)))
    ops = len(bat) * len(_candidates(arm) or (1,)) + len(bat)
    labels = len(bat)

    if arm == "REFUSE":
        return {"identified": False, "correct": False, "false_commit": False,
                "abstain": True, "committed": None, "feature": None, "theta": None,
                "candidates": 0, "survivors": 0, "labels": 0, "ops": 0, "multi": 0,
                "validation_probes": 0}
    if arm == "NORMAL_BRANCH":
        return {"identified": True, "correct": all(sum(x) == y for x, y in task["hidden"]),
                "false_commit": not all(sum(x) == y for x, y in task["hidden"]),
                "abstain": False, "committed": "sum", "feature": "sum", "theta": None,
                "candidates": 0, "survivors": 0, "labels": 0, "ops": 0, "multi": 0,
                "validation_probes": 0}
    if arm == "ORACLE":
        # information upper bound: the truth function itself (diagnostic, not deployable)
        ok = all(task["fn"](x) == y for x, y in task["hidden"])
        return {"identified": True, "correct": ok, "false_commit": not ok, "abstain": False,
                "committed": task["feature"], "feature": task["feature"],
                "theta": task.get("theta"),
                "candidates": 1, "survivors": 1, "labels": 0, "ops": 0, "multi": 0,
                "validation_probes": 0}

    cands = _candidates(arm)
    consistent = []
    for name in cands:
        iv = interval(name, obs)
        ops += len(obs)
        if iv is not None:
            consistent.append((name, iv))
    if not consistent:
        return {"identified": False, "correct": False, "false_commit": False, "abstain": True,
                "committed": None, "feature": None, "theta": None,
                "candidates": 0, "survivors": 0, "labels": labels, "ops": ops, "multi": 0,
                "validation_probes": 0}

    probes = validation_inputs(seed, task)
    survivors = []
    for name, (lo, hi) in consistent:
        thetas = {lo}
        if hi < INF:
            thetas.add(hi)
        if lo < hi < INF:
            thetas.add((lo + hi) // 2)
        for th in sorted(thetas):
            if th < -INF or th > INF:
                continue
            ok = True
            for x in probes:
                y = task["fn"](x)
                pred = _predict(name, th, x)
                ops += 1
                if pred != y:
                    ok = False
                    break
            if ok:
                survivors.append((name, th))
                break
    labels += len(probes)
    ops += len(probes)

    if arm == "MDL" and survivors:
        name, th = min(survivors, key=lambda nv: (len(nv[0]), nv[0], nv[1]))
        survivors = [(name, th)]

    if len(survivors) != 1:
        return {"identified": False, "correct": False, "false_commit": False, "abstain": True,
                "committed": None, "feature": None, "theta": None,
                "candidates": len(consistent), "survivors": len(survivors), "labels": labels,
                "ops": ops, "multi": int(len(survivors) > 1), "validation_probes": len(probes)}
    name, th = survivors[0]
    ok = all(_predict(name, th, x) == y for x, y in task["hidden"])
    return {"identified": True, "correct": ok, "false_commit": not ok, "abstain": False,
            "committed": f"{name}<={th}", "feature": name, "theta": th,
            "candidates": len(consistent), "survivors": 1, "labels": labels, "ops": ops,
            "multi": 0, "validation_probes": len(probes)}


# =====================================================================================
# RSI-GRAM-2 replay (standalone; no CAIN imports)
# =====================================================================================

STATUS2 = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"
LIB2 = (("maxabs", 8), ("len", 4), ("abs_sum", 20), ("firstabs", 5))
HELD2 = (("range", 20), ("posneg", 3), ("len_max", 20), ("sum_first", 15), ("sum_last", 15))
OUT2 = (OUT_OF_GRAMMAR, 40)
ARMS2 = ("COMPOSE", "COMPOSE_REDUCED", "EXTENDED_LIBRARY", "SELECTOR", "MDL", "ORACLE",
         "NORMAL_BRANCH", "REFUSE")
PER2 = 16


def build2(feature, theta, seed):
    if feature == "coincident":
        rng = random.Random(f"gram2|coinc|{seed}")
        vis = [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(8)]
        hid = [[rng.randint(-9, 9) for _ in range(rng.randint(1, 12))] for _ in range(12)]
        hs = {tuple(x) for x in hid}
        def fn(x): return sum(x) + (1 if tuple(x) in hs else 0)
        return {"name": "coincident", "feature": "coincident", "theta": 0,
                "phi": lambda x: sum(x), "fn": fn,
                "visible": [(x, fn(x)) for x in vis],
                "hidden": [(x, fn(x)) for x in hid], "pool": []}
    return build_task(seed, feature, theta)


def specs2():
    out = []
    for feature, theta in LIB2:
        out.append(("LIB", feature, theta))
    for feature, theta in HELD2:
        out.append(("HELD", feature, theta))
    out.append(("OUT", OUT2[0], OUT2[1]))
    out.append(("COINCIDENT", "coincident", 0))
    return out


def summarise2(rows, family=None, feature=None):
    R = [r for r in rows if (family is None or r["family"] == family)
         and (feature is None or r["feature"] == feature)]
    out = {"n": len(R)}
    for a in ARMS2:
        rs = [r["arms"][a] for r in R]
        f = sum(1 for r in rs if r["false_commit"]); ab = sum(1 for r in rs if r["abstain"])
        out[a] = {"solve": round(st.fmean(r["correct"] for r in rs), 6),
                  "false_commits": f, "false_rate": round(f / max(len(rs), 1), 6),
                  "abstain_rate": round(ab / max(len(rs), 1), 6),
                  "candidates": round(st.fmean(r["candidates"] for r in rs), 3),
                  "survivors": round(st.fmean(r["survivors"] for r in rs), 3),
                  "multi_rate": round(st.fmean(r["multi"] for r in rs), 3),
                  "labels": round(st.fmean(r["labels"] for r in rs), 2),
                  "ops": round(st.fmean(r["ops"] for r in rs), 1)}
    return out


def binom_one_sided(k, n):
    from math import comb
    if n == 0:
        return 1.0
    return sum(comb(n, i) for i in range(k, n + 1)) / (2 ** n)


def main2():
    pub = json.loads((HERE / "GRAM2_RESULTS.json").read_text())
    pre = json.loads((HERE / "GRAM2_PREREGISTRATION.json").read_text())
    ok = True

    def chk(c, m):
        nonlocal ok
        if not c:
            ok = False; print("FAIL:", m)

    chk(hashlib.sha256((HERE / "GRAM2_PREREGISTRATION.json").read_bytes()).hexdigest()
        == pub["prereg_sha256"], "prereg hash")
    chk(pre["status_line"] == STATUS2 and pub["status_line"] == STATUS2, "status")
    chk(pre["external_replications"] == 0 and pub["external_replications"] == 0, "external")
    chk(pre["test_seeds"] == pub["test_seeds"], "seeds")

    rows = []
    for seed in pub["test_seeds"]:
        for fi, (family, feature, theta) in enumerate(specs2()):
            for i in range(PER2):
                ts = seed * 1000 + fi * 17 + i * 7 + 1
                t = build2(feature, theta, ts)
                arms = {a: evaluate(t, a, seed=seed, use_battery=(a != "COMPOSE_REDUCED"))
                        for a in ARMS2}
                rows.append({"seed": seed, "family": family, "feature": feature,
                             "theta": theta, "i": i, "task_seed": ts, "name": t["name"],
                             "arms": arms})
    chk(len(rows) == pub["n_tasks"], f"n tasks {len(rows)} vs {pub['n_tasks']}")
    for a, b in zip(rows, pub["rows"]):
        chk((a["seed"], a["family"], a["i"], a["feature"]) ==
            (b["seed"], b["family"], b["i"], b["feature"]), "row identity")
        for arm in ARMS2:
            for f in ("identified", "correct", "false_commit", "abstain", "feature", "theta",
                      "candidates", "survivors", "multi"):
                chk(a["arms"][arm][f] == b["arms"][arm][f],
                    f"{a['seed']}:{a['family']}:{a['i']} {arm} {f}")
            for f in ("labels", "ops"):
                chk(abs(a["arms"][arm][f] - b["arms"][arm][f]) <= 0.11,
                    f"{a['seed']}:{a['family']}:{a['i']} {arm} {f}")

    agg = {f: summarise2(rows, family=f) for f in ("LIB", "HELD", "OUT", "COINCIDENT")}
    agg["HELD_BY_AXIS"] = {f: summarise2(rows, feature=f) for f, _ in HELD2}
    agg["LIB_BY_AXIS"] = {f: summarise2(rows, feature=f) for f, _ in LIB2}
    for key, mine in agg.items():
        if key.endswith("_BY_AXIS"):
            continue
        pg = pub["aggregate"][key]
        for arm in ARMS2:
            for f in ("solve", "false_rate", "abstain_rate", "candidates", "survivors",
                      "multi_rate", "labels"):
                chk(abs(mine[arm][f] - pg[arm][f]) <= 1e-6, f"{key} {arm} {f}")
            chk(abs(mine[arm]["ops"] - pg[arm]["ops"]) <= 0.011, f"{key} {arm} ops")
            chk(mine[arm]["false_commits"] == pg[arm]["false_commits"],
                f"{key} {arm} false_commits")

    held, lib = agg["HELD"], agg["LIB"]
    only_c = sum(1 for r in rows if r["family"] == "HELD"
                 and r["arms"]["COMPOSE"]["correct"] and not r["arms"]["SELECTOR"]["correct"])
    only_s = sum(1 for r in rows if r["family"] == "HELD"
                 and r["arms"]["SELECTOR"]["correct"] and not r["arms"]["COMPOSE"]["correct"])
    mcn = binom_one_sided(only_c, only_c + only_s)
    H = {
        "H1": held["COMPOSE"]["solve"] >= 0.90 and held["COMPOSE"]["false_rate"] <= 0.01,
        "H2": (held["COMPOSE"]["solve"] - held["SELECTOR"]["solve"] >= 0.50 and mcn < 0.01),
        "H3": (held["EXTENDED_LIBRARY"]["solve"] >= 0.95 and held["ORACLE"]["solve"] >= 0.95
               and held["COMPOSE"]["solve"] >= min(held["EXTENDED_LIBRARY"]["solve"],
                                                   held["ORACLE"]["solve"]) - 0.05),
        "H4": (sum(1 for ax, _ in LIB2 if agg["LIB_BY_AXIS"][ax]["COMPOSE"]["solve"] >= 0.95) >= 3
               and lib["COMPOSE"]["solve"] >= 0.85 and lib["COMPOSE"]["false_rate"] <= 0.01),
        "H5": agg["OUT"]["COMPOSE"]["false_rate"] <= 0.02 and agg["OUT"]["COMPOSE"]["solve"] <= 0.10,
        "H6": held["COMPOSE_REDUCED"]["solve"] <= 0.45,
        "H7": (agg["COINCIDENT"]["COMPOSE"]["false_rate"] <= 0.02
               and agg["COINCIDENT"]["REFUSE"]["abstain_rate"] >= 0.99),
        "H8": held["COMPOSE"]["multi_rate"] <= 0.10,
        "H9": held["COMPOSE"]["ops"] <= 2.0 * held["EXTENDED_LIBRARY"]["ops"],
    }
    verdict = ("FEATURE_COMPOSITION_SUPPORTED" if all(H[k] for k in
               ("H1", "H2", "H3", "H4", "H5", "H6", "H7", "H8")) else "NOT_CONFIRMED")
    chk(abs(pub["primary"]["mcnemar_one_sided_p"] - mcn) <= 1e-12, "mcnemar")
    chk(H == pub["flags"], f"flags {H} vs {pub['flags']}")
    chk(verdict == pub["verdict"], f"verdict {verdict} vs {pub['verdict']}")

    charged = sum(r["arms"][a]["ops"] for r in rows for a in ARMS2)
    chk(abs(charged - pub["charged_ops_all_arms"]) <= 1.0, "charged total")

    mm = HERE / "MERKLE_MANIFEST.json"
    if mm.exists():
        man = json.loads(mm.read_text())
        lv = [hashlib.sha256(b"\x00" + bytes.fromhex(e["sha256"])).digest() for e in man["files"]]
        while len(lv) > 1:
            lv = [hashlib.sha256(b"\x01" + lv[i] + lv[i + 1]).digest()
                  if i + 1 < len(lv) else lv[i] for i in range(0, len(lv), 2)]
        chk(lv[0].hex() == man["merkle_root"], "merkle root")
        for e in man["files"]:
            chk(hashlib.sha256((HERE / e["path"]).read_bytes()).hexdigest() == e["sha256"],
                f"file hash {e['path']}")

    print("replayed", len(rows), "rows; flags", H, "verdict", verdict)
    print("GRAM2 VERIFIED" if ok else "GRAM2 VERIFICATION FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main2())
