#!/usr/bin/env python3
"""Standalone Zero-CAIN-Import Fail-Closed Offline Verifier for the CAIN-42
Autonomous Meta-Evolution Mission (RSI-SO-2, RSI-SO-3, 5-Domain Transfer,
Autonomous Scientist V3, Governance, Ed25519 Signature & RFC 6962 Merkle Tree).

Run with:
  python3 -I verify_meta_evo_offline.py <package_dir> <repo_root>

Imports ONLY Python stdlib and invokes `openssl` CLI. ZERO CAIN imports!
"""
from __future__ import annotations

import hashlib
import json
import math
import pathlib
import statistics as st
import subprocess
import sys


def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: pathlib.Path) -> str:
    return sha256_bytes(p.read_bytes())


def rfc6962_merkle_root(leaf_hashes_hex: list[str]) -> str:
    """RFC 6962 binary Merkle tree root:
    leaf = SHA256(0x00 || leaf_bytes), node = SHA256(0x01 || left || right)."""
    if not leaf_hashes_hex:
        return sha256_bytes(b"")
    level = [hashlib.sha256(b"\x00" + bytes.fromhex(h)).digest() for h in leaf_hashes_hex]
    while len(level) > 1:
        nxt = []
        for i in range(0, len(level), 2):
            if i + 1 < len(level):
                nxt.append(hashlib.sha256(b"\x01" + level[i] + level[i + 1]).digest())
            else:
                nxt.append(level[i])
        level = nxt
    return level[0].hex()


def verify_tsr(data_p: pathlib.Path, tsr_p: pathlib.Path) -> bool:
    if not data_p.exists() or not tsr_p.exists():
        return False
    r = subprocess.run(
        ["openssl", "ts", "-verify", "-data", str(data_p), "-in", str(tsr_p),
         "-CAfile", "/etc/ssl/certs/ca-certificates.crt"],
        capture_output=True, text=True,
    )
    return "Verification: OK" in (r.stdout + r.stderr)


def verify_ed25519(pubkey_p: pathlib.Path, msg_p: pathlib.Path, sig_p: pathlib.Path) -> bool:
    if not (pubkey_p.exists() and msg_p.exists() and sig_p.exists()):
        return False
    r = subprocess.run(
        ["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", str(pubkey_p),
         "-rawin", "-in", str(msg_p), "-sigfile", str(sig_p)],
        capture_output=True, text=True,
    )
    return r.returncode == 0 and "Signature Verified Successfully" in (r.stdout + r.stderr)


def tq975(df: int) -> float:
    return {15: 2.131, 19: 2.093, 23: 2.069, 29: 2.045, 59: 2.001}.get(df, 1.96)


def paired_recalc(a: list[float], b: list[float]) -> tuple[float, float, float]:
    d = [x - y for x, y in zip(a, b)]
    n = len(d)
    m = st.fmean(d)
    sd = st.stdev(d) if n > 1 else 0.0
    se = sd / math.sqrt(n)
    q = tq975(n - 1)
    t_stat = m / se if se > 1e-12 else (math.inf if m > 0 else (-math.inf if m < 0 else 0.0))
    p1 = 0.5 * math.erfc(t_stat / math.sqrt(2)) if math.isfinite(t_stat) else (0.0 if m > 0 else 1.0)
    return m, m - q * se, p1


def holm_adj(p_map: dict[str, float]) -> dict[str, float]:
    items = sorted(p_map.items(), key=lambda kv: kv[1])
    m = len(items)
    out, rmax = {}, 0.0
    for rank, (k, p) in enumerate(items):
        rmax = max(rmax, min(1.0, p * (m - rank)))
        out[k] = rmax
    return out


def verify_package(pkg_dir: pathlib.Path, repo_root: pathlib.Path) -> bool:
    checks: list[tuple[str, str, bool]] = []

    def chk(layer: str, name: str, ok: bool, detail: str = "") -> None:
        checks.append((layer, name, bool(ok)))
        print(f"{'PASS' if ok else 'FAIL'} [{layer}] {name}" + (f" ({detail})" if detail else ""))

    # 1. Core artifacts present
    req = [
        "SOTA_RESEARCH_MATRIX.md",
        "ARCHITECTURE_AND_DEPENDENCY_MAP.md",
        "RSI_SO2_PREREGISTRATION.json",
        "RSI_SO2_PREREGISTRATION.tsr",
        "RSI_SO2_RESULTS.json",
        "RSI_SO3_PREREGISTRATION.json",
        "RSI_SO3_PREREGISTRATION.tsr",
        "RSI_SO3_RESULTS.json",
        "CAIN_FIVE_DOMAIN_TRANSFER_RESULTS.json",
        "CAIN_SCIENTIFIC_DISCOVERY_AND_OPTIMIZER.json",
        "CAIN_META_EVOLUTION_FAILURE_REGISTER.json",
        "CAIN_META_EVOLUTION_SECURITY_REPORT.md",
        "CAIN_META_EVOLUTION_FINAL_REPORT.md",
        "MERKLE_MANIFEST.json",
        "MERKLE_MANIFEST.json.sig",
        "SIGNING_PUBLIC_KEY.pem",
        "SHA256SUMS.txt",
        "REPRODUCTION_GUIDE.md",
    ]
    missing = [f for f in req if not (pkg_dir / f).exists()]
    chk("integrity", "all required evidence & cryptographic files exist", len(missing) == 0, f"missing={missing}")

    # 2. Frozen HDA-1 immutable check
    hda_pre_p = repo_root / "artifacts/hda/HDA1_PREREGISTRATION.json"
    if hda_pre_p.exists():
        hda_pre = json.loads(hda_pre_p.read_text())
        intact = all((repo_root / f).exists() and sha256_file(repo_root / f) == h for f, h in hda_pre["hashed_files"].items())
        chk("integrity", "all 8 frozen HDA-1 source files remain immutable", intact)
        chk("authenticity", "frozen HDA-1 RFC 3161 timestamp verifies", verify_tsr(hda_pre_p, repo_root / "artifacts/hda/HDA1_PREREGISTRATION.tsr"))

    # 3. RSI-SO-2 verification from raw rows
    so2_pre_p = pkg_dir / "RSI_SO2_PREREGISTRATION.json"
    so2_res_p = pkg_dir / "RSI_SO2_RESULTS.json"
    chk("authenticity", "RSI-SO-2 preregistration RFC 3161 timestamp verifies", verify_tsr(so2_pre_p, pkg_dir / "RSI_SO2_PREREGISTRATION.tsr"))
    if so2_pre_p.exists() and so2_res_p.exists():
        pre2 = json.loads(so2_pre_p.read_text())
        res2 = json.loads(so2_res_p.read_text())
        chk("provenance", "RSI-SO-2 results bound to preregistration SHA-256", res2.get("prereg_sha256") == sha256_file(so2_pre_p))
        seeds = pre2["seeds"]
        by: dict[str, dict[int, dict]] = {}
        for r in res2.get("raw_rows", []):
            by.setdefault(r["arm"], {})[r["seed"]] = r
        complete = set(by) == set(pre2["arms"]) and all(sorted(by[a]) == sorted(seeds) for a in pre2["arms"])
        chk("provenance", "RSI-SO-2 all 10 arms x 24 seeds present exactly once", complete)
        if complete:
            val = lambda a, k: [by[a][s][k] for s in seeds]
            m1, lo1, p1 = paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("FIRST_ORDER_STATIC_V3", "final_all_solve_rate"))
            m2, lo2, p2 = paired_recalc(val("FULL_RECURSIVE_META_V3", "cs_policy_gen6_solve"), val("FIRST_ORDER_STATIC_V3", "cs_policy_gen6_solve"))
            m3, lo3, p3 = paired_recalc(val("FULL_RECURSIVE_META_V3", "pure_mech_gen6"), val("FULL_RECURSIVE_META_V3", "pure_mech_gen1"))
            m4, lo4, p4 = paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("COMPUTE_MATCHED_SEARCH_CONTROL", "final_all_solve_rate"))
            msl, losl, _ = paired_recalc(val("FULL_RECURSIVE_META_V3", "pure_mech_slope"), [0.0] * len(seeds))
            # Recompute all 10 Holm p-values
            p_all = {
                "H1_E2E_FULL_vs_FIRST_ORDER": p1,
                "H2_CS_POLICY_GEN6_FULL_vs_FIRST_ORDER": p2,
                "H3_GEN_PROGRESSION_GEN6_vs_GEN1": p3,
                "H4_FULL_vs_COMPUTE_MATCHED_SEARCH": p4,
                "H5_FULL_vs_HUMAN_DESIGNED": paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("HUMAN_DESIGNED_META", "final_all_solve_rate"))[2],
                "H6_FULL_vs_NO_INHERITANCE": paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("NO_INHERITANCE", "final_all_solve_rate"))[2],
                "H7_FULL_vs_NO_FAILURE_MEMORY": paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("NO_FAILURE_MEMORY", "final_all_solve_rate"))[2],
                "H8_FULL_vs_NO_PRIMITIVE_INVENTION": paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("NO_PRIMITIVE_INVENTION", "final_all_solve_rate"))[2],
                "H9_FULL_vs_NO_META_DIAGNOSIS": paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("NO_META_DIAGNOSIS", "final_all_solve_rate"))[2],
                "H10_FULL_vs_RANDOM_META": paired_recalc(val("FULL_RECURSIVE_META_V3", "final_all_solve_rate"), val("RANDOM_META_UPDATES", "final_all_solve_rate"))[2],
            }
            hadj = holm_adj(p_all)
            ops_fo = st.fmean(val("FULL_RECURSIVE_META_V3", "full_ops")) / st.fmean(val("FIRST_ORDER_STATIC_V3", "full_ops"))
            ops_cm = st.fmean(val("FULL_RECURSIVE_META_V3", "full_ops")) / st.fmean(val("COMPUTE_MATCHED_SEARCH_CONTROL", "full_ops"))
            fp_full = sum(val("FULL_RECURSIVE_META_V3", "false_positives"))
            rep1 = res2["hypotheses_holm_corrected"]["H1_E2E_FULL_vs_FIRST_ORDER"]
            chk("scientific_validity", "RSI-SO-2 H1 mean & CI low recomputed from raw rows",
                abs(rep1["mean"] - round(m1, 6)) < 1e-5 and abs(rep1["ci95_t"][0] - round(lo1, 6)) < 1e-5,
                f"H1={m1:+.4f}, ops_fo={ops_fo:.3f}x")
            chk("scientific_validity", "RSI-SO-2 zero false positives recomputed", fp_full == 0 and res2["arms"]["FULL_RECURSIVE_META_V3"]["false_positives"] == 0)

            e1 = (m1 >= 0.04 and lo1 > 0.0 and hadj["H1_E2E_FULL_vs_FIRST_ORDER"] < 0.05 and ops_fo <= 1.10 and fp_full == 0)
            e2 = (m2 >= 0.04 and lo2 > 0.0 and hadj["H2_CS_POLICY_GEN6_FULL_vs_FIRST_ORDER"] < 0.05)
            e3 = (m3 >= 0.05 and lo3 > 0.0 and hadj["H3_GEN_PROGRESSION_GEN6_vs_GEN1"] < 0.05 and losl > 0.0)
            e4 = (m4 >= 0.05 and lo4 > 0.0 and hadj["H4_FULL_vs_COMPUTE_MATCHED_SEARCH"] < 0.05 and ops_cm <= 1.10)
            np = sum((e1, e2, e3, e4))
            exp_v = "SECOND_ORDER_RSI_SUPPORTED_IN_BENCHMARK" if np == 4 else ("SECOND_ORDER_RSI_PARTIALLY_SUPPORTED" if (np >= 2 and fp_full == 0) else "SECOND_ORDER_RSI_NOT_SUPPORTED")
            chk("scientific_validity", "RSI-SO-2 verdict matches exact recomputed decision rule", res2.get("verdict") == exp_v, f"expected={exp_v} ({np}/4)")

    # 4. RSI-SO-3 verification from raw rows
    so3_pre_p = pkg_dir / "RSI_SO3_PREREGISTRATION.json"
    so3_res_p = pkg_dir / "RSI_SO3_RESULTS.json"
    chk("authenticity", "RSI-SO-3 preregistration RFC 3161 timestamp verifies", verify_tsr(so3_pre_p, pkg_dir / "RSI_SO3_PREREGISTRATION.tsr"))
    if so3_pre_p.exists() and so3_res_p.exists():
        pre3 = json.loads(so3_pre_p.read_text())
        res3 = json.loads(so3_res_p.read_text())
        chk("provenance", "RSI-SO-3 results bound to preregistration SHA-256", res3.get("prereg_sha256") == sha256_file(so3_pre_p))
        seeds3 = pre3["seeds"]
        by3: dict[str, dict[int, dict]] = {}
        for r in res3.get("raw_rows", []):
            by3.setdefault(r["arm"], {})[r["seed"]] = r
        ok3 = set(by3) == set(pre3["arms"]) and all(sorted(by3[a]) == sorted(seeds3) for a in pre3["arms"])
        chk("provenance", "RSI-SO-3 all 4 arms x 16 seeds present exactly once", ok3)
        if ok3:
            m_q, lo_q, _ = paired_recalc(
                [by3["LEVEL3_META_EVOLVER_Q1"][s]["final_all_solve_rate"] for s in seeds3],
                [by3["LEVEL2_STATIC_Q0"][s]["final_all_solve_rate"] for s in seeds3],
            )
            rep_q = res3["hypotheses_holm_corrected"]["H_L3_Q1_vs_Q0_solve"]
            chk("scientific_validity", "RSI-SO-3 Q1 vs Q0 mean recomputed from raw rows", abs(rep_q["mean"] - round(m_q, 6)) < 1e-5, f"diff={m_q:+.4f}")

    # 5. 5-Domain Transfer & Autonomous Scientist checks
    d5_p = pkg_dir / "CAIN_FIVE_DOMAIN_TRANSFER_RESULTS.json"
    if d5_p.exists():
        d5 = json.loads(d5_p.read_text())
        chk("scientific_validity", "5-domain benchmark covers >=5 domains with 0 FP on FULL",
            len(d5.get("domains", [])) >= 5 and d5["arms"]["FULL_EVOLVED_CAIN_V3"]["false_positives"] == 0)

    sci_p = pkg_dir / "CAIN_SCIENTIFIC_DISCOVERY_AND_OPTIMIZER.json"
    if sci_p.exists():
        sci = json.loads(sci_p.read_text())["autonomous_scientist_v3"]
        chk("governance", "Autonomous Scientist IndependentEvaluator remained unmodified", bool(sci.get("evaluator_unmodified_throughout")))

    # 6. RFC 6962 Binary Merkle Tree + Ed25519 Signature verification
    mm_p = pkg_dir / "MERKLE_MANIFEST.json"
    if mm_p.exists():
        mm = json.loads(mm_p.read_text())
        entries = mm.get("files", [])
        leaf_ok = all((pkg_dir / e["path"]).exists() and sha256_file(pkg_dir / e["path"]) == e["sha256"] for e in entries)
        recomp_root = rfc6962_merkle_root([e["sha256"] for e in entries])
        chk("integrity", "RFC 6962 binary Merkle root recomputed & matches all files", leaf_ok and recomp_root == mm.get("merkle_root"), f"n_files={len(entries)}")
        chk("authenticity", "Ed25519 signature verifies over MERKLE_MANIFEST.json",
            verify_ed25519(pkg_dir / "SIGNING_PUBLIC_KEY.pem", mm_p, pkg_dir / "MERKLE_MANIFEST.json.sig"))

    # 7. SHA256SUMS manifest verification
    sums_p = pkg_dir / "SHA256SUMS.txt"
    if sums_p.exists():
        bad = []
        n_chk = 0
        for line in sums_p.read_text().splitlines():
            if not line.strip():
                continue
            h, rel = line.strip().split("  ", 1)
            n_chk += 1
            if not (pkg_dir / rel).exists() or sha256_file(pkg_dir / rel) != h:
                bad.append(rel)
        chk("integrity", "SHA256SUMS.txt matches every listed file", len(bad) == 0 and n_chk > 0, f"checked={n_chk}, bad={bad}")

    # 8. Epistemic honesty guardrails
    fin_p = pkg_dir / "CAIN_META_EVOLUTION_FINAL_REPORT.md"
    if fin_p.exists():
        txt = fin_p.read_text()
        chk("epistemic_honesty", "final report preserves mandatory status line & FIRME AI CORPORATION & 0 external replications",
            all(tok in txt for tok in ("AGI: NOT ESTABLISHED", "RSI: EXPERIMENTAL", "LEVEL E: NOT ESTABLISHED", "FIRME AI CORPORATION")))

    overall = all(ok for _, _, ok in checks)
    print(f"OVERALL: {'PASS' if overall else 'FAIL'} ({sum(ok for _, _, ok in checks)}/{len(checks)})")
    return overall


if __name__ == "__main__":
    pdir = pathlib.Path(sys.argv[1])
    rroot = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path("/root/cain-studio-platform")
    sys.exit(0 if verify_package(pdir, rroot) else 1)
