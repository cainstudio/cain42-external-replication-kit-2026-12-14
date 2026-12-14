"""Out-of-sample structural-proxy validation (HO7 MAX).

1. Generate 10 new architectures absent from the frozen pool.
2. Compute a structural proxy blind, before any board result exists.
3. Run a cold-start board (oracle) on fresh seeds.
4. Measure Top-1 accuracy and Spearman rank correlation.
5. If the proxy Top-1 matches the board Top-1, confirm it vs CM on fresh drand seeds.
"""
from __future__ import annotations
import hashlib, json, math, multiprocessing as mp, pathlib, statistics as st, time
from cain.meta_evo_v5.ho7_budgeted_runner import run_budgeted
from cain.meta_evo_v5.phase_rsi_ho6_confirmatory import run_ho6_arm_seed
from cain.meta_evo_v3.phase4_rsi_so2 import get_drand_beacon, tsr_stamp

REPO = pathlib.Path("/root/cain-studio-platform")
OUT = REPO / "CAIN42_RSI_HO7_2026-12-12"
STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


def arch(name, k, seq, arity, agn, cand, thom, plateau, mode):
    return {"name": name, "level": 4, "mechanism": "ho7_new_structural_variant",
            "screen_mode": mode, "screen_k": k, "sequential_racing": seq,
            "max_arity": arity, "agnostic_synergy": agn,
            "cumulative_refine": True, "thompson_bandit": thom,
            "plateau_early_stop": plateau, "cand_cap": cand}


NEW = [
    arch("HO7_NEW_A", 3, True, 2, False, 10, False, True, "entropy_strata"),
    arch("HO7_NEW_B", 3, False, 3, True, 12, True, False, "interleaved_fixed"),
    arch("HO7_NEW_C", 4, True, 3, False, 8, False, True, "entropy_strata"),
    arch("HO7_NEW_D", 2, True, 2, True, 6, True, False, "interleaved_fixed"),
    arch("HO7_NEW_E", 5, False, 2, True, 16, False, True, "entropy_strata"),
    arch("HO7_NEW_F", 6, True, 3, True, 10, True, False, "interleaved_fixed"),
    arch("HO7_NEW_G", 2, False, 1, False, 6, False, True, "full_batch"),
    arch("HO7_NEW_H", 6, False, 1, True, 8, True, True, "entropy_strata"),
    arch("HO7_NEW_I", 3, True, 1, False, 16, False, False, "interleaved_fixed"),
    arch("HO7_NEW_J", 4, False, 3, True, 12, True, True, "entropy_strata"),
]


def proxy(a):
    # Frozen structural discovery-breadth proxy; never reads board outcomes.
    breadth = (a["screen_k"] ** 0.5) * (1 + 0.5 * a["sequential_racing"]) * \
              (1 + 0.25 * (a["max_arity"] - 1)) * (1 + 0.3 * a["agnostic_synergy"]) * \
              (1 + 0.2 * a["thompson_bandit"]) * (1 + 0.1 * a["plateau_early_stop"])
    return breadth / (1 + 0.05 * a["cand_cap"])


def rankdata(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        r = (i + j) / 2 + 1
        for k in range(i, j + 1):
            ranks[order[k]] = r
        i = j + 1
    return ranks


def pearson(x, y):
    mx, my = st.fmean(x), st.fmean(y)
    num = sum((a - mx) * (b - my) for a, b in zip(x, y))
    den = math.sqrt(sum((a - mx) ** 2 for a in x) * sum((b - my) ** 2 for b in y))
    return num / den if den else 0.0


def board_job(a):
    name, seed = a
    r = run_budgeted((name, seed, next(x for x in NEW if x["name"] == name), 5200))
    return {"name": name, "seed": seed, "solve": r["unseen_5dom_solve"],
            "ops": r["full_ops"], "fp": r["false_positives"]}


def confirm_job(a):
    label, seed, archd = a
    if label == "PROXY_SELECTED":
        r = run_budgeted((label, seed, archd, 5200))
    else:
        r = run_ho6_arm_seed(("COMPUTE_MATCHED_UNIVERSAL_NONREC", seed,
                              archd, archd))
        r["arm"] = "COMPUTE_MATCHED"
    return r


def main():
    OUT.mkdir(exist_ok=True)
    proxy_scores = {a["name"]: round(proxy(a), 6) for a in NEW}
    proxy_top = max(proxy_scores, key=proxy_scores.get)

    board_seeds = [995001 + i for i in range(8)]
    t0 = time.time()
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        rows = pool.map(board_job, [(a["name"], s) for a in NEW for s in board_seeds])
    by = {}
    for r in rows:
        by.setdefault(r["name"], []).append(r)
    board = {n: round(st.fmean(x["solve"] for x in rs), 6) for n, rs in by.items()}
    ops = {n: round(st.fmean(x["ops"] for x in rs), 1) for n, rs in by.items()}
    board_top = max(board, key=board.get)
    names = [a["name"] for a in NEW]
    rho = round(pearson(rankdata([proxy_scores[n] for n in names]),
                        rankdata([board[n] for n in names])), 4)
    top1 = (proxy_top == board_top)
    payload = {
        "schema": "cain42.rsi_ho7.proxy_validation.v1",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "status_line": STATUS,
        "proxy_definition": "sqrt(screen_k)*(1+.5*racing)*(1+.25*(arity-1))*(1+.3*agnostic)*(1+.2*thompson)*(1+.1*plateau)/(1+.05*cand_cap)",
        "architectures": NEW,
        "proxy_scores": proxy_scores,
        "board_scores": board,
        "board_ops": ops,
        "proxy_top1": proxy_top, "board_top1": board_top,
        "top1_match": top1, "spearman_rho": rho,
        "board_seeds": board_seeds, "wall_seconds": round(time.time() - t0, 1),
        "raw_board_rows": rows,
    }
    (OUT / "RSI_HO7_PROXY_BOARD.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps({"proxy_top1": proxy_top, "board_top1": board_top,
                      "match": top1, "spearman": rho,
                      "proxy": proxy_scores, "board": board}, indent=1))

    if not top1:
        payload["confirm_status"] = "NOT_RUN_PROXY_TOP1_MISMATCH"
        (OUT / "RSI_HO7_PROXY_BOARD.json").write_text(json.dumps(payload, indent=2) + "\n")
        return

    # Confirm the proxy-selected candidate against CM on fresh drand seeds.
    dr = get_drand_beacon(); b = bytes.fromhex(dr["randomness"])
    seeds, i = [], 0
    while len(seeds) < 48:
        s = int.from_bytes(hashlib.sha256(b + b"ho7proxy" + i.to_bytes(4, "big")).digest()[:4], "big") % 90000 + 1600000
        if s not in seeds:
            seeds.append(s)
        i += 1
    sel = next(a for a in NEW if a["name"] == proxy_top)
    pre = {"schema": "cain42.rsi_ho7.proxy_confirm.v1", "status_line": STATUS,
           "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           "selected_arch": sel, "proxy_scores": proxy_scores,
           "board_scores": board, "board_seeds": board_seeds,
           "proxy_top1_matched": top1, "spearman_rho": rho,
           "n_seeds": 48, "randomness_beacon": dr, "seeds": seeds,
           "primary": {"contrast": "PROXY_SELECTED - COMPUTE_MATCHED", "sesoi": 0.03,
                       "max_ops_ratio": 1.10, "require_zero_fp": True}}
    pre_p = OUT / "RSI_HO7_PROXY_PREREGISTRATION.json"
    pre_p.write_text(json.dumps(pre, indent=2) + "\n")
    ts_ok, tsa = tsr_stamp(pre_p)
    jobs = [("PROXY_SELECTED", s, sel) for s in seeds] + [("COMPUTE_MATCHED", s, sel) for s in seeds]
    with mp.get_context("fork").Pool(8, maxtasksperchild=20) as pool:
        cres = pool.map(confirm_job, jobs, chunksize=1)
    cb = {}
    for r in cres:
        if "error" not in r:
            cb.setdefault(r["arm"], {})[r["seed"]] = r
    v = lambda a: [cb[a][s]["unseen_5dom_solve"] for s in seeds]
    d = [x - y for x, y in zip(v("PROXY_SELECTED"), v("COMPUTE_MATCHED"))]
    m, sd = st.fmean(d), st.stdev(d); se = sd / math.sqrt(len(d)); q = 2.010
    ops_ratio = (st.fmean(cb["PROXY_SELECTED"][s]["full_ops"] for s in seeds) /
                 st.fmean(cb["COMPUTE_MATCHED"][s]["full_ops"] for s in seeds))
    fp = sum(cb["PROXY_SELECTED"][s]["false_positives"] for s in seeds)
    passed = bool(m >= 0.03 and m - q * se > 0 and ops_ratio <= 1.10 and fp == 0)
    payload["confirm_status"] = "CONFIRMED" if passed else "NOT_CONFIRMED"
    payload["confirm"] = {"selected": proxy_top, "mean_diff": round(m, 6),
                          "ci95": [round(m - q * se, 6), round(m + q * se, 6)],
                          "ops_ratio": round(ops_ratio, 4), "fp": fp,
                          "rfc3161_verified": ts_ok, "tsa": tsa,
                          "verdict": "PROXY_SELECTOR_SUPPORTED" if passed else "PROXY_SELECTOR_NOT_SUPPORTED"}
    payload["raw_confirm_rows"] = cres
    (OUT / "RSI_HO7_PROXY_BOARD.json").write_text(json.dumps(payload, indent=2) + "\n")
    print(json.dumps(payload["confirm"], indent=1))


if __name__ == "__main__":
    main()
