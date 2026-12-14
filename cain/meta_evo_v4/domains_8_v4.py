#!/usr/bin/env python3
"""Front 4 — Expanded 8-Domain Multi-Modality Benchmark with Strict Hidden Evaluation Split.

Domains (8 total):
  Training domains (3, KSR-81R frozen):
    1. algebraic
    2. graph
    3. sequential
  Unseen Held-Out Domains (5, NEVER used during meta-evolution training!):
    4. dynamic                   (KSR-81R transfer domain)
    5. automata_pattern          (cellular/discrete sequence patterns)
    6. symbolic_logic_boolean    (boolean circuits, parity, majority gates, SAT clauses)
    7. physics_conservation_ode  (discrete physics/ODE invariants, energy bounds, zero-crossings, stencils)
    8. information_theory_coding (run-length encoding, Hamming weights, burst/collision/checksum coding)

Every task instance provides:
  - train:       list of (inp, out) seen by the candidate synthesizer
  - test:        list of (inp, out) used by local validation
  - hidden_eval: list of (inp, out) STRICTLY HELD OUT for IndependentBlindedEvaluatorV4 only!
"""
from __future__ import annotations

import pathlib
import random
import sys
from typing import Any, Callable

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.ksr81r import domains as D

# ==============================================================================
# DOMAIN 5: AUTOMATA & PATTERN BURSTS (8 self-contained discrete 1D automata tasks)
# ==============================================================================
def _a_sign_flips(xs: list[int]) -> int:
    nz = [v for v in xs if v != 0]
    return sum(1 for i in range(1, len(nz)) if (nz[i] > 0) != (nz[i - 1] > 0))

def _a_spike_count(xs: list[int]) -> int:
    return sum(1 for i in range(len(xs) - 1) if abs(xs[i + 1] - xs[i]) >= 3)

def _a_plateau_longest(xs: list[int]) -> int:
    if not xs:
        return 0
    best = cur = 1
    for i in range(1, len(xs)):
        if xs[i] == xs[i - 1]:
            cur += 1; best = max(best, cur)
        else:
            cur = 1
    return best

def _a_osc_amp_max(xs: list[int]) -> int:
    return max((abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1)), default=0)

def _a_burst_persist_max(xs: list[int]) -> int:
    cur = best = 0
    for i in range(1, len(xs)):
        if abs(xs[i] - xs[i - 1]) >= 3:
            cur += 1; best = max(best, cur)
        else:
            cur = 0
    return best

def _a_pos_prefix_peak(xs: list[int]) -> int:
    s = best = 0
    for v in xs:
        s += v
        if s > best: best = s
    return best

def _a_val_changes(xs: list[int]) -> int:
    return sum(1 for i in range(1, len(xs)) if xs[i] != xs[i - 1])

def _a_kadane_max(xs: list[int]) -> int:
    cur = best = 0
    for v in xs:
        cur = max(0, cur + v)
        best = max(best, cur)
    return best

AUTOMATA_TASKS: list[dict[str, Any]] = [
    {"id": "aut_sign_flips", "domain": "automata_pattern", "tier": 2, "out_type": "int", "fn": _a_sign_flips},
    {"id": "aut_spike_count", "domain": "automata_pattern", "tier": 3, "out_type": "int", "fn": _a_spike_count},
    {"id": "aut_plateau_longest", "domain": "automata_pattern", "tier": 2, "out_type": "int", "fn": _a_plateau_longest},
    {"id": "aut_osc_amp_max", "domain": "automata_pattern", "tier": 2, "out_type": "int", "fn": _a_osc_amp_max},
    {"id": "aut_burst_persist_max", "domain": "automata_pattern", "tier": 4, "out_type": "int", "fn": _a_burst_persist_max},
    {"id": "aut_pos_prefix_peak", "domain": "automata_pattern", "tier": 3, "out_type": "int", "fn": _a_pos_prefix_peak},
    {"id": "aut_val_changes", "domain": "automata_pattern", "tier": 2, "out_type": "int", "fn": _a_val_changes},
    {"id": "aut_kadane_max", "domain": "automata_pattern", "tier": 3, "out_type": "int", "fn": _a_kadane_max},
]

# ==============================================================================
# DOMAIN 6: SYMBOLIC LOGIC & BOOLEAN CIRCUITS (8 tasks)
# ==============================================================================
def _b_parity_ones(xs: list[int]) -> int:
    return sum(1 for v in xs if (v & 1) == 1)

def _b_bit_transitions(xs: list[int]) -> int:
    bs = [1 if v > 0 else 0 for v in xs]
    return sum(1 for i in range(1, len(bs)) if bs[i] != bs[i - 1])

def _b_longest_pos_run(xs: list[int]) -> int:
    best = cur = 0
    for v in xs:
        if v > 0:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best

def _b_implication_violations(xs: list[int]) -> int:
    # (x_i > 0) -> (x_{i+1} > 0) violation count: x_i > 0 and x_{i+1} <= 0
    return sum(1 for i in range(len(xs) - 1) if xs[i] > 0 and xs[i + 1] <= 0)

def _b_sliding_maj3(xs: list[int]) -> int:
    # Count of 3-windows where >=2 entries are positive
    return sum(1 for i in range(len(xs) - 2) if ((xs[i] > 0) + (xs[i + 1] > 0) + (xs[i + 2] > 0)) >= 2)

def _b_xor_adj_sum(xs: list[int]) -> int:
    return sum(1 for i in range(len(xs) - 1) if (xs[i] > 0) != (xs[i + 1] > 0))

def _b_sat2_clause_hits(xs: list[int]) -> int:
    # Count consecutive pairs satisfying (x_i > 0 OR x_{i+1} > 0)
    return sum(1 for i in range(len(xs) - 1) if (xs[i] > 0) or (xs[i + 1] > 0))

def _b_monotone_threshold_max(xs: list[int]) -> int:
    # Max prefix excess of (#pos - #nonpos) clamped at 0
    cur = best = 0
    for v in xs:
        cur += 1 if v > 0 else -1
        if cur > best:
            best = cur
    return best


SYMBOLIC_LOGIC_TASKS: list[dict[str, Any]] = [
    {"id": "log_parity_odd_count", "domain": "symbolic_logic_boolean", "tier": 2, "out_type": "int", "fn": _b_parity_ones},
    {"id": "log_bit_transitions", "domain": "symbolic_logic_boolean", "tier": 2, "out_type": "int", "fn": _b_bit_transitions},
    {"id": "log_longest_pos_run", "domain": "symbolic_logic_boolean", "tier": 3, "out_type": "int", "fn": _b_longest_pos_run},
    {"id": "log_implication_viol", "domain": "symbolic_logic_boolean", "tier": 3, "out_type": "int", "fn": _b_implication_violations},
    {"id": "log_sliding_maj3", "domain": "symbolic_logic_boolean", "tier": 3, "out_type": "int", "fn": _b_sliding_maj3},
    {"id": "log_xor_adj_sum", "domain": "symbolic_logic_boolean", "tier": 2, "out_type": "int", "fn": _b_xor_adj_sum},
    {"id": "log_sat2_clause_hits", "domain": "symbolic_logic_boolean", "tier": 3, "out_type": "int", "fn": _b_sat2_clause_hits},
    {"id": "log_prefix_pos_excess", "domain": "symbolic_logic_boolean", "tier": 4, "out_type": "int", "fn": _b_monotone_threshold_max},
]


# ==============================================================================
# DOMAIN 7: DISCRETE PHYSICS, CONSERVATION LAWS & ODE STENCILS (8 tasks)
# ==============================================================================
def _p_energy_peak(xs: list[int]) -> int:
    # Discrete kinetic-like peak: max_i (x_{i+1} - x_i)^2
    if len(xs) < 2:
        return 0
    return max((xs[i + 1] - xs[i]) ** 2 for i in range(len(xs) - 1))

def _p_oscillator_zero_cross(xs: list[int]) -> int:
    # Strict sign reversals between consecutive non-zero samples
    nz = [v for v in xs if v != 0]
    return sum(1 for i in range(1, len(nz)) if (nz[i] > 0) != (nz[i - 1] > 0))

def _p_momentum_abs_impulse(xs: list[int]) -> int:
    # Total discrete L1 impulse sum |x_{i+1} - x_i|
    return sum(abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1))

def _p_heat_stencil_max(xs: list[int]) -> int:
    # 1D discrete diffusion 3-point sum max: max_i (x_{i-1} + x_i + x_{i+1})
    if len(xs) < 3:
        return sum(xs)
    return max(xs[i - 1] + xs[i] + xs[i + 1] for i in range(1, len(xs) - 1))

def _p_velocity_reversals(xs: list[int]) -> int:
    # Count of local extrema (slope sign changes)
    ds = [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
    nz = [d for d in ds if d != 0]
    return sum(1 for i in range(1, len(nz)) if (nz[i] > 0) != (nz[i - 1] > 0))

def _p_energy_drawdown(xs: list[int]) -> int:
    # Max peak-to-trough drop in cumulative energy prefix sum(x_k^2) -> monotone, so use running max of x_k - x_i
    best_peak = xs[0]
    max_dd = 0
    for v in xs:
        if v > best_peak:
            best_peak = v
        if best_peak - v > max_dd:
            max_dd = best_peak - v
    return max_dd

def _p_accel_peak(xs: list[int]) -> int:
    # Max discrete 2nd difference |x_{i+2} - 2*x_{i+1} + x_i|
    if len(xs) < 3:
        return 0
    return max(abs(xs[i + 2] - 2 * xs[i + 1] + xs[i]) for i in range(len(xs) - 2))

def _p_flight_above_zero_max(xs: list[int]) -> int:
    # Longest contiguous segment where cumulative height prefix_sum(x) > 0
    s = 0
    cur = best = 0
    for v in xs:
        s += v
        if s > 0:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best


PHYSICS_ODE_TASKS: list[dict[str, Any]] = [
    {"id": "phy_kinetic_peak_sq", "domain": "physics_conservation_ode", "tier": 2, "out_type": "int", "fn": _p_energy_peak},
    {"id": "phy_oscillator_zero_cross", "domain": "physics_conservation_ode", "tier": 3, "out_type": "int", "fn": _p_oscillator_zero_cross},
    {"id": "phy_momentum_l1_impulse", "domain": "physics_conservation_ode", "tier": 2, "out_type": "int", "fn": _p_momentum_abs_impulse},
    {"id": "phy_heat_stencil_max", "domain": "physics_conservation_ode", "tier": 3, "out_type": "int", "fn": _p_heat_stencil_max},
    {"id": "phy_velocity_reversals", "domain": "physics_conservation_ode", "tier": 4, "out_type": "int", "fn": _p_velocity_reversals},
    {"id": "phy_potential_drawdown", "domain": "physics_conservation_ode", "tier": 3, "out_type": "int", "fn": _p_energy_drawdown},
    {"id": "phy_accel_second_diff_max", "domain": "physics_conservation_ode", "tier": 4, "out_type": "int", "fn": _p_accel_peak},
    {"id": "phy_flight_above_zero_max", "domain": "physics_conservation_ode", "tier": 4, "out_type": "int", "fn": _p_flight_above_zero_max},
]


# ==============================================================================
# DOMAIN 8: INFORMATION THEORY & CODING (8 tasks)
# ==============================================================================
def _i_rle_segments(xs: list[int]) -> int:
    if not xs:
        return 0
    return 1 + sum(1 for i in range(1, len(xs)) if xs[i] != xs[i - 1])

def _i_max_const_burst(xs: list[int]) -> int:
    if not xs:
        return 0
    best = cur = 1
    for i in range(1, len(xs)):
        if xs[i] == xs[i - 1]:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best

def _i_adj_collisions(xs: list[int]) -> int:
    return sum(1 for i in range(1, len(xs)) if xs[i] == xs[i - 1])

def _i_distinct_count(xs: list[int]) -> int:
    return len(set(xs))

def _i_diff_l1_cost(xs: list[int]) -> int:
    # Differential PCM coding cost: |x_0| + sum |x_i - x_{i-1}|
    if not xs:
        return 0
    return abs(xs[0]) + sum(abs(xs[i] - xs[i - 1]) for i in range(1, len(xs)))

def _i_window3_max_span(xs: list[int]) -> int:
    # Max dynamic range (max - min) across all 3-symbol windows
    if len(xs) < 3:
        return (max(xs) - min(xs)) if xs else 0
    return max(max(xs[i:i + 3]) - min(xs[i:i + 3]) for i in range(len(xs) - 2))

def _i_hamming_pos_delta(xs: list[int]) -> int:
    # Count of strictly increasing transitions
    return sum(1 for i in range(1, len(xs)) if xs[i] > xs[i - 1])

def _i_checksum_mod97(xs: list[int]) -> int:
    # Polynomial rolling checksum mod 97 (base 3)
    h = 0
    for v in xs:
        h = (h * 3 + v) % 97
    return h


INFO_CODING_TASKS: list[dict[str, Any]] = [
    {"id": "inf_rle_segments", "domain": "information_theory_coding", "tier": 2, "out_type": "int", "fn": _i_rle_segments},
    {"id": "inf_max_const_burst", "domain": "information_theory_coding", "tier": 3, "out_type": "int", "fn": _i_max_const_burst},
    {"id": "inf_adj_collisions", "domain": "information_theory_coding", "tier": 2, "out_type": "int", "fn": _i_adj_collisions},
    {"id": "inf_distinct_symbols", "domain": "information_theory_coding", "tier": 2, "out_type": "int", "fn": _i_distinct_count},
    {"id": "inf_dpcm_l1_cost", "domain": "information_theory_coding", "tier": 3, "out_type": "int", "fn": _i_diff_l1_cost},
    {"id": "inf_win3_max_span", "domain": "information_theory_coding", "tier": 4, "out_type": "int", "fn": _i_window3_max_span},
    {"id": "inf_hamming_inc_transitions", "domain": "information_theory_coding", "tier": 2, "out_type": "int", "fn": _i_hamming_pos_delta},
    {"id": "inf_checksum_mod97", "domain": "information_theory_coding", "tier": 4, "out_type": "int", "fn": _i_checksum_mod97},
]


EXTRA_UNSEEN_DOMAINS: dict[str, list[dict[str, Any]]] = {
    "automata_pattern": AUTOMATA_TASKS,
    "symbolic_logic_boolean": SYMBOLIC_LOGIC_TASKS,
    "physics_conservation_ode": PHYSICS_ODE_TASKS,
    "information_theory_coding": INFO_CODING_TASKS,
}

ALL_8_DOMAINS: tuple[str, ...] = (
    "algebraic",
    "graph",
    "sequential",
    "dynamic",
    "automata_pattern",
    "symbolic_logic_boolean",
    "physics_conservation_ode",
    "information_theory_coding",
)

UNSEEN_5_DOMAINS: tuple[str, ...] = (
    "dynamic",
    "automata_pattern",
    "symbolic_logic_boolean",
    "physics_conservation_ode",
    "information_theory_coding",
)


def _gen_extra_inputs(domain: str, rng: random.Random, n: int, adv_shift: bool = False) -> list[list[int]]:
    out = []
    for idx in range(n):
        L = rng.randint(5, 11) if not adv_shift else rng.randint(7, 14)
        if domain == "symbolic_logic_boolean":
            # Mix binary {-1, 1}, {0, 1}, and signed ints
            if idx % 3 == 0:
                xs = [rng.choice([0, 1]) for _ in range(L)]
            elif idx % 3 == 1:
                xs = [rng.choice([-1, 0, 1, 2]) for _ in range(L)]
            else:
                xs = [rng.randint(-4, 5) for _ in range(L)]
        elif domain == "physics_conservation_ode":
            lo, hi = (-9, 9) if not adv_shift else (-15, 15)
            xs = [rng.randint(lo, hi) for _ in range(L)]
        elif domain == "information_theory_coding":
            # Small alphabet with bursts & repeats so RLE / collisions / distinct are rich!
            alpha = [0, 1, 2, 3] if idx % 2 == 0 else [-2, -1, 0, 1, 2]
            xs = []
            cur = rng.choice(alpha)
            for _ in range(L):
                if rng.random() < 0.45:
                    xs.append(cur)
                else:
                    cur = rng.choice(alpha)
                    xs.append(cur)
        else:
            # automata_pattern
            xs = [rng.randint(-6, 8) for _ in range(L)]
        out.append(xs)
    return out


def build_task_with_hidden_split(domain: str, spec: dict[str, Any], seed: int, tag: str) -> dict[str, Any]:
    """Build any task from all 8 domains with strictly separated train, test, AND hidden_eval splits.
    The hidden_eval split uses a distinct RNG salt & slightly shifted lengths/ranges so lookup-table
    or train-overfitting candidates ALWAYS fail on hidden_eval!"""
    if domain in D.TASKS_BY_DOMAIN:
        inst = D.build_task_instance(spec["id"], seed, tag)
        # Build independent hidden_eval split with separate seed salt
        hidden_inst = D.build_task_instance(spec["id"], seed + 777001, f"{tag}_HIDDEN_ONLY")
        inst["hidden_eval"] = hidden_inst["test"]
        return inst

    fn: Callable[[list[int]], Any] = spec["fn"]
    rng_tr = random.Random(f"d8|tr|{domain}|{spec['id']}|{seed}|{tag}")
    rng_te = random.Random(f"d8|te|{domain}|{spec['id']}|{seed}|{tag}")
    rng_hi = random.Random(f"d8|HIDDEN_ONLY|{domain}|{spec['id']}|{seed + 99991}|{tag}")

    tr_in = _gen_extra_inputs(domain, rng_tr, 6, adv_shift=False)
    te_in = _gen_extra_inputs(domain, rng_te, 6, adv_shift=False)
    adv_in = [
        [0, 0, 0, 0, 0],
        [3, 0, 3, 0, 3, 0, 3],
        [-3, 0, -3, 0, -3, 0, -3],
        [3, 0, -3, 0, 3, 0, -3],
        [1, 1, 2, 2, 3, 3],
        [-5, -2, 0, 2, 5, -1],
        [4, -4, 4, -4, 4, -4],
    ]
    hi_in = _gen_extra_inputs(domain, rng_hi, 8, adv_shift=True)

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


def list_domain_specs(domain: str) -> list[dict[str, Any]]:
    if domain in D.TASKS_BY_DOMAIN:
        return list(D.TASKS_BY_DOMAIN[domain])
    return list(EXTRA_UNSEEN_DOMAINS[domain])


if __name__ == "__main__":
    total = 0
    for dom in ALL_8_DOMAINS:
        specs = list_domain_specs(dom)
        total += len(specs)
        sample = build_task_with_hidden_split(dom, specs[0], 42, "sanity")
        print(f"Domain {dom:26s}: {len(specs):2d} tasks | sample={sample['task_id']} train={len(sample['train'])} test={len(sample['test'])} hidden={len(sample['hidden_eval'])}")
    print(f"TOTAL ACROSS 8 DOMAINS: {total} tasks (5 completely unseen domains)")
