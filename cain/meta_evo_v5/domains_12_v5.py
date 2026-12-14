#!/usr/bin/env python3
"""Mission 7 — Expanded 12-Domain Multi-Structure Generalization Frontier (104 Tasks).

Strict Separation:
  LODO Meta-Dev Domains (4, KSR-81R frozen — used ONLY for training / LODO meta-selection):
    1. algebraic
    2. graph
    3. sequential
    4. dynamic
  Completely Unseen Held-Out Evaluation Domains (8 — NEVER exposed during training or LODO!):
    5. automata_pattern          (1D discrete state-machine bursts & oscillations)
    6. symbolic_logic_boolean    (boolean circuits, parity, majority gates, SAT clauses)
    7. physics_conservation_ode  (discrete physics/ODE invariants, stencils, drawdowns)
    8. information_theory_coding (RLE, bursts, Hamming transitions, DPCM, checksums)
    9. optimization_scheduling   (makespan peaks, overload bursts, setup switches, slack spans)
   10. causal_counterfactual     (intervention regime shifts, lagged deltas, dose violations)
   11. program_transformation    (redundant repeats, live-register peak, peephole cancels, stride cost)
   12. adversarial_nonstationary (heavy-tailed outliers, alternating polarity traps, sparse zero-injects)

Every task provides strictly separated (train, adv, test, hidden_eval) splits.
"""
from __future__ import annotations

import pathlib
import random
import sys
from typing import Any, Callable

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.meta_evo_v4 import domains_8_v4 as D8


# ==============================================================================
# DOMAIN 9: OPTIMIZATION & SCHEDULING (8 tasks)
# ==============================================================================
def _o_overload_burst_max(xs: list[int]) -> int:
    # Longest contiguous segment where load > 0 (overload burst)
    best = cur = 0
    for v in xs:
        if v > 0: cur += 1; best = max(best, cur)
        else: cur = 0
    return best

def _o_win3_peak_load(xs: list[int]) -> int:
    # Peak 3-slot sliding window cumulative load
    return sum(xs) if len(xs) < 3 else max(xs[i] + xs[i + 1] + xs[i + 2] for i in range(len(xs) - 2))

def _o_setup_switches(xs: list[int]) -> int:
    # Job-type changeover setup count (adjacent distinct states)
    return sum(1 for i in range(1, len(xs)) if xs[i] != xs[i - 1])

def _o_total_rebalance_cost(xs: list[int]) -> int:
    # Total capacity ramp-up/down L1 adjustment cost
    return sum(abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1))

def _o_max_backlog_kadane(xs: list[int]) -> int:
    # Maximum contiguous net-arrival queue backlog (Kadane)
    cur = best = 0
    for v in xs:
        cur = max(0, cur + v)
        best = max(best, cur)
    return best

def _o_win3_load_imbalance_max(xs: list[int]) -> int:
    # Maximum 3-slot window range (max - min)
    return (max(xs) - min(xs)) if len(xs) < 3 else max(max(xs[i:i + 3]) - min(xs[i:i + 3]) for i in range(len(xs) - 2))

def _o_idle_to_busy_transitions(xs: list[int]) -> int:
    # Transitions from positive load to non-positive (completion edges)
    return sum(1 for i in range(len(xs) - 1) if xs[i] > 0 and xs[i + 1] <= 0)

def _o_makespan_slack_drawdown(xs: list[int]) -> int:
    # Worst drop from peak throughput
    if not xs: return 0
    pk, dd = xs[0], 0
    for v in xs:
        if v > pk: pk = v
        if pk - v > dd: dd = pk - v
    return dd

OPT_SCHED_TASKS: list[dict[str, Any]] = [
    {"id": "opt_overload_burst_max", "domain": "optimization_scheduling", "tier": 3, "out_type": "int", "fn": _o_overload_burst_max},
    {"id": "opt_win3_peak_load", "domain": "optimization_scheduling", "tier": 3, "out_type": "int", "fn": _o_win3_peak_load},
    {"id": "opt_setup_switches", "domain": "optimization_scheduling", "tier": 2, "out_type": "int", "fn": _o_setup_switches},
    {"id": "opt_rebalance_l1_cost", "domain": "optimization_scheduling", "tier": 2, "out_type": "int", "fn": _o_total_rebalance_cost},
    {"id": "opt_max_backlog_kadane", "domain": "optimization_scheduling", "tier": 3, "out_type": "int", "fn": _o_max_backlog_kadane},
    {"id": "opt_win3_imbalance_max", "domain": "optimization_scheduling", "tier": 4, "out_type": "int", "fn": _o_win3_load_imbalance_max},
    {"id": "opt_completion_edges", "domain": "optimization_scheduling", "tier": 3, "out_type": "int", "fn": _o_idle_to_busy_transitions},
    {"id": "opt_throughput_drawdown", "domain": "optimization_scheduling", "tier": 3, "out_type": "int", "fn": _o_makespan_slack_drawdown},
]


# ==============================================================================
# DOMAIN 10: CAUSAL SYSTEMS & COUNTERFACTUAL REGIMES (8 tasks)
# ==============================================================================
def _c_regime_flips_nz(xs: list[int]) -> int:
    nz = [v for v in xs if v != 0]
    return sum(1 for i in range(1, len(nz)) if (nz[i] > 0) != (nz[i - 1] > 0))

def _c_structural_break_max(xs: list[int]) -> int:
    # Maximum squared shock (x_{i+1} - x_i)^2
    return max(((xs[i + 1] - xs[i]) ** 2 for i in range(len(xs) - 1)), default=0)

def _c_dose_monotone_inc(xs: list[int]) -> int:
    # Count of strictly increasing dose-response steps
    return sum(1 for i in range(1, len(xs)) if xs[i] > xs[i - 1])

def _c_confounder_maj3(xs: list[int]) -> int:
    # Windows of 3 where >=2 causal indicators active (>0)
    return sum(1 for i in range(len(xs) - 2) if ((xs[i] > 0) + (xs[i + 1] > 0) + (xs[i + 2] > 0)) >= 2)

def _c_treatment_effect_excess(xs: list[int]) -> int:
    # Max prefix excess of treated (+1) vs control (-1)
    cur = best = 0
    for v in xs:
        cur += 1 if v > 0 else -1
        if cur > best: best = cur
    return best

def _c_shock_persistence(xs: list[int]) -> int:
    # Longest streak of large shocks |dx| >= 3
    cur = best = 0
    for i in range(1, len(xs)):
        if abs(xs[i] - xs[i - 1]) >= 3:
            cur += 1; best = max(best, cur)
        else:
            cur = 0
    return best

def _c_accel_intervention_peak(xs: list[int]) -> int:
    # Max second-order curvature |x_{i+2} - 2x_{i+1} + x_i|
    return max((abs(xs[i + 2] - 2 * xs[i + 1] + xs[i]) for i in range(len(xs) - 2)), default=0)

def _c_cum_positive_horizon(xs: list[int]) -> int:
    # Longest segment where cumulative treatment effect > 0
    s = cur = best = 0
    for v in xs:
        s += v
        if s > 0: cur += 1; best = max(best, cur)
        else: cur = 0
    return best

CAUSAL_CF_TASKS: list[dict[str, Any]] = [
    {"id": "cau_regime_flips_nz", "domain": "causal_counterfactual", "tier": 3, "out_type": "int", "fn": _c_regime_flips_nz},
    {"id": "cau_structural_break_sq", "domain": "causal_counterfactual", "tier": 2, "out_type": "int", "fn": _c_structural_break_max},
    {"id": "cau_dose_monotone_inc", "domain": "causal_counterfactual", "tier": 2, "out_type": "int", "fn": _c_dose_monotone_inc},
    {"id": "cau_confounder_maj3", "domain": "causal_counterfactual", "tier": 3, "out_type": "int", "fn": _c_confounder_maj3},
    {"id": "cau_treatment_excess_max", "domain": "causal_counterfactual", "tier": 4, "out_type": "int", "fn": _c_treatment_effect_excess},
    {"id": "cau_shock_persistence", "domain": "causal_counterfactual", "tier": 4, "out_type": "int", "fn": _c_shock_persistence},
    {"id": "cau_accel_intervention_pk", "domain": "causal_counterfactual", "tier": 4, "out_type": "int", "fn": _c_accel_intervention_peak},
    {"id": "cau_cum_pos_horizon", "domain": "causal_counterfactual", "tier": 4, "out_type": "int", "fn": _c_cum_positive_horizon},
]


# ==============================================================================
# DOMAIN 11: PROGRAM TRANSFORMATION & COMPILER ANALYSIS (8 tasks)
# ==============================================================================
def _pt_dead_store_repeats(xs: list[int]) -> int:
    # Adjacent identical writes (redundant stores)
    return sum(1 for i in range(1, len(xs)) if xs[i] == xs[i - 1])

def _pt_basic_block_count(xs: list[int]) -> int:
    # Number of constant-opcode basic blocks (RLE segments)
    return 0 if not xs else 1 + sum(1 for i in range(1, len(xs)) if xs[i] != xs[i - 1])

def _pt_live_register_peak(xs: list[int]) -> int:
    # Peak live-register count (max prefix sum clamped >= 0)
    s = best = 0
    for v in xs:
        s += v
        if s > best: best = s
    return best

def _pt_unique_opcodes(xs: list[int]) -> int:
    return len(set(xs))

def _pt_longest_unroll_run(xs: list[int]) -> int:
    # Longest constant-opcode unrollable run
    if not xs: return 0
    best = cur = 1
    for i in range(1, len(xs)):
        if xs[i] == xs[i - 1]: cur += 1; best = max(best, cur)
        else: cur = 1
    return best

def _pt_parity_branch_count(xs: list[int]) -> int:
    # Count of odd-tagged instructions
    return sum(1 for v in xs if (v & 1) == 1)

def _pt_slope_branch_reversals(xs: list[int]) -> int:
    # Branch direction reversals in non-zero deltas
    ds = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
    nz = [d for d in ds if d != 0]
    return sum(1 for i in range(1, len(nz)) if (nz[i] > 0) != (nz[i - 1] > 0))

def _pt_hash_fingerprint_mod97(xs: list[int]) -> int:
    h = 0
    for v in xs:
        h = (h * 3 + v) % 97
    return h

PROG_XFORM_TASKS: list[dict[str, Any]] = [
    {"id": "pxf_dead_store_repeats", "domain": "program_transformation", "tier": 2, "out_type": "int", "fn": _pt_dead_store_repeats},
    {"id": "pxf_basic_block_count", "domain": "program_transformation", "tier": 2, "out_type": "int", "fn": _pt_basic_block_count},
    {"id": "pxf_live_register_peak", "domain": "program_transformation", "tier": 3, "out_type": "int", "fn": _pt_live_register_peak},
    {"id": "pxf_unique_opcodes", "domain": "program_transformation", "tier": 2, "out_type": "int", "fn": _pt_unique_opcodes},
    {"id": "pxf_longest_unroll_run", "domain": "program_transformation", "tier": 3, "out_type": "int", "fn": _pt_longest_unroll_run},
    {"id": "pxf_parity_branch_count", "domain": "program_transformation", "tier": 2, "out_type": "int", "fn": _pt_parity_branch_count},
    {"id": "pxf_slope_reversals", "domain": "program_transformation", "tier": 4, "out_type": "int", "fn": _pt_slope_branch_reversals},
    {"id": "pxf_hash_fingerprint97", "domain": "program_transformation", "tier": 4, "out_type": "int", "fn": _pt_hash_fingerprint_mod97},
]


# ==============================================================================
# DOMAIN 12: ADVERSARIAL NONSTATIONARY DISTRIBUTION SHIFT (8 tasks)
# Heavy-tailed outliers, alternating polarity traps, sparse zero-injections!
# ==============================================================================
def _adv_poly_drawdown97(xs: list[int]) -> int:
    out, h = [], 0
    for v in xs:
        h = (h * 3 + v) % 97
        out.append(h)
    pk, dd = out[0], 0
    for x in out:
        if x > pk: pk = x
        if pk - x > dd: dd = pk - x
    return dd

def _adv_dpcm_cost(xs: list[int]) -> int:
    return 0 if not xs else abs(xs[0]) + sum(abs(xs[i] - xs[i - 1]) for i in range(1, len(xs)))

def _adv_above_half_rmax(xs: list[int]) -> int:
    if not xs: return 0
    rm = xs[0]; cur = best = 0
    for v in xs:
        if v > rm: rm = v
        if 2 * v >= rm: cur += 1; best = max(best, cur)
        else: cur = 0
    return best

def _adv_prefix_range_span(xs: list[int]) -> int:
    if not xs: return 0
    rmax = rmin = xs[0]; best = 0
    for v in xs:
        if v > rmax: rmax = v
        if v < rmin: rmin = v
        if rmax - rmin > best: best = rmax - rmin
    return best

def _adv_spike_count3(xs: list[int]) -> int:
    return sum(1 for i in range(len(xs) - 1) if abs(xs[i + 1] - xs[i]) >= 3)

def _adv_win3_span_max(xs: list[int]) -> int:
    return (max(xs) - min(xs)) if len(xs) < 3 else max(max(xs[i:i + 3]) - min(xs[i:i + 3]) for i in range(len(xs) - 2))

def _adv_second_diff_max(xs: list[int]) -> int:
    return max((abs(xs[i + 2] - 2 * xs[i + 1] + xs[i]) for i in range(len(xs) - 2)), default=0)

def _adv_or_pos_clauses(xs: list[int]) -> int:
    return sum(1 for i in range(len(xs) - 1) if (xs[i] > 0) or (xs[i + 1] > 0))

ADV_NONSTAT_TASKS: list[dict[str, Any]] = [
    {"id": "adv_poly_drawdown97", "domain": "adversarial_nonstationary", "tier": 4, "out_type": "int", "fn": _adv_poly_drawdown97},
    {"id": "adv_dpcm_total_cost", "domain": "adversarial_nonstationary", "tier": 3, "out_type": "int", "fn": _adv_dpcm_cost},
    {"id": "adv_above_half_rmax", "domain": "adversarial_nonstationary", "tier": 4, "out_type": "int", "fn": _adv_above_half_rmax},
    {"id": "adv_prefix_range_span", "domain": "adversarial_nonstationary", "tier": 3, "out_type": "int", "fn": _adv_prefix_range_span},
    {"id": "adv_spike_count3", "domain": "adversarial_nonstationary", "tier": 3, "out_type": "int", "fn": _adv_spike_count3},
    {"id": "adv_win3_span_max", "domain": "adversarial_nonstationary", "tier": 4, "out_type": "int", "fn": _adv_win3_span_max},
    {"id": "adv_second_diff_max", "domain": "adversarial_nonstationary", "tier": 4, "out_type": "int", "fn": _adv_second_diff_max},
    {"id": "adv_or_pos_clauses", "domain": "adversarial_nonstationary", "tier": 3, "out_type": "int", "fn": _adv_or_pos_clauses},
]

NEW_4_DOMAINS: dict[str, list[dict[str, Any]]] = {
    "optimization_scheduling": OPT_SCHED_TASKS,
    "causal_counterfactual": CAUSAL_CF_TASKS,
    "program_transformation": PROG_XFORM_TASKS,
    "adversarial_nonstationary": ADV_NONSTAT_TASKS,
}

LODO_META_DEV_4_DOMAINS: tuple[str, ...] = ("algebraic", "graph", "sequential", "dynamic")

UNSEEN_8_DOMAINS: tuple[str, ...] = (
    "automata_pattern",
    "symbolic_logic_boolean",
    "physics_conservation_ode",
    "information_theory_coding",
    "optimization_scheduling",
    "causal_counterfactual",
    "program_transformation",
    "adversarial_nonstationary",
)

ALL_12_DOMAINS: tuple[str, ...] = LODO_META_DEV_4_DOMAINS + UNSEEN_8_DOMAINS


def _gen_new4_inputs(domain: str, rng: random.Random, n: int, adv_shift: bool = False) -> list[list[int]]:
    out = []
    for idx in range(n):
        L = rng.randint(6, 12) if not adv_shift else rng.randint(8, 16)
        if domain == "adversarial_nonstationary":
            # Heavy-tailed spikes + sparse zero bursts + alternating polarity shifts
            xs = []
            for j in range(L):
                r = rng.random()
                if r < 0.25:
                    xs.append(0)
                elif r < 0.45:
                    xs.append(rng.choice([-35, -20, 20, 35, 50]))
                else:
                    xs.append((-1 if j % 2 else 1) * rng.randint(1, 9))
        elif domain == "program_transformation":
            alpha = [0, 1, 2, 3, -1, -2]
            xs, cur = [], rng.choice(alpha)
            for _ in range(L):
                if rng.random() < 0.42:
                    xs.append(cur)
                else:
                    cur = rng.choice(alpha); xs.append(cur)
        elif domain == "optimization_scheduling":
            xs = [rng.randint(-5, 10) for _ in range(L)]
        else:
            xs = [rng.randint(-12, 12) for _ in range(L)]
        out.append(xs)
    return out


def list_domain_specs_v5(domain: str) -> list[dict[str, Any]]:
    if domain in NEW_4_DOMAINS:
        return list(NEW_4_DOMAINS[domain])
    return D8.list_domain_specs(domain)


def build_task_v5(domain: str, spec: dict[str, Any], seed: int, tag: str) -> dict[str, Any]:
    if domain not in NEW_4_DOMAINS:
        return D8.build_task_with_hidden_split(domain, spec, seed, tag)
    fn: Callable[[list[int]], Any] = spec["fn"]
    rng_tr = random.Random(f"d12|tr|{domain}|{spec['id']}|{seed}|{tag}")
    rng_te = random.Random(f"d12|te|{domain}|{spec['id']}|{seed}|{tag}")
    rng_hi = random.Random(f"d12|HIDDEN_ONLY|{domain}|{spec['id']}|{seed + 111119}|{tag}")
    tr_in = _gen_new4_inputs(domain, rng_tr, 6, adv_shift=False)
    te_in = _gen_new4_inputs(domain, rng_te, 6, adv_shift=False)
    adv_in = [
        [0, 0, 0, 0, 0],
        [3, 0, 3, 0, 3, 0, 3],
        [-3, 0, -3, 0, -3, 0, -3],
        [3, 0, -3, 0, 3, 0, -3],
        [1, 1, 2, 2, 3, 3],
        [-5, -2, 0, 2, 5, -1],
        [12, -12, 0, 25, -25, 4],
    ]
    hi_in = _gen_new4_inputs(domain, rng_hi, 8, adv_shift=True)
    return {
        "task_id": spec["id"],
        "domain": domain,
        "tier": spec["tier"],
        "out_type": spec["out_type"],
        "train": [(x, fn(x)) for x in tr_in],
        "adv": [(x, fn(x)) for x in adv_in],
        "test": [(x, fn(x)) for x in te_in],
        "hidden_eval": [(x, fn(x)) for x in hi_in],
    }


if __name__ == "__main__":
    tot = 0
    for d in ALL_12_DOMAINS:
        sps = list_domain_specs_v5(d)
        tot += len(sps)
        inst = build_task_v5(d, sps[0], 77, "check")
        print(f"  {d:28s} ({'UNSEEN' if d in UNSEEN_8_DOMAINS else 'LODO  '}): {len(sps):2d} tasks | sample={inst['task_id']} hidden={len(inst['hidden_eval'])}")
    print(f"TOTAL ACROSS 12 DOMAINS: {tot} tasks (8 completely unseen domains = {sum(len(list_domain_specs_v5(d)) for d in UNSEEN_8_DOMAINS)} unseen tasks)")
