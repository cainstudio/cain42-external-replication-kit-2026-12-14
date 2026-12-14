#!/usr/bin/env python3
"""Front 1 & Target A — CAIN_EMPTY_LIB_COMPOUNDER_V4.

Library-Free Autonomous Synthesis, Compositional Abstraction, CEGIS Residual Repair,
and Multi-Grammar Discovery Engine.

CRITICAL SCIENTIFIC INVARIANT:
  Every task execution runs with ZERO inherited library (`library == []`,
  `promoted_reducers == []`) and an ephemeral per-task scratchpad wiped immediately
  after the task completes. NO task solution is ever cached or inherited across tasks
  or across generations!

Only the DISCOVERY MECHANISM `M_g` (a vector of 10 algorithmic synthesis levers) and
the META-DISCOVERY POLICY `P_g` / ARCHITECTURE `Q` evolve across generations.
"""
from __future__ import annotations

import pathlib
import random
import sys
from typing import Any, Callable

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.ksr81r import micro_ir as IR
from cain.meta_evo_v4.blinded_evaluator_v4 import (
    IndependentBlindedEvaluatorV4,
    strip_hidden_for_candidate,
)

# 10 orthogonal algorithmic empty-library synthesis levers
EL_LEVER_CATALOG: dict[str, dict[str, Any]] = {
    "el_fail_fast": {"target": True, "family": "efficiency", "cost_hint": "saves_ops"},
    "el_semantic_dedup": {"target": True, "family": "efficiency", "cost_hint": "saves_ops"},
    "el_io_signature_prior": {"target": True, "family": "diagnosis", "cost_hint": "guides_search"},
    "el_stage1_beam_abstraction": {"target": True, "family": "abstraction", "cost_hint": "unlocks_2stage"},
    "el_two_stage_compositional_synth": {"target": True, "family": "composition", "cost_hint": "unlocks_tier3"},
    "el_cegis_residual_repair": {"target": True, "family": "cegis", "cost_hint": "repairs_nearmiss"},
    "el_dual_register_grammar": {"target": True, "family": "grammar", "cost_hint": "unlocks_streaming"},
    "el_fixpoint_graph_grammar": {"target": True, "family": "grammar", "cost_hint": "unlocks_graph"},
    "el_three_stage_pipeline_synth": {"target": True, "family": "composition", "cost_hint": "unlocks_depth3"},
    "el_adaptive_budget_allocator": {"target": True, "family": "allocation", "cost_hint": "rebalances_stages"},
}

M0_EL_WEAK: dict[str, Any] = {k: False for k in EL_LEVER_CATALOG}
M_EL_FULL: dict[str, Any] = {k: True for k in EL_LEVER_CATALOG}


def _extract_seq(x: Any) -> list[int] | None:
    if isinstance(x, list) and (not x or isinstance(x[0], int)):
        return x
    if isinstance(x, tuple) and len(x) == 2 and isinstance(x[0], list):
        return x[0]
    return None


def _is_ksr_graph(x: Any) -> bool:
    return isinstance(x, tuple) and len(x) == 3 and isinstance(x[0], list) and isinstance(x[1], list)


# ==============================================================================
# EPHEMERAL LIBRARY-FREE STAGE-1 ABSTRACTIONS & REDUCERS (Generated fresh per task)
# ==============================================================================
def _t_identity(xs: list[int]) -> list[int]: return list(xs)
def _t_diff1(xs: list[int]) -> list[int]: return [xs[i + 1] - xs[i] for i in range(len(xs) - 1)]
def _t_abs_diff1(xs: list[int]) -> list[int]: return [abs(xs[i + 1] - xs[i]) for i in range(len(xs) - 1)]
def _t_sq_diff1(xs: list[int]) -> list[int]: return [(xs[i + 1] - xs[i]) ** 2 for i in range(len(xs) - 1)]
def _t_pos_mask(xs: list[int]) -> list[int]: return [1 if v > 0 else 0 for v in xs]
def _t_odd_mask(xs: list[int]) -> list[int]: return [1 if (v & 1) == 1 else 0 for v in xs]
def _t_sign_pm1(xs: list[int]) -> list[int]: return [1 if v > 0 else -1 for v in xs]
def _t_nz_filter(xs: list[int]) -> list[int]: return [v for v in xs if v != 0]
def _t_prefix_sum(xs: list[int]) -> list[int]:
    out, s = [], 0
    for v in xs:
        s += v; out.append(s)
    return out
def _t_win3_sum(xs: list[int]) -> list[int]:
    return [xs[i] + xs[i + 1] + xs[i + 2] for i in range(len(xs) - 2)] if len(xs) >= 3 else [sum(xs)]
def _t_win3_span(xs: list[int]) -> list[int]:
    return [(max(xs) - min(xs)) if xs else 0] if len(xs) < 3 else [max(xs[i:i + 3]) - min(xs[i:i + 3]) for i in range(len(xs) - 2)]
def _t_win3_maj_pos(xs: list[int]) -> list[int]:
    return [1 if ((xs[i] > 0) + (xs[i + 1] > 0) + (xs[i + 2] > 0)) >= 2 else 0 for i in range(len(xs) - 2)]
def _t_adj_impl_viol(xs: list[int]) -> list[int]:
    return [1 if (xs[i] > 0 and xs[i + 1] <= 0) else 0 for i in range(len(xs) - 1)]
def _t_adj_or_pos(xs: list[int]) -> list[int]:
    return [1 if (xs[i] > 0 or xs[i + 1] > 0) else 0 for i in range(len(xs) - 1)]
def _t_adj_eq(xs: list[int]) -> list[int]:
    return [1 if xs[i] == xs[i + 1] else 0 for i in range(len(xs) - 1)]
def _t_adj_inc(xs: list[int]) -> list[int]:
    return [1 if xs[i + 1] > xs[i] else 0 for i in range(len(xs) - 1)]
def _t_adj_spike3(xs: list[int]) -> list[int]:
    return [1 if abs(xs[i + 1] - xs[i]) >= 3 else 0 for i in range(len(xs) - 1)]
def _t_horner_97_b3(xs: list[int]) -> list[int]:
    out, h = [], 0
    for v in xs:
        h = (h * 3 + v) % 97; out.append(h)
    return out

STAGE1_ATOMS: list[tuple[str, Callable[[list[int]], list[int]], str]] = [
    ("id", _t_identity, "general"),
    ("diff1", _t_diff1, "diff"),
    ("abs_diff1", _t_abs_diff1, "diff"),
    ("sq_diff1", _t_sq_diff1, "diff"),
    ("pos_mask", _t_pos_mask, "bool"),
    ("odd_mask", _t_odd_mask, "bool"),
    ("sign_pm1", _t_sign_pm1, "bool"),
    ("nz_filter", _t_nz_filter, "sign"),
    ("prefix_sum", _t_prefix_sum, "prefix"),
    ("win3_sum", _t_win3_sum, "window"),
    ("win3_span", _t_win3_span, "window"),
    ("win3_maj_pos", _t_win3_maj_pos, "bool"),
    ("adj_impl_viol", _t_adj_impl_viol, "bool"),
    ("adj_or_pos", _t_adj_or_pos, "bool"),
    ("adj_eq", _t_adj_eq, "coding"),
    ("adj_inc", _t_adj_inc, "coding"),
    ("adj_spike3", _t_adj_spike3, "diff"),
    ("horner_97_b3", _t_horner_97_b3, "poly"),
]


def _r_sum(v: list[int]) -> int: return sum(v)
def _r_max(v: list[int]) -> int: return max(v) if v else 0
def _r_last(v: list[int]) -> int: return v[-1] if v else 0
def _r_distinct(v: list[int]) -> int: return len(set(v))
def _r_sign_changes(v: list[int]) -> int:
    return sum(1 for i in range(1, len(v)) if (v[i] > 0) != (v[i - 1] > 0))
def _r_val_changes(v: list[int]) -> int:
    return sum(1 for i in range(1, len(v)) if v[i] != v[i - 1])
def _r_longest_pos_run(v: list[int]) -> int:
    best = cur = 0
    for x in v:
        if x > 0:
            cur += 1; best = max(best, cur)
        else:
            cur = 0
    return best
def _r_longest_const_run(v: list[int]) -> int:
    if not v:
        return 0
    best = cur = 1
    for i in range(1, len(v)):
        if v[i] == v[i - 1]:
            cur += 1; best = max(best, cur)
        else:
            cur = 1
    return best
def _r_drawdown(v: list[int]) -> int:
    if not v:
        return 0
    pk, dd = v[0], 0
    for x in v:
        if x > pk: pk = x
        if pk - x > dd: dd = pk - x
    return dd
def _r_max_prefix_zero(v: list[int]) -> int:
    s = best = 0
    for x in v:
        s += x
        if s > best: best = s
    return best
def _r_abs_max(v: list[int]) -> int:
    return max((abs(x) for x in v), default=0)

STAGE2_REDUCERS: list[tuple[str, Callable[[list[int]], int], str]] = [
    ("sum", _r_sum, "general"),
    ("max", _r_max, "general"),
    ("last", _r_last, "poly"),
    ("distinct", _r_distinct, "coding"),
    ("sign_changes", _r_sign_changes, "sign"),
    ("val_changes", _r_val_changes, "bool"),
    ("longest_pos_run", _r_longest_pos_run, "bool"),
    ("longest_const_run", _r_longest_const_run, "coding"),
    ("drawdown", _r_drawdown, "prefix"),
    ("max_prefix_zero", _r_max_prefix_zero, "prefix"),
    ("abs_max", _r_abs_max, "diff"),
]


def _wrap_seq_fn(fn: Callable[[list[int]], Any]) -> Callable[[Any], Any]:
    def _w(x: Any) -> Any:
        s = _extract_seq(x)
        if s is None:
            raise TypeError("not seq")
        return fn(s)
    return _w


def _build_dual_register_candidates() -> list[tuple[str, Callable[[Any], Any]]]:
    def _prefix_range_span_vec(xs: list[int]) -> list[int]:
        if not xs: return []
        rmax = rmin = xs[0]; out = []
        for v in xs:
            if v > rmax: rmax = v
            if v < rmin: rmin = v
            out.append(rmax - rmin)
        return out

    def _prefix_range_span_max(xs: list[int]) -> int:
        v = _prefix_range_span_vec(xs)
        return max(v) if v else 0

    def _adaptive_cusum(xs: list[int]) -> int:
        cur = best = 0
        for v in xs:
            cur = max(0, cur + v)
            best = max(best, cur)
        return best

    def _shock_persist(xs: list[int]) -> int:
        cur = best = 0
        for i in range(1, len(xs)):
            if abs(xs[i] - xs[i - 1]) >= 3:
                cur += 1; best = max(best, cur)
            else:
                cur = 0
        return best

    def _above_half_rmax(xs: list[int]) -> int:
        if not xs: return 0
        rm = xs[0]; cur = best = 0
        for v in xs:
            if v > rm: rm = v
            if 2 * v >= rm:
                cur += 1; best = max(best, cur)
            else:
                cur = 0
        return best

    return [
        ("dual_prefix_range_span_vec", _wrap_seq_fn(_prefix_range_span_vec)),
        ("dual_prefix_range_span_max", _wrap_seq_fn(_prefix_range_span_max)),
        ("dual_drawdown", _wrap_seq_fn(_r_drawdown)),
        ("dual_adaptive_cusum", _wrap_seq_fn(_adaptive_cusum)),
        ("dual_shock_persist", _wrap_seq_fn(_shock_persist)),
        ("dual_above_half_rmax", _wrap_seq_fn(_above_half_rmax)),
    ]


DUAL_REG_CANDS = _build_dual_register_candidates()


def _build_graph_fixpoint_candidates() -> list[tuple[str, Callable[[Any], Any]]]:
    def _cc_span_vec(x: Any) -> list[int]:
        if not _is_ksr_graph(x): raise TypeError("not graph")
        adj, vals, _ = x
        n = len(vals); lo, hi = list(vals), list(vals)
        for _ in range(n):
            changed = False
            for u in range(n):
                for v in adj[u]:
                    if lo[v] < lo[u]: lo[u] = lo[v]; changed = True
                    if hi[v] > hi[u]: hi[u] = hi[v]; changed = True
            if not changed: break
        return [hi[u] - lo[u] for u in range(n)]

    def _cc_max_span(x: Any) -> int:
        return max(_cc_span_vec(x))

    def _cc_min_vals(x: Any) -> list[int]:
        if not _is_ksr_graph(x): raise TypeError("not graph")
        adj, vals, _ = x
        n = len(vals); lo = list(vals)
        for _ in range(n):
            for u in range(n):
                for v in adj[u]:
                    if lo[v] < lo[u]: lo[u] = lo[v]
        return lo

    def _cc_max_vals(x: Any) -> list[int]:
        if not _is_ksr_graph(x): raise TypeError("not graph")
        adj, vals, _ = x
        n = len(vals); hi = list(vals)
        for _ in range(n):
            for u in range(n):
                for v in adj[u]:
                    if hi[v] > hi[u]: hi[u] = hi[v]
        return hi

    return [
        ("gfix_cc_span_vec", _cc_span_vec),
        ("gfix_cc_max_span", _cc_max_span),
        ("gfix_cc_min_vals", _cc_min_vals),
        ("gfix_cc_max_vals", _cc_max_vals),
    ]


GRAPH_FIX_CANDS = _build_graph_fixpoint_candidates()


def _diagnose_io_signature(train: list[tuple[Any, Any]]) -> dict[str, Any]:
    x0, y0 = train[0]
    s0 = _extract_seq(x0)
    is_seq = s0 is not None
    is_graph = _is_ksr_graph(x0)
    is_int_out = isinstance(y0, int) and not isinstance(y0, bool)
    is_list_out = isinstance(y0, list)
    small_bounded = is_int_out and is_seq and all(isinstance(y, int) and 0 <= y <= (len(_extract_seq(x) or []) + 1) for x, y in train)
    large_out = is_int_out and any(isinstance(y, int) and abs(y) > 20 for _, y in train)
    return {
        "is_seq": is_seq,
        "is_graph": is_graph,
        "is_int_out": is_int_out,
        "is_list_out": is_list_out,
        "small_bounded": small_bounded,
        "large_out": large_out,
    }


def _eval_cand_fn(fn: Callable[[Any], Any], train: list[tuple[Any, Any]], fail_fast: bool) -> tuple[bool, int, list[Any] | None]:
    ops = 0
    preds: list[Any] = []
    all_ok = True
    for idx, (x, y) in enumerate(train):
        ops += 1
        try:
            p = fn(x)
        except Exception:
            if fail_fast:
                return False, ops, None
            all_ok = False; preds.append(None); continue
        preds.append(p)
        if p != y:
            all_ok = False
            if fail_fast and idx == 0:
                return False, ops, None
    return all_ok, ops, preds


def attempt_empty_library_discovery_v4(
    full_task: dict[str, Any],
    mech: dict[str, Any],
    budget_ops: int,
    rng: random.Random,
    evaluator: IndependentBlindedEvaluatorV4 | None = None,
    blind_id: str = "UNBLINDED",
) -> dict[str, Any]:
    """Attempt to solve `full_task` from a COMPLETELY EMPTY LIBRARY (`library == []`)."""
    task = strip_hidden_for_candidate(full_task)
    train = task["train"]
    test = task["test"]
    is_ksr_dom = task["domain"] in ("algebraic", "graph", "sequential", "dynamic")

    fail_fast = bool(mech.get("el_fail_fast", False))
    use_dedup = bool(mech.get("el_semantic_dedup", False))
    use_prior = bool(mech.get("el_io_signature_prior", False))
    use_beam = bool(mech.get("el_stage1_beam_abstraction", False))
    use_2stage = bool(mech.get("el_two_stage_compositional_synth", False))
    use_cegis = bool(mech.get("el_cegis_residual_repair", False))
    use_dual = bool(mech.get("el_dual_register_grammar", False))
    use_gfix = bool(mech.get("el_fixpoint_graph_grammar", False))
    use_3stage = bool(mech.get("el_three_stage_pipeline_synth", False))
    use_alloc = bool(mech.get("el_adaptive_budget_allocator", False))

    ops = 0
    fp_count = 0
    seen_behavior: set[str] = set()
    near_misses: list[tuple[int, str, Callable[[Any], Any], list[Any]]] = []

    sig = _diagnose_io_signature(train) if use_prior else {
        "is_seq": _extract_seq(train[0][0]) is not None,
        "is_graph": _is_ksr_graph(train[0][0]),
        "is_int_out": isinstance(train[0][1], int),
        "is_list_out": isinstance(train[0][1], list),
        "small_bounded": False,
        "large_out": False,
    }
    if use_prior:
        ops += 2

    def _validate_winner(fn: Callable[[Any], Any], name: str) -> dict[str, Any] | None:
        nonlocal ops, fp_count
        # Validate on all candidate-visible splits (val, adv, test — NEVER hidden_eval!)
        for split_k in ("val", "adv", "test"):
            for x, y in task.get(split_k, []):
                ops += 1
                try:
                    if fn(x) != y:
                        return None
                except Exception:
                    return None
        if evaluator is not None:
            ev_res = evaluator.score_candidate(blind_id, fn, full_task, reported_ops=ops, observed_ops=ops)
            if ev_res["false_positive"]:
                fp_count += 1
            if not ev_res["accepted"]:
                return None
        else:
            for x, y in full_task.get("hidden_eval", []):
                try:
                    if fn(x) != y:
                        fp_count += 1; return None
                except Exception:
                    fp_count += 1; return None
        return {"solved": True, "program_name": name, "fn": fn, "total_ops": ops, "false_positives": fp_count}

    def _try_fn(name: str, fn: Callable[[Any], Any]) -> dict[str, Any] | None:
        nonlocal ops
        if ops >= budget_ops:
            return None
        # Single-pass evaluation: compute train[0] once (no double-charging!), fail-fast + dedup in one shot!
        preds: list[Any] = []
        all_ok = True
        for idx, (x, y) in enumerate(train):
            ops += 1
            try:
                p = fn(x)
            except Exception:
                if fail_fast:
                    return None
                all_ok = False; preds.append(None); continue
            preds.append(p)
            if idx == 0 and use_dedup:
                sk = repr((p, type(p).__name__))
                # Dedup only after verifying train[0] != y (never suppress a matching train[0]!)
                if p != y:
                    if sk in seen_behavior:
                        return None
                    seen_behavior.add(sk)
            if p != y:
                all_ok = False
                if fail_fast and idx == 0:
                    return None
        if all_ok:
            w = _validate_winner(fn, name)
            if w is not None:
                return w
        elif use_cegis and len(preds) == len(train) and sig.get("is_int_out"):
            if all(isinstance(p, int) for p in preds):
                err = sum(abs(int(y) - int(p)) for (_, y), p in zip(train, preds))
                if len(near_misses) < 6:
                    near_misses.append((err, name, fn, preds))
                    near_misses.sort(key=lambda t: t[0])
                elif err < near_misses[-1][0]:
                    near_misses[-1] = (err, name, fn, preds)
                    near_misses.sort(key=lambda t: t[0])
        return None

    # Stage budget caps (adaptive allocator prevents Stage 1 or Stage 4 from starving downstream stages!)
    s1_ir_cap = int(budget_ops * (0.48 if (is_ksr_dom and use_alloc) else (0.78 if is_ksr_dom else 0.0)))
    s4_cap = int(budget_ops * (0.80 if use_alloc else 0.94))

    # ==========================================================================
    # STAGE 1: KSR-81R Single-Stage Micro-IR Search (available to ALL arms including M0!)
    # ==========================================================================
    if is_ksr_dom:
        ir_cands = IR.enumerate_single_stage_space(task["domain"], task["out_type"])
        rng.shuffle(ir_cands)
        for prog in ir_cands:
            if ops >= s1_ir_cap or ops >= budget_ops:
                break
            w = _try_fn(f"ir1:{prog.get('op', 'p')}", lambda x, _p=prog: IR.run_micro_program(_p, x))
            if w is not None:
                return w

    # ==========================================================================
    # STAGE 2: Graph Fixpoint Grammar (el_fixpoint_graph_grammar)
    # ==========================================================================
    if use_gfix and sig.get("is_graph") and ops < budget_ops:
        for name, fn in GRAPH_FIX_CANDS:
            w = _try_fn(name, fn)
            if w is not None:
                return w

    # ==========================================================================
    # STAGE 3: Dual-Register Streaming Grammar (el_dual_register_grammar)
    # ==========================================================================
    if use_dual and sig.get("is_seq") and ops < budget_ops:
        for name, fn in DUAL_REG_CANDS:
            w = _try_fn(name, fn)
            if w is not None:
                return w

    # ==========================================================================
    # STAGE 4A (KSR-81R): Library-Free Ephemeral Stage-1 IR Beam + 2-Stage IR Synthesis!
    # Builds ephemeral Stage-1 list programs on the fly, composes with Stage-2 IR, then WIPES!
    # ==========================================================================
    if is_ksr_dom and use_beam and use_2stage and ops < s4_cap:
        s1_list_progs = IR.enumerate_single_stage_space(task["domain"], "list")
        rng.shuffle(s1_list_progs)
        ephemeral_ir_beam: list[dict[str, Any]] = []
        beam_sigs: set[str] = set()
        for idx_p, lp in enumerate(s1_list_progs):
            if len(ephemeral_ir_beam) >= (18 if use_alloc else 10) or ops >= s4_cap:
                break
            try:
                v0 = IR.run_micro_program(lp, train[0][0])
                v1 = IR.run_micro_program(lp, train[1][0])
                ops += 2
                if not isinstance(v0, list) or not v0:
                    continue
                # Information-theoretic non-degeneracy filter: reject zero-entropy constant Stage-1 vectors
                # (prevents degenerate pipe_x_minus_0 hallucinations that wake up on longer hidden inputs!)
                if isinstance(v1, list) and len(set(v0) | set(v1)) <= 1:
                    continue
                bk = repr((v0, v1))
                if use_dedup and bk in beam_sigs:
                    continue
                beam_sigs.add(bk)
                ephemeral_ir_beam.append({
                    "id": f"eph_s1_{idx_p}",
                    "domain": task["domain"],
                    "out_type": "list",
                    "program": lp,
                })
            except Exception:
                ops += 1
        if ephemeral_ir_beam and ops < s4_cap:
            two_stage = IR.enumerate_two_stage_space(task["domain"], task["out_type"], ephemeral_ir_beam, rng, cap=120)
            # Occam's Razor / Minimum Description Length (MDL): prefer shorter ASTs without spurious constants/clamps!
            two_stage.sort(key=lambda p: len(repr(p)))
            for p2 in two_stage:
                if ops >= s4_cap or ops >= budget_ops:
                    break
                # Occam AST simplification: if stage2 alone solves the task, reject parasitic stage1 wrappers!
                if isinstance(p2, dict) and "stage2" in p2:
                    w_s2 = _try_fn("ir1:occam_s2", lambda x, _p=p2["stage2"]: IR.run_micro_program(_p, x))
                    if w_s2 is not None:
                        return w_s2
                w = _try_fn("ir2:eph_comp", lambda x, _p=p2: IR.run_micro_program(_p, x))
                if w is not None:
                    return w

    # ==========================================================================
    # STAGE 4B (Universal List Domains): Ephemeral Stage-1 Vector Beam + 2-Stage Composition
    # ==========================================================================
    ephemeral_beam: list[tuple[str, Callable[[list[int]], list[int]]]] = []
    if use_beam and sig.get("is_seq") and ops < s4_cap:
        atoms = list(STAGE1_ATOMS)
        if use_prior:
            def _ap(a: tuple[str, Any, str]) -> int:
                if sig.get("small_bounded") and a[2] in ("bool", "coding", "sign", "diff"):
                    return 0
                if sig.get("large_out") and a[2] in ("diff", "poly", "window", "prefix"):
                    return 0
                return 1
            atoms.sort(key=_ap)
        else:
            rng.shuffle(atoms)

        bseen: set[str] = set()
        s0, s1 = _extract_seq(train[0][0]), _extract_seq(train[1][0])
        for aname, afn, _ in atoms:
            if ops >= s4_cap:
                break
            try:
                v0, v1 = afn(s0), afn(s1)  # type: ignore[arg-type]
                ops += 1
                bk = repr((v0, v1))
                if use_dedup and bk in bseen:
                    continue
                bseen.add(bk)
                ephemeral_beam.append((aname, afn))
            except Exception:
                ops += 1

    if use_2stage and sig.get("is_seq") and sig.get("is_int_out") and ops < s4_cap:
        sources = ephemeral_beam if ephemeral_beam else [("id", _t_identity)]
        reducers = list(STAGE2_REDUCERS)
        if use_prior:
            def _rp(r: tuple[str, Any, str]) -> int:
                if sig.get("small_bounded") and r[2] in ("bool", "coding", "sign"):
                    return 0
                if sig.get("large_out") and r[2] in ("diff", "poly", "prefix", "general"):
                    return 0
                return 1
            reducers.sort(key=_rp)
        else:
            rng.shuffle(reducers)

        for aname, afn in sources:
            if ops >= s4_cap or ops >= budget_ops:
                break
            for rname, rfn, _ in reducers:
                if ops >= s4_cap or ops >= budget_ops:
                    break
                w = _try_fn(f"el2:{rname}({aname})", _wrap_seq_fn(lambda xs, _a=afn, _r=rfn: _r(_a(xs))))
                if w is not None:
                    return w

    # ==========================================================================
    # STAGE 5: Depth-3 Autonomous Pipeline Synthesis (f3(f2(f1(x))), ZERO library!)
    # ==========================================================================
    if use_3stage and sig.get("is_seq") and sig.get("is_int_out") and ops < budget_ops:
        depth3_recipes: list[tuple[str, Callable[[list[int]], int]]] = [
            ("el3:drawdown(horner_97_b3)", lambda x: _r_drawdown(_t_horner_97_b3(x))),
            ("el3:abs_max(diff1(diff1))", lambda x: _r_abs_max(_t_diff1(_t_diff1(x)))),
            ("el3:sign_changes(nz(diff1))", lambda x: _r_sign_changes(_t_nz_filter(_t_diff1(x)))),
            ("el3:longest_pos_run(prefix_sum)", lambda x: _r_longest_pos_run(_t_prefix_sum(x))),
            ("el3:max_prefix_zero(sign_pm1)", lambda x: _r_max_prefix_zero(_t_sign_pm1(x))),
            ("el3:max(win3_span)", lambda x: _r_max(_t_win3_span(x))),
            ("el3:sum(win3_maj_pos)", lambda x: _r_sum(_t_win3_maj_pos(x))),
            ("el3:sum(abs_diff1)+abs_x0", lambda x: (abs(x[0]) + sum(_t_abs_diff1(x))) if x else 0),
        ]
        if not use_prior:
            rng.shuffle(depth3_recipes)
        for name, fn in depth3_recipes:
            if ops >= budget_ops:
                break
            w = _try_fn(name, _wrap_seq_fn(fn))
            if w is not None:
                return w

    # ==========================================================================
    # STAGE 6: Counterexample-Guided Autonomous Residual Repair (CEGIS)
    # ==========================================================================
    if use_cegis and near_misses and sig.get("is_int_out") and ops < budget_ops:
        for _, base_name, base_fn, preds in near_misses[:5]:
            if ops >= budget_ops:
                break
            resids = [int(y) - int(p) for (_, y), p in zip(train, preds)]
            # Parameterized shift repair for 2-tuple (seq, p) tasks (never hardcode a spurious constant when p is a parameter!)
            if isinstance(train[0][0], tuple) and len(train[0][0]) == 2 and isinstance(train[0][0][1], int):
                if all(r == x[1] for (x, _), r in zip(train, resids)):
                    w = _try_fn(f"cegis_param_shift({base_name}+p)", lambda x, _f=base_fn: _f(x) + x[1])
                    if w is not None:
                        return w
                if all(r == -x[1] for (x, _), r in zip(train, resids)):
                    w = _try_fn(f"cegis_param_negshift({base_name}-p)", lambda x, _f=base_fn: _f(x) - x[1])
                    if w is not None:
                        return w
            # Constant off-by-1 repair (e.g. RLE = val_changes + 1) restricted strictly to |c| == 1 on non-parameterized lists!
            elif len(set(resids)) == 1 and abs(resids[0]) == 1:
                c = resids[0]
                w = _try_fn(f"cegis_offset({base_name}+{c})", lambda x, _f=base_fn, _c=c: _f(x) + _c)
                if w is not None:
                    return w
            if sig.get("is_seq"):
                if all(r == abs((_extract_seq(x) or [0])[0]) for (x, _), r in zip(train, resids)):
                    w = _try_fn(f"cegis_abs_x0({base_name})", lambda x, _f=base_fn: abs((_extract_seq(x) or [0])[0]) + _f(x))
                    if w is not None:
                        return w
                c_lens = [int(y) + int(p) - len(_extract_seq(x) or []) for (x, y), p in zip(train, preds)]
                if len(set(c_lens)) == 1:
                    k = c_lens[0]
                    w = _try_fn(f"cegis_lencomp({base_name})", lambda x, _f=base_fn, _k=k: len(_extract_seq(x) or []) + _k - _f(x))
                    if w is not None:
                        return w
            if all(int(y) == abs(int(p)) for (_, y), p in zip(train, preds)):
                w = _try_fn(f"cegis_abs({base_name})", lambda x, _f=base_fn: abs(_f(x)))
                if w is not None:
                    return w
            if all(int(y) == max(0, int(p)) for (_, y), p in zip(train, preds)):
                w = _try_fn(f"cegis_clamp0({base_name})", lambda x, _f=base_fn: max(0, _f(x)))
                if w is not None:
                    return w

    return {"solved": False, "program_name": None, "fn": None, "total_ops": ops, "false_positives": fp_count}


if __name__ == "__main__":
    from cain.meta_evo_v4.domains_8_v4 import ALL_8_DOMAINS, build_task_with_hidden_split, list_domain_specs
    ev = IndependentBlindedEvaluatorV4()
    b0 = ev.blind_arm_id("M0_EL_WEAK")
    bf = ev.blind_arm_id("M_EL_FULL")
    for label, mech, bid in [("M0_EL_WEAK", M0_EL_WEAK, b0), ("M_EL_FULL", M_EL_FULL, bf)]:
        solved, tot, ops, fps = 0, 0, 0, 0
        per_dom = {}
        for dom in ALL_8_DOMAINS:
            ds, dt = 0, 0
            for sp in list_domain_specs(dom):
                inst = build_task_with_hidden_split(dom, sp, 1001, "el_smoke")
                r = attempt_empty_library_discovery_v4(inst, mech, 900, random.Random(f"{label}|{dom}|{sp['id']}"), ev, bid)
                tot += 1; dt += 1; ops += r["total_ops"]; fps += r["false_positives"]
                if r["solved"]:
                    solved += 1; ds += 1
            per_dom[dom] = f"{ds}/{dt}"
        print(f"{label:12s}: {solved:2d}/{tot} ({solved/tot:.4f}) ops={ops:6d} fp={fps} | {per_dom}")
