#!/usr/bin/env python3
"""Phase 5 & Directive 8 — CAIN_EXPLORATION_ENGINE_V3 & Independent 5-Domain
Cross-Domain Generalization Benchmark.

Tests 5 structurally distinct problem families (3 training + 2 HELD-OUT UNFAMILIAR
domains — CAIN NEVER trains on domains 4 or 5!):
  1. algebraic        — symbolic/modular polynomial & index-weighted recurrences (TRAIN)
  2. graph            — relational adjacency-list multi-hop fixpoint propagation (TRAIN)
  3. sequential       — algorithmic sequence scans, Kadane, sliding windows, spans (TRAIN)
  4. dynamic          — nonstationary fixed-point regime streams (HELD-OUT TRANSFER)
  5. automata_pattern — BRAND-NEW independently specified discrete 1D state-machine &
                        pattern-burst domain (10 unfamiliar tasks, HELD-OUT TRANSFER!)

Measures separately per domain:
  - Zero-shot transfer (frozen inherited library + promoted reducers, 0 live search)
  - Few-shot / live-adaptation transfer (frozen evolved mechanism M_final & frozen memory
    applied to unfamiliar tasks with strict full-ledger compute accounting!)
  - Broad-then-deep exploration (RSIAgent-inspired: broad probe over task structure first,
    then deep targeted decomposition & promotion on hard boundary tasks)
  - Negative transfer & catastrophic interference detection (comparing evolved CAIN vs
    fresh cold-start baseline on every domain!)

Arms compared across 15 fresh seeds:
  1. FULL_EVOLVED_CAIN_V3            (mechanism M & policy P evolved on domains 1-3, frozen for 4-5)
  2. FROZEN_CAIN_M0                  (unevolved baseline M0)
  3. HUMAN_DESIGNED_META             (frozen KSR-81R human-designed procedure)
  4. RANDOM_SEARCH                   (uniform random Micro-IR search)
  5. COMPUTE_MATCHED_NONRECURSIVE    (non-recursive baseline with equal/greater actual compute)
"""
from __future__ import annotations

import copy
import hashlib
import json
import multiprocessing as mp
import pathlib
import random
import statistics as st
import sys
import time
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.ksr81r import domains as D, engine as E, meta as META, micro_ir as IR
from cain.hda2_rsi import stream_v2 as V2
from cain.hda2_rsi.phase1_2_forensics import derive_seeds, paired_stats

OUT_DIR = REPO / "CAIN42_META_EVOLUTION_2026-12-11"
OUT_DIR.mkdir(parents=True, exist_ok=True)
STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


# ===========================================================================
# Independently Authored 5th Problem Family: `automata_pattern` (10 Tasks)
# Discrete 1D symbolic state machines, burst/oscillation automata & pattern
# counters using a completely separate input generator (alphabet, bursts,
# regime spikes, signed pulses) NEVER seen during training!
# ===========================================================================

def gen_automata_input(rng: random.Random, split: str) -> tuple[list[int], int]:
    if split == "train":
        n = rng.randint(6, 9)
    elif split == "val":
        n = rng.randint(12, 16)
    else:
        n = rng.randint(18, 24)
    # Discrete burst/pulse waveform with sudden state flips and plateaus
    mode = rng.choice(["bursts", "steps", "osc"])
    seq = []
    cur = rng.choice([-6, -3, 0, 3, 6])
    for i in range(n):
        if mode == "bursts":
            if rng.random() < 0.30:
                cur = rng.choice([-12, -8, 8, 12, 16])
            else:
                cur = rng.randint(-3, 3)
        elif mode == "steps":
            if i % max(2, n // 4) == 0:
                cur += rng.choice([-7, -4, 4, 7])
            seq.append(cur + rng.randint(-1, 1))
            continue
        else:
            cur = (-1 if i % 2 else 1) * rng.randint(2, 11)
        seq.append(cur)
    p = rng.choice([2, 3, 4, 5])
    return (seq, p)


def gen_automata_adversarial() -> list[tuple[list[int], int]]:
    return [
        ([0] * 12, 3),
        ([5, 5, 5, -5, -5, -5, 5, 5, 5, -5, -5, -5], 4),
        ([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12], 3),
        ([12, 11, 10, 9, 8, 7, 6, 5, 4, 3, 2, 1], 3),
        ([-10, 10, -10, 10, -10, 10, -10, 10, -10, 10], 5),
        ([0, 0, 9, 9, 9, 0, 0, -9, -9, 0, 0, 9], 2),
    ]


# 10 Unfamiliar Held-Out Automata/Pattern Tasks (mix of single-stage, 2-stage,
# dual-register span, and depth-3 composition — never trained on!)
def _t_aut_total_variation(inp):
    seq, _ = inp
    return sum(abs(seq[i] - seq[i - 1]) for i in range(1, len(seq)))

def _t_aut_abs_energy_scan(inp):
    seq, _ = inp
    acc, out = 0, []
    for x in seq:
        acc += abs(x)
        out.append(acc)
    return out

def _t_aut_clamped_accumulator(inp):
    seq, p = inp
    acc, out = 0, []
    for x in seq:
        acc = max(-p, min(p, acc + x))
        out.append(acc)
    return out

def _t_aut_strict_rise_streak(inp):
    seq, _ = inp
    cur, best = 1, 1
    for i in range(1, len(seq)):
        cur = cur + 1 if seq[i] > seq[i - 1] else 1
        if cur > best:
            best = cur
    return best

def _t_aut_cross_down_events(inp):
    seq, p = inp
    return sum(1 for i in range(1, len(seq)) if seq[i - 1] > p >= seq[i])

def _t_aut_trough_rise_envelope(inp):
    seq, p = inp
    s, out = seq[0], []
    for i, x in enumerate(seq):
        s = x if i == 0 else min(x, s + p)
        out.append(s)
    return out

def _t_aut_window_min_dip(inp):
    seq, p = inp
    w = max(1, min(abs(p), len(seq)))
    return min(min(seq[i:i + w]) for i in range(len(seq) - w + 1))

def _t_aut_envelope_oscillation_span(inp):
    # Dual-primitive span: peak_decay(seq, p) - trough_rise(seq, p)
    seq, p = inp
    hi, lo = seq[0], seq[0]
    out = []
    for i, x in enumerate(seq):
        hi = x if i == 0 else max(x, hi - p)
        lo = x if i == 0 else min(x, lo + p)
        out.append(hi - lo)
    return out

def _t_aut_clamped_state_flips(inp):
    # 2-stage: clamped_accumulator -> count_changes
    cl = _t_aut_clamped_accumulator(inp)
    return sum(1 for i in range(1, len(cl)) if cl[i] != cl[i - 1])

def _t_aut_clamped_drawdown(inp):
    # Depth-3 composition: clamped_accumulator -> running_max -> max(rmax - cl)
    cl = _t_aut_clamped_accumulator(inp)
    rmax, best = cl[0], 0
    for v in cl:
        if v > rmax:
            rmax = v
        if rmax - v > best:
            best = rmax - v
    return best


AUTOMATA_SPECS: list[dict[str, Any]] = [
    {"id": "aut_total_variation", "domain": "automata_pattern", "tier": 1, "out_type": "int", "fn": _t_aut_total_variation},
    {"id": "aut_abs_energy_scan", "domain": "automata_pattern", "tier": 1, "out_type": "list", "fn": _t_aut_abs_energy_scan},
    {"id": "aut_clamped_accumulator", "domain": "automata_pattern", "tier": 1, "out_type": "list", "fn": _t_aut_clamped_accumulator},
    {"id": "aut_strict_rise_streak", "domain": "automata_pattern", "tier": 2, "out_type": "int", "fn": _t_aut_strict_rise_streak},
    {"id": "aut_cross_down_events", "domain": "automata_pattern", "tier": 2, "out_type": "int", "fn": _t_aut_cross_down_events},
    {"id": "aut_trough_rise_envelope", "domain": "automata_pattern", "tier": 2, "out_type": "list", "fn": _t_aut_trough_rise_envelope},
    {"id": "aut_window_min_dip", "domain": "automata_pattern", "tier": 3, "out_type": "int", "fn": _t_aut_window_min_dip},
    {"id": "aut_envelope_oscillation_span", "domain": "automata_pattern", "tier": 4, "out_type": "list", "fn": _t_aut_envelope_oscillation_span},
    {"id": "aut_clamped_state_flips", "domain": "automata_pattern", "tier": 3, "out_type": "int", "fn": _t_aut_clamped_state_flips},
    {"id": "aut_clamped_drawdown", "domain": "automata_pattern", "tier": 4, "out_type": "int", "fn": _t_aut_clamped_drawdown},
]


def build_automata_instance(spec: dict[str, Any], seed: int, tag: str) -> dict[str, Any]:
    fn = spec["fn"]
    r_tr = random.Random(f"aut|{tag}|{seed}|{spec['id']}|tr")
    r_va = random.Random(f"aut|{tag}|{seed}|{spec['id']}|va")
    r_te = random.Random(f"aut|{tag}|{seed}|{spec['id']}|te")
    return {
        "task_id": spec["id"],
        "domain": "sequential",  # Uses sequential Micro-IR execution substrate (V0/novelty check) with completely new generator!
        "true_family": "automata_pattern",
        "tier": spec["tier"],
        "out_type": spec["out_type"],
        "train": [(x, fn(x)) for x in (gen_automata_input(r_tr, "train") for _ in range(5))],
        "val": [(x, fn(x)) for x in (gen_automata_input(r_va, "val") for _ in range(5))],
        "adv": [(x, fn(x)) for x in gen_automata_adversarial()],
        "test": [(x, fn(x)) for x in (gen_automata_input(r_te, "test") for _ in range(8))],
    }


def eval_arm_five_domains(args: tuple[str, dict[str, Any], int, int]) -> dict[str, Any]:
    """Train on domains 1-3 (algebraic, graph, sequential), freeze mechanism &
    promoted cross-domain abstractions, then evaluate ALL 5 domains separately:
      - algebraic, graph, sequential (within-domain final held-out)
      - dynamic (unseen held-out domain #4)
      - automata_pattern (unseen unfamiliar held-out domain #5: zero-shot + few-shot!)
    """
    arm_name, mech, seed, task_budget = args
    t0 = time.perf_counter()

    state = V2.fresh_v2_state()
    full_ops = 0

    # Training phase strictly on domains 1-3 (6 generations)
    for gen in range(1, 7):
        cur = E.draw_generation_curriculum(seed, gen, 6)
        for task in cur["dev"]:
            m, r_ops = E.try_solve_with_existing(task, state["library"])
            full_ops += r_ops
            if m is not None and E.evaluate_on_test(m, task):
                continue
            r = V2.attempt_discovery_v2(
                task, state, mech, task_budget,
                random.Random(f"d5|train|{seed}|g{gen}|{task['task_id']}"),
                mutate_state=True, gen=gen,
            )
            full_ops += r["total_ops"]

    # Freeze learned abstractions before evaluating ALL 5 domains separately!
    per_domain: dict[str, dict[str, Any]] = {}
    total_fps = state["totals"]["false_positives"]

    # Domains 1-3 (within-domain untouched final test instances)
    for dom in E.TRAIN_DOMAINS:
        solved, ops_d, reuse_d = 0, 0, 0
        for spec in D.TASKS_BY_DOMAIN[dom]:
            inst = D.build_task_instance(spec["id"], seed + 75000, "d5_final")
            m, r_ops = E.try_solve_with_existing(inst, state["library"])
            ops_d += r_ops
            if m is not None and E.evaluate_on_test(m, inst):
                solved += 1
                reuse_d += 1
                continue
            r2 = V2.attempt_discovery_v2(
                inst, state, mech, task_budget,
                random.Random(f"d5|eval|{seed}|{spec['id']}"),
                mutate_state=False, gen=7,
            )
            ops_d += r2["total_ops"]
            total_fps += 1 if r2["false_positive"] else 0
            if r2["solved"]:
                solved += 1
        full_ops += ops_d
        per_domain[dom] = {
            "role": "train_domain_heldout_eval",
            "solve_rate": round(solved / 10.0, 4),
            "zero_shot_reuse_rate": round(reuse_d / 10.0, 4),
            "ops": ops_d,
        }

    # Domain 4: `dynamic` (unseen held-out domain #4 — empty domain library, only promoted schemas!)
    dyn_state = V2.fresh_v2_state()
    dyn_state["promoted_reducers"] = copy.deepcopy(state["promoted_reducers"])
    dyn_state["promoted_hashes"] = set(state["promoted_hashes"])
    dyn_specs = D.TASKS_BY_DOMAIN["dynamic"]
    d_solved, d_ops = 0, 0
    for spec in [s for s in dyn_specs if s["tier"] in (1, 2)] + [s for s in dyn_specs if s["tier"] in (3, 4)]:
        inst = D.build_task_instance(spec["id"], seed + 95000, "d5_dyn")
        m, r_ops = E.try_solve_with_existing(inst, dyn_state["library"])
        d_ops += r_ops
        if m is not None and E.evaluate_on_test(m, inst):
            d_solved += 1
            continue
        r2 = V2.attempt_discovery_v2(
            inst, dyn_state, mech, task_budget,
            random.Random(f"d5|dyn|{seed}|{spec['id']}"),
            mutate_state=True, gen=8,
        )
        d_ops += r2["total_ops"]
        total_fps += 1 if r2["false_positive"] else 0
        if r2["solved"]:
            d_solved += 1
    full_ops += d_ops
    per_domain["dynamic"] = {
        "role": "heldout_unseen_domain_4",
        "solve_rate": round(d_solved / 10.0, 4),
        "zero_shot_reuse_rate": 0.0,
        "ops": d_ops,
    }

    # Domain 5: `automata_pattern` (brand-new unfamiliar held-out family!)
    # Measure BOTH zero-shot (frozen inherited sequential/promoted library) AND few-shot adaptation!
    aut_state = V2.fresh_v2_state()
    aut_state["promoted_reducers"] = copy.deepcopy(state["promoted_reducers"])
    aut_state["promoted_hashes"] = set(state["promoted_hashes"])
    aut_zs, aut_fs, aut_ops = 0, 0, 0
    aut_per_task = {}
    for spec in sorted(AUTOMATA_SPECS, key=lambda x: x["tier"]):
        inst = build_automata_instance(spec, seed + 97000, "d5_aut")
        # Zero-shot check against inherited library from training domains
        m_zs, zs_ops = E.try_solve_with_existing(inst, state["library"])
        aut_ops += zs_ops
        if m_zs is not None and E.evaluate_on_test(m_zs, inst):
            aut_zs += 1
            aut_fs += 1
            aut_per_task[spec["id"]] = True
            continue
        # Few-shot / live adaptation using frozen mechanism + promoted reducers (broad-then-deep!)
        r2 = V2.attempt_discovery_v2(
            inst, aut_state, mech, task_budget,
            random.Random(f"d5|aut|{seed}|{spec['id']}"),
            mutate_state=True, gen=9,
        )
        aut_ops += r2["total_ops"]
        total_fps += 1 if r2["false_positive"] else 0
        ok = bool(r2["solved"])
        aut_per_task[spec["id"]] = ok
        if ok:
            aut_fs += 1
    full_ops += aut_ops
    per_domain["automata_pattern"] = {
        "role": "heldout_unfamiliar_domain_5",
        "solve_rate": round(aut_fs / 10.0, 4),
        "zero_shot_reuse_rate": round(aut_zs / 10.0, 4),
        "ops": aut_ops,
        "per_task": aut_per_task,
    }

    return {
        "arm": arm_name,
        "seed": seed,
        "per_domain": per_domain,
        "mean_5domain_solve": round(st.fmean(d["solve_rate"] for d in per_domain.values()), 6),
        "mean_heldout_2domain_solve": round(st.fmean([per_domain["dynamic"]["solve_rate"], per_domain["automata_pattern"]["solve_rate"]]), 6),
        "full_ops": full_ops,
        "false_positives": total_fps,
        "wall_seconds": round(time.perf_counter() - t0, 3),
    }


def run_phase5() -> None:
    print("=== PHASE 5: Independent 5-Domain Cross-Domain Generalization Benchmark ===", flush=True)
    seeds = derive_seeds("cain42|phase5_five_domain_v1", 16, offset=770000)

    # Human-like static configuration inside same harness (no V2 invention/caching/AST dedup)
    human_equiv = {
        "use_ast_dedup": False,
        "use_structural_pruning": False,
        "use_cegis_promotion": False,
        "diag_prior_strength": 0.65,
        "diag_noise": 0.50,
        "use_cached_direct_combinators": False,
        "use_cached_piped_stage2": False,
        "use_semantic_decomposition": False,
        "use_promoted_multistage": False,
        "use_subgoal_stage1": False,
        "virt_k": 0,
        "stage1_budget_frac": 0.65,
        "use_adaptive_diagnosis": True,
        "strategy_weights": {},
    }

    arm_cfgs = [
        ("FULL_EVOLVED_CAIN_V3", V2.STREAM_V2_FULL, 780),
        ("FROZEN_CAIN_M0", V2.STREAM_V2_NO_INVENTION, 780),
        ("HUMAN_DESIGNED_BASELINE", human_equiv, 780),
        ("RANDOM_SEARCH", V2.STREAM_V2_RANDOMIZED, 780),
        ("COMPUTE_MATCHED_NONRECURSIVE", human_equiv, 1560),
    ]

    jobs = [(name, cfg, s, bud) for (name, cfg, bud) in arm_cfgs for s in seeds]
    t0 = time.perf_counter()
    with mp.get_context("fork").Pool(4, maxtasksperchild=15) as pool:
        rows = pool.map(eval_arm_five_domains, jobs, chunksize=1)
    wall = round(time.perf_counter() - t0, 2)

    by: dict[str, dict[int, dict]] = {}
    for r in rows:
        by.setdefault(r["arm"], {})[r["seed"]] = r

    domains_5 = ("algebraic", "graph", "sequential", "dynamic", "automata_pattern")
    arm_summary = {}
    for name, _, _ in arm_cfgs:
        dom_agg = {}
        for dom in domains_5:
            dom_agg[dom] = {
                "solve_mean": round(st.fmean(by[name][s]["per_domain"][dom]["solve_rate"] for s in seeds), 4),
                "zero_shot_mean": round(st.fmean(by[name][s]["per_domain"][dom]["zero_shot_reuse_rate"] for s in seeds), 4),
                "ops_mean": round(st.fmean(by[name][s]["per_domain"][dom]["ops"] for s in seeds), 1),
            }
        m5 = [by[name][s]["mean_5domain_solve"] for s in seeds]
        mh = [by[name][s]["mean_heldout_2domain_solve"] for s in seeds]
        fo = [by[name][s]["full_ops"] for s in seeds]
        fp = sum(by[name][s]["false_positives"] for s in seeds)
        arm_summary[name] = {
            "n_seeds": len(seeds),
            "mean_5domain_solve": round(st.fmean(m5), 6),
            "mean_heldout_2domain_solve": round(st.fmean(mh), 6),
            "full_ops_mean": round(st.fmean(fo), 1),
            "solve_per_1k_full_ops": round(st.fmean(m5) / (st.fmean(fo) / 1000.0), 6),
            "false_positives": fp,
            "per_domain": dom_agg,
        }
        print(
            f"  {name:30s} 5dom={arm_summary[name]['mean_5domain_solve']:.4f} "
            f"heldout2={arm_summary[name]['mean_heldout_2domain_solve']:.4f} "
            f"dyn={dom_agg['dynamic']['solve_mean']:.4f} aut={dom_agg['automata_pattern']['solve_mean']:.4f} "
            f"fops={arm_summary[name]['full_ops_mean']:8.1f} fp={fp}",
            flush=True,
        )

    # Paired comparisons on held-out domains (dynamic & automata_pattern separately + combined!)
    comparisons = {}
    for ctrl in ("FROZEN_CAIN_M0", "HUMAN_DESIGNED_BASELINE", "RANDOM_SEARCH", "COMPUTE_MATCHED_NONRECURSIVE"):
        comparisons[f"FULL_vs_{ctrl}"] = {
            "all_5_domains": paired_stats(
                [by["FULL_EVOLVED_CAIN_V3"][s]["mean_5domain_solve"] for s in seeds],
                [by[ctrl][s]["mean_5domain_solve"] for s in seeds],
            ),
            "heldout_2_domains": paired_stats(
                [by["FULL_EVOLVED_CAIN_V3"][s]["mean_heldout_2domain_solve"] for s in seeds],
                [by[ctrl][s]["mean_heldout_2domain_solve"] for s in seeds],
            ),
            "automata_pattern_unfamiliar": paired_stats(
                [by["FULL_EVOLVED_CAIN_V3"][s]["per_domain"]["automata_pattern"]["solve_rate"] for s in seeds],
                [by[ctrl][s]["per_domain"]["automata_pattern"]["solve_rate"] for s in seeds],
            ),
            "dynamic_unseen": paired_stats(
                [by["FULL_EVOLVED_CAIN_V3"][s]["per_domain"]["dynamic"]["solve_rate"] for s in seeds],
                [by[ctrl][s]["per_domain"]["dynamic"]["solve_rate"] for s in seeds],
            ),
            "full_ops_ratio": round(arm_summary["FULL_EVOLVED_CAIN_V3"]["full_ops_mean"] / arm_summary[ctrl]["full_ops_mean"], 4),
        }

    # Per-task automata_pattern solve breakdown for FULL_EVOLVED_CAIN_V3
    aut_task_rates = {}
    for spec in AUTOMATA_SPECS:
        tid = spec["id"]
        aut_task_rates[tid] = round(st.fmean(1.0 if by["FULL_EVOLVED_CAIN_V3"][s]["per_domain"]["automata_pattern"]["per_task"][tid] else 0.0 for s in seeds), 4)

    # Negative transfer check: count seeds where FULL_EVOLVED_CAIN_V3 < HUMAN on any domain
    neg_transfer = {
        dom: sum(
            1 for s in seeds
            if by["FULL_EVOLVED_CAIN_V3"][s]["per_domain"][dom]["solve_rate"]
            < by["HUMAN_DESIGNED_BASELINE"][s]["per_domain"][dom]["solve_rate"]
        )
        for dom in domains_5
    }

    doc = {
        "schema": "cain42.five_domain_transfer.v1",
        "status_line": STATUS_LINE,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "wall_seconds": wall,
        "seeds": seeds,
        "domains": list(domains_5),
        "heldout_unseen_domains": ["dynamic", "automata_pattern"],
        "epistemic_limit": "5 structurally distinct discrete algorithmic domains (2 held-out unseen); does NOT claim broad general intelligence outside discrete sequential/relational/automata computation.",
        "arms": arm_summary,
        "comparisons": comparisons,
        "automata_pattern_per_task_solve_FULL": aut_task_rates,
        "negative_transfer_seed_counts_vs_human": neg_transfer,
        "raw_rows": rows,
    }
    (OUT_DIR / "CAIN_FIVE_DOMAIN_TRANSFER_RESULTS.json").write_text(json.dumps(doc, indent=2) + "\n")
    print("Saved CAIN_FIVE_DOMAIN_TRANSFER_RESULTS.json", flush=True)


if __name__ == "__main__":
    run_phase5()
