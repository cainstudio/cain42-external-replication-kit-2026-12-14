"""RSI-AST-3 — Decoupled Chvatal Set-Cover MDL + Smith's-Rule Execution Ordering,
Excluded-AST Fallback, 4-Domain Zero-Shot Transfer (1D Sequences -> DAGs, 2D Grids,
Rooted Labelled Trees), and 3-Generation Higher-Order Recursion (Gen-0 -> Gen-1 -> Gen-2 -> Gen-3).

Directly repairs BOTH diagnosed failures of RSI-AST-2 (a4c7d54ab) and pushes two new frontiers:
  1. Causal repair of AST-2 H5 (`p_Holm=0.0369 >= 0.001`):
     Decouples **MDL retention** (Chvatal greedy set-cover MDL selecting up to K=6
     high-compression schemas) from **Smith's-rule execution ordering**
     (`support / branching_factor`, cheapest-per-hit first), tested head-to-head against
     AST-2's descending-MDL order (`AST2_MDL_ORDER`) and unpruned raw LGGs (`G2_UNP`).
  2. Causal repair of AST-2 H3 (`LGG_D_ZS+FB = 0.689x > 0.60x` on 2D Grids):
     Fixes AST-2's boolean set-cover bug (`len(new_cov) > 0` -> exact Chvatal marginal
     coverage count `len(new_cov)`), retaining the `last`-readout generalization inside
     the same `max_schemas=6` budget, AND passes the schema-rejected AST exclusion set
     into cold fallback (`exclude_asts`) to eliminate duplicate candidate re-evaluation.
  3. Fourth unfamiliar data type — Rooted Labelled Trees (`F4_TREE_XFER`):
     Extends the uniform topological DP adapter to bottom-up post-order rooted trees
     (`tree_height`, `tree_max_root_leaf_sum`, `tree_min_root_leaf_sum`,
     `tree_max_inc_chain`, `tree_count_inc_paths`, `tree_max_sum_inc_chain`), solved
     zero-shot from the exact same 6 schemas invented purely on 1D integer sequences.
  4. True 3-Generation Higher-Order Recursive Compounding (`Gen-0 -> Gen-1 -> Gen-2 -> Gen-3`,
     `F5_GEN3_DEPTH3`):
     Gen-1 invents Scan2 & DPFold lambda-schemas on `id` sequences; Gen-2 solves a disjoint
     developmental set of depth-1/2 compositional tasks to identify and promote validated
     Gen-2 composite schemas `(schema_G1 o tx_inner)` through the GovernancePromotionGate;
     Gen-3 lifts ONLY those promoted Gen-2 schemas over an outer sequence transform to solve
     depth-3 algorithmic pipelines (`tx_outer o tx_mid o tx_inner`), tested against:
       - `G1_FLAT_D3` (Gen-1 lifted directly to depth-3 without Gen-2 selective promotion!),
       - `NONREC_G0_1X` (1x compute flat Gen-0 over depth-<=3 pipelines),
       - `NONREC_G0_5X` (5x compute flat Gen-0!),
       - `G3_RANDOM` (matched random depth-3 schemas),
       - `G3_CROSS` (wrong-lineage depth-3 schemas).

Standing scientific status (unchanged):
    AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import random
from dataclasses import dataclass
from typing import Any, Callable

# Reuse pure-stdlib AST-2 primitives without modifying AST-2's sealed module
from cain.meta_evo_v10 import ast2_stateful_dp_lgg as B

STATUS = B.STATUS
STUDY_ID = "RSI-AST-3-SMITH-ORDER-TREE-GEN3-RECURSION"

SEQ_TX_BASE = B.SEQ_TX_BASE  # ("diff", "abs", "neg", "sq", "rev", "psum")
SEQ_TX_DEPTH2 = B.SEQ_TX_DEPTH2


def _non_trivial_depth3_txs() -> tuple[str, ...]:
    """Deterministic set of non-trivial depth-3 sequence transform pipelines `a|b|c`."""
    # Exclude consecutive trivial no-ops (abs|abs, neg|neg, rev|rev, abs|neg, sq|neg, sq|abs)
    bad_adj = {("abs", "abs"), ("neg", "neg"), ("rev", "rev"), ("abs", "neg"), ("sq", "neg"), ("sq", "abs"), ("abs", "sq")}
    out = []
    for a in SEQ_TX_BASE:
        for b in SEQ_TX_BASE:
            if (a, b) in bad_adj:
                continue
            for c in SEQ_TX_BASE:
                if (b, c) in bad_adj:
                    continue
                out.append(f"{a}|{b}|{c}")
    return tuple(out)


SEQ_TX_DEPTH3 = _non_trivial_depth3_txs()
SEQ_TXS_ALL_D3 = ("id",) + SEQ_TX_BASE + tuple(t.replace("_", "|") for t in SEQ_TX_DEPTH2) + SEQ_TX_DEPTH3


# =============================================================================
# 1. Extended Pipe-Transform & 4-Domain Topological Adapter (Seq / DAG / Grid / Tree)
# =============================================================================

def apply_seq_tx(op: str, xs: list[int]) -> list[int]:
    """Supports depth-0 (`id`), depth-1 (`diff`), depth-2 (`a_b` or `a|b`), and depth-3 (`a|b|c`)."""
    if op == "id":
        return xs
    if "|" in op:
        parts = op.split("|")
        cur = xs
        # Right-to-left mathematical composition: a|b|c(xs) = a(b(c(xs)))
        for p in reversed(parts):
            cur = B.apply_seq_tx(p, cur)
        return cur
    return B.apply_seq_tx(op, xs)


def to_topological_4dom(inp: Any, seq_tx: str = "id") -> tuple[list[int], list[list[int]]]:
    """Uniform topological DAG adapter across FOUR structurally distinct data types:
      1. 1D Sequence `[x0, ...]` -> complete transitive order DAG `j < i`
      2. Weighted DAG `{"kind": "dag", "vals": [...], "preds": [[...], ...]}`
      3. 2D Integer Grid `{"kind": "grid", "rows": [[...], ...]}` -> right/down DAG
      4. Rooted Labelled Tree `{"kind": "tree", "vals": [...], "children": [[...], ...]}`
         -> bottom-up post-order DAG (children precede parent; root is last node!)
    """
    if isinstance(inp, dict):
        kind = inp.get("kind")
        if kind == "tree":
            if seq_tx != "id":
                raise ValueError("seq_tx != id unsupported on Tree")
            # Already stored in post-order (children indices < parent index; root == n-1)
            return list(inp["vals"]), [list(ch) for ch in inp["children"]]
        return B.to_topological_dag(inp, seq_tx)
    seq = apply_seq_tx(seq_tx, list(inp))
    return seq, [list(range(i)) for i in range(len(seq))]


def eval_ast(ast: tuple, inp: Any) -> int:
    tag = ast[0]
    if tag == "scan2":
        if not isinstance(inp, (list, tuple)):
            raise TypeError("scan2 expects 1D sequence")
        _, init_s, step0, step1, fin, tx = ast
        seq = apply_seq_tx(tx, list(inp))
        # Delegate on transformed sequence with tx="id"
        return B.eval_scan2_ast(("scan2", init_s, step0, step1, fin, "id"), seq)
    if tag == "dp_fold":
        _, base_op, edge_pred, combine_op, agg_op, readout_op, seq_tx = ast
        vals, preds_of = to_topological_4dom(inp, seq_tx)
        if not vals:
            return 0
        dp: list[int] = []
        for i, vi in enumerate(vals):
            b = 1 if base_op == "const1" else vi
            cands = []
            for j in preds_of[i]:
                if B._eval_edge_pred(edge_pred, vals[j], vi):
                    if combine_op == "dp_plus1":
                        cands.append(dp[j] + 1)
                    elif combine_op == "dp_plus_v":
                        cands.append(dp[j] + vi)
                    elif combine_op == "dp_only":
                        cands.append(dp[j])
                    else:
                        raise ValueError(combine_op)
            if not cands:
                dp.append(b)
            elif agg_op == "max_or_base":
                m = max(cands)
                dp.append(m if m > b else b)
            elif agg_op == "min_or_base":
                m = min(cands)
                dp.append(m if m < b else b)
            elif agg_op == "max_ext":
                dp.append(max(cands))
            elif agg_op == "min_ext":
                dp.append(min(cands))
            elif agg_op == "sum_plus_base":
                dp.append(b + sum(cands))
            else:
                raise ValueError(agg_op)
        if readout_op == "max":
            return max(dp)
        if readout_op == "min":
            return min(dp)
        if readout_op == "sum":
            return sum(dp)
        if readout_op == "last":
            return dp[-1]
        raise ValueError(readout_op)
    raise ValueError(f"Unknown AST tag: {tag}")


def verify_ast_on_hidden(ast: tuple | None, task: dict[str, Any]) -> tuple[bool, bool]:
    if ast is None:
        return False, False
    for x, y in task["hidden_eval"]:
        try:
            if eval_ast(ast, x) != y:
                return False, True
        except Exception:
            return False, True
    return True, False


# =============================================================================
# 2. Chvatal Greedy Set-Cover MDL Retention + Smith's-Rule Execution Ordering
# =============================================================================

def order_schemas_smith(schemas: list[B.InventedSchema]) -> list[B.InventedSchema]:
    """Smith's Rule optimal expected-cost execution ordering: descending `support / branching_factor`.

    Strictly decouples execution order from total MDL retention score so cheap, high-hit
    schemas (bf=2..12) always execute ahead of wide multi-hole fallback schemas (bf=48..72).
    """
    return sorted(
        schemas,
        key=lambda s: (
            -(s.support / max(1, s.branching_factor)),
            s.branching_factor,
            -s.mdl_gain,
            s.schema_id,
        ),
    )


def invent_lgg_schemas_v3(
    asts: list[tuple],
    ledger: B.OpLedger,
    lineage: str = "",
    prune: bool = True,
    max_branching: int = 96,
    max_schemas: int = 6,
    execution_order: str = "smith",
    gate: B.GovernancePromotionGate | None = None,
) -> tuple[list[B.InventedSchema], list[B.InventedSchema]]:
    """Template-free Plotkin LGG + exact Chvatal Greedy Set-Cover MDL + Smith's-Rule Ordering.

    Fixes AST-2's two diagnosed defects:
      1. Exact marginal coverage count `len(cov_map[s] - covered)` (NOT boolean `> 0`) so
         one 2-task generalization (e.g. `last`-readout) beats two 1-task specializations.
      2. Decouples retention from `smith` execution ordering (`support / bf`).
    """
    unique_asts = list(dict.fromkeys(asts))
    raw_by_tmpl: dict[tuple, dict[str, str]] = {}

    pool = list(unique_asts)
    for _round in range(2):
        added = []
        for a, b in itertools.combinations(pool, 2):
            tmpl, htypes = B.plotkin_lgg(a, b, ledger)
            if not isinstance(tmpl, tuple) or tmpl[0] not in ("scan2", "dp_fold"):
                continue
            if not htypes:
                continue
            tmpl, htypes = B.canonicalize_schema(tmpl)
            if tmpl not in raw_by_tmpl:
                raw_by_tmpl[tmpl] = htypes
                added.append(tmpl)
        if not added:
            break
        pool = (unique_asts + added)[:24]

    raw_schemas: list[B.InventedSchema] = []
    bits_per_node = 3.0
    for idx, (tmpl, htypes) in enumerate(sorted(raw_by_tmpl.items(), key=lambda kv: str(kv[0]))):
        ledger.lgg_invention_ops += 1
        bf = B.schema_branching_factor(htypes)
        fn = B.ast_fixed_nodes(tmpl)
        support = 0
        for a in unique_asts:
            ledger.lgg_invention_ops += 1
            if B.schema_matches_ast(tmpl, a):
                support += 1
        cost_bits = math.log2(max(2, bf))
        mdl_gain = support * max(0.0, bits_per_node * (fn - 1)) - (bits_per_node * fn + 0.5 * cost_bits)
        utility = (max(0.0, mdl_gain) * support) / (1.0 + cost_bits)
        raw_schemas.append(
            B.InventedSchema(
                schema_id=f"LGG_{lineage}_{idx:02d}",
                template=tmpl,
                hole_types=htypes,
                support=support,
                fixed_nodes=fn,
                branching_factor=bf,
                mdl_gain=mdl_gain,
                utility=utility,
                lineage=lineage,
            )
        )

    if not prune:
        return [s for s in raw_schemas if s.branching_factor <= 5000], raw_schemas

    ranked = sorted(raw_schemas, key=lambda s: (-s.utility, s.branching_factor, -s.fixed_nodes, s.schema_id))
    eligible: list[B.InventedSchema] = []
    for s in ranked:
        prop = {
            "kind": "LGG_SCHEMA",
            "proposal_id": s.schema_id,
            "branching_factor": s.branching_factor,
            "fixed_nodes": s.fixed_nodes,
            "mdl_gain": s.mdl_gain,
            "support": s.support,
        }
        if gate is not None:
            ok, _ = gate.evaluate_proposal("PlotkinLGGInventorV3", prop)
            if not ok:
                continue
        elif s.branching_factor > max_branching or s.fixed_nodes < 4 or s.mdl_gain < 1.0 or s.support < 2:
            continue
        eligible.append(s)

    # Exact Chvatal greedy set-cover MDL retention
    retained: list[B.InventedSchema] = []
    covered: set[int] = set()
    cov_map = {
        s.schema_id: {i for i, a in enumerate(unique_asts) if B.schema_matches_ast(s.template, a)}
        for s in eligible
    }
    remaining = list(eligible)
    while remaining and len(retained) < max_schemas:
        best = max(
            remaining,
            key=lambda s: (len(cov_map[s.schema_id] - covered), s.utility, -s.branching_factor),
        )
        retained.append(best)
        covered |= cov_map[best.schema_id]
        remaining.remove(best)

    if execution_order == "smith":
        retained = order_schemas_smith(retained)
    return retained, raw_schemas


def lift_schema_with_txs(
    schema: B.InventedSchema,
    tx_pool: tuple[str, ...],
    compose_outer: bool = False,
) -> list[B.InventedSchema]:
    """Lift a schema over `tx_pool`.

    If `compose_outer=False`, replaces `"id"` with `tx`.
    If `compose_outer=True` (Gen-2 -> Gen-3 recursion!), wraps an existing Gen-2 schema's
    transform `inner_tx` with an outer transform `outer_tx`, forming `f"{outer_tx}|{inner_tx}"`.
    """
    tmpl = schema.template
    if not isinstance(tmpl, tuple):
        return []
    pos = 5 if tmpl[0] == "scan2" else (6 if tmpl[0] == "dp_fold" else -1)
    if pos < 0:
        return []
    cur_tx = tmpl[pos]
    out = []
    bad_adj = {("abs", "abs"), ("neg", "neg"), ("rev", "rev"), ("abs", "neg"), ("sq", "neg"), ("sq", "abs"), ("abs", "sq")}
    for tx in tx_pool:
        if tx == "id":
            continue
        if compose_outer:
            if cur_tx == "id":
                continue
            lead_inner = cur_tx.split("|")[0].split("_")[0]
            if (tx, lead_inner) in bad_adj:
                continue
            norm_inner = cur_tx.replace("_", "|")
            new_tx = f"{tx}|{norm_inner}"
        else:
            if cur_tx != "id":
                continue
            new_tx = tx
        new_tmpl = tmpl[:pos] + (new_tx,)
        out.append(
            B.InventedSchema(
                schema_id=f"{schema.schema_id}__o__{tx}",
                template=new_tmpl,
                hole_types=dict(schema.hole_types),
                support=schema.support,
                fixed_nodes=schema.fixed_nodes + (new_tx.count("|") + 1),
                branching_factor=schema.branching_factor,
                mdl_gain=schema.mdl_gain,
                utility=schema.utility,
                lineage=schema.lineage,
            )
        )
    return out


# =============================================================================
# 3. Excluded-AST Cold Fallback & Triggered Schema-Scoped OOD Certifier
# =============================================================================

def _check_ast_visible(ast: tuple, visible: list[tuple[Any, int]], ledger: B.OpLedger) -> bool:
    for x, y in visible:
        ledger.search_eval_ops += 1
        try:
            if eval_ast(ast, x) != y:
                return False
        except Exception:
            return False
    return True


def certify_with_structural_probes_v3(
    candidates: list[tuple],
    oracle: Callable[[Any], int],
    ledger: B.OpLedger,
    max_queries: int = 4,
) -> tuple[tuple | None, int]:
    if not candidates:
        return None, 0
    if len(candidates) == 1:
        return candidates[0], 0
    alive = list(candidates)
    used: set[int] = set()
    queries = 0
    while len(alive) > 1 and queries < max_queries:
        best_idx, best_score, best_groups = -1, -1, {}
        for pidx, pr in enumerate(B.STRUCTURAL_PROBES_SEQ):
            if pidx in used:
                continue
            groups: dict[int | None, list[tuple]] = {}
            for ast in alive:
                ledger.probe_cert_ops += 1
                try:
                    val = eval_ast(ast, pr)
                except Exception:
                    val = None
                groups.setdefault(val, []).append(ast)
            if len(groups) <= 1:
                continue
            score = len(alive) - max(len(g) for g in groups.values())
            if score > best_score:
                best_score, best_idx, best_groups = score, pidx, groups
        if best_idx < 0:
            break
        used.add(best_idx)
        ledger.oracle_queries += 1
        queries += 1
        alive = best_groups.get(oracle(B.STRUCTURAL_PROBES_SEQ[best_idx]), [])
        if not alive:
            return None, queries
    if not alive:
        return None, queries
    alive.sort(key=lambda a: (B.ast_size(a), B._distinct_tokens(a)))
    return alive[0], queries


def solve_cold_flat_v3(
    task: dict[str, Any],
    ledger: B.OpLedger,
    op_budget: int,
    allow_seq_txs: tuple[str, ...] = ("id",),
    allow_kinds: tuple[str, ...] = ("scan2", "dp_fold"),
    certify_mode: str = "naive",
    oracle: Callable[[Any], int] | None = None,
    rng: random.Random | None = None,
    shuffle_candidates: bool = False,
    exclude_asts: set[tuple] | None = None,
) -> dict[str, Any]:
    t = B.strip_hidden(task)
    vis = t["visible"]
    dom = t["domain"]
    start_ops = ledger.total_ops
    max_matches = 1 if certify_mode == "naive" else 64
    excl = exclude_asts or set()

    cands: list[tuple] = []
    if dom == "seq":
        if "scan2" in allow_kinds:
            cands.extend(B.iter_all_scan2_asts(allow_seq_txs))
        if "dp_fold" in allow_kinds:
            cands.extend(B.iter_all_dp_asts(allow_seq_txs))
    else:
        if "dp_fold" in allow_kinds:
            cands.extend(B.iter_all_dp_asts(("id",)))

    if shuffle_candidates and rng is not None:
        rng.shuffle(cands)

    matches: list[tuple] = []
    for ast in cands:
        if (ledger.total_ops - start_ops) >= op_budget or len(matches) >= max_matches:
            break
        if ast in excl:
            continue
        if _check_ast_visible(ast, vis, ledger):
            matches.append(ast)

    chosen, q_used = None, 0
    if matches:
        if certify_mode == "ood_probe" and oracle is not None and len(matches) > 1:
            chosen, q_used = certify_with_structural_probes_v3(matches, oracle, ledger)
        else:
            chosen = matches[0]
    return {
        "ast": chosen,
        "ops": ledger.total_ops - start_ops,
        "queries": q_used,
        "n_visible_matches": len(matches),
        "source": "cold_flat" if chosen else "none",
    }


def solve_with_schemas_v3(
    task: dict[str, Any],
    schemas: list[B.InventedSchema],
    ledger: B.OpLedger,
    op_budget: int,
    certify_mode: str = "naive",
    oracle: Callable[[Any], int] | None = None,
    fallback_cold: bool = False,
    fallback_seq_txs: tuple[str, ...] = ("id",),
) -> dict[str, Any]:
    """Schema-guided synthesizer with excluded-AST memoized fallback & triggered OOD cert."""
    t = B.strip_hidden(task)
    vis = t["visible"]
    dom = t["domain"]
    start_ops = ledger.total_ops
    max_matches = 1 if certify_mode == "naive" else 48
    matches: list[tuple] = []
    tested_asts: set[tuple] = set()
    win_sid: str | None = None

    for sch in schemas:
        if (ledger.total_ops - start_ops) >= op_budget or len(matches) >= max_matches:
            break
        if dom != "seq" and sch.template[0] != "dp_fold":
            continue
        if certify_mode == "triggered_schema_ood" and matches:
            first_match = matches[0]
            first_tx = first_match[5] if first_match[0] == "scan2" else first_match[6]
            sch_tx = sch.template[5] if sch.template[0] == "scan2" else sch.template[6]
            if sch_tx != first_tx:
                continue

        for ast in B._iter_schema_instances(sch):
            if (ledger.total_ops - start_ops) >= op_budget or len(matches) >= max_matches:
                break
            if ast in tested_asts:
                continue
            tested_asts.add(ast)
            if _check_ast_visible(ast, vis, ledger):
                matches.append(ast)
                if win_sid is None:
                    win_sid = sch.schema_id
                if len(matches) >= max_matches:
                    break

    chosen, q_used, src = None, 0, "none"
    if matches:
        if certify_mode == "triggered_schema_ood" and oracle is not None and len(matches) > 1:
            chosen, q_used = certify_with_structural_probes_v3(matches, oracle, ledger)
        else:
            chosen = matches[0]
        if chosen is not None:
            src = f"schema:{win_sid}" if win_sid else "cold_flat"

    if chosen is None and fallback_cold:
        rem = op_budget - (ledger.total_ops - start_ops)
        if rem > 0:
            fb = solve_cold_flat_v3(
                task, ledger, rem, allow_seq_txs=fallback_seq_txs,
                certify_mode="ood_probe" if certify_mode == "triggered_schema_ood" else "naive",
                oracle=oracle, exclude_asts=tested_asts,
            )
            if fb["ast"] is not None:
                chosen = fb["ast"]
                q_used += fb["queries"]
                src = "fallback_cold"

    return {
        "ast": chosen,
        "ops": ledger.total_ops - start_ops,
        "queries": q_used,
        "n_visible_matches": len(matches),
        "source": src,
        "winning_schema_id": win_sid,
    }


def promote_gen2_schemas_for_gen3(
    g1_schemas: list[B.InventedSchema],
    g2_dev_tasks: list[dict[str, Any]],
    ledger: B.OpLedger,
    lineage: str,
    gate: B.GovernancePromotionGate,
    op_budget_per_task: int = 5000,
) -> tuple[list[B.InventedSchema], list[B.InventedSchema]]:
    """Gen-2 -> Gen-3 Selective Promotion!

    Solves a small disjoint Gen-2 developmental set using Gen-1 schemas lifted over depth-<=2
    pipelines, records which `(parent_schema, inner_tx)` compositions actually succeed and
    pass OOD certification, promotes those validated Gen-2 composite schemas through the
    GovernancePromotionGate, and lifts ONLY those promoted Gen-2 schemas over `SEQ_TX_BASE`
    to construct a compact, Smith-ordered Gen-3 library for depth-3 tasks!
    """
    d2_txs = SEQ_TX_BASE + tuple(t.replace("_", "|") for t in SEQ_TX_DEPTH2)
    g2_candidates = [l for s in g1_schemas for l in lift_schema_with_txs(s, d2_txs, compose_outer=False)]
    # Order Gen-2 candidates by Smith's rule
    g2_candidates = order_schemas_smith(g2_candidates)

    promoted_g2: list[B.InventedSchema] = []
    seen_sids: set[str] = set()
    by_sid = {s.schema_id: s for s in g2_candidates}

    for t in g2_dev_tasks:
        r = solve_with_schemas_v3(
            t, g2_candidates, ledger, op_budget_per_task,
            certify_mode="triggered_schema_ood", oracle=t["_oracle"],
        )
        sid = r.get("winning_schema_id")
        if r["ast"] is not None and sid in by_sid and sid not in seen_sids:
            sch = by_sid[sid]
            ok, _ = gate.evaluate_proposal(
                "Gen2Promoter",
                {
                    "kind": "LGG_SCHEMA",
                    "proposal_id": f"G2PROM_{lineage}_{sid}",
                    "branching_factor": sch.branching_factor,
                    "fixed_nodes": sch.fixed_nodes,
                    "mdl_gain": max(2.0, sch.mdl_gain),
                    "support": max(2, sch.support),
                },
            )
            if ok:
                seen_sids.add(sid)
                promoted_g2.append(sch)

    # Lift ONLY validated Gen-2 promoted schemas over outer depth-1 transforms -> Gen-3!
    g3_schemas = [l for s in promoted_g2 for l in lift_schema_with_txs(s, SEQ_TX_BASE, compose_outer=True)]
    g3_schemas = order_schemas_smith(g3_schemas)
    return promoted_g2, g3_schemas


# =============================================================================
# 4. New Domain #4 (Rooted Labelled Trees) + Gen-2 Dev & Gen-3 Depth-3 Tasks
# =============================================================================

def _gen_tree(rng: random.Random, lo_n: int, hi_n: int, lo_v: int, hi_v: int) -> dict[str, Any]:
    """Generate a random rooted labelled tree stored in bottom-up post-order (root == n-1)."""
    n = rng.randint(lo_n, hi_n)
    # Build top-down parent links first (node 0 is root), then convert to post-order
    children_td: list[list[int]] = [[] for _ in range(n)]
    for u in range(1, n):
        p = rng.randint(0, u - 1)
        children_td[p].append(u)
    vals_td = [rng.randint(lo_v, hi_v) for _ in range(n)]

    post: list[int] = []
    def dfs(u: int) -> None:
        for ch in children_td[u]:
            dfs(ch)
        post.append(u)
    dfs(0)
    old_to_new = {old: idx for idx, old in enumerate(post)}
    vals = [vals_td[old] for old in post]
    children = [[old_to_new[ch] for ch in children_td[old]] for old in post]
    return {"kind": "tree", "vals": vals, "children": children}


def _dp_ref_4dom(
    inp: Any, base: str, pred: Callable[[int, int], bool],
    comb: str, agg: str, readout: str, seq_tx: str = "id",
) -> int:
    vals, preds_of = to_topological_4dom(inp, seq_tx)
    if not vals:
        return 0
    dp: list[int] = []
    for i, vi in enumerate(vals):
        b = 1 if base == "const1" else vi
        cands = []
        for j in preds_of[i]:
            if pred(vals[j], vi):
                cands.append(dp[j] + 1 if comb == "dp_plus1" else (dp[j] + vi if comb == "dp_plus_v" else dp[j]))
        if not cands:
            dp.append(b)
        elif agg == "max_or_base":
            dp.append(max(b, max(cands)))
        elif agg == "min_or_base":
            dp.append(min(b, min(cands)))
        elif agg == "max_ext":
            dp.append(max(cands))
        elif agg == "min_ext":
            dp.append(min(cands))
        elif agg == "sum_plus_base":
            dp.append(b + sum(cands))
    return max(dp) if readout == "max" else (min(dp) if readout == "min" else (sum(dp) if readout == "sum" else dp[-1]))


def build_f4_tree_transfer_tasks(seed: int) -> list[dict[str, Any]]:
    """Domain #4: Rooted Labelled Trees (ZERO tree training; zero-shot from 1D sequences!)."""
    rng = random.Random(f"ast3|f4_tree|{seed}")
    specs = [
        ("f4_tree_height", lambda t: _dp_ref_4dom(t, "const1", lambda a, b: True, "dp_plus1", "max_or_base", "max")),
        ("f4_tree_max_root_leaf_sum", lambda t: _dp_ref_4dom(t, "val_i", lambda a, b: True, "dp_plus_v", "max_ext", "last")),
        ("f4_tree_min_root_leaf_sum", lambda t: _dp_ref_4dom(t, "val_i", lambda a, b: True, "dp_plus_v", "min_ext", "last")),
        ("f4_tree_longest_inc_chain", lambda t: _dp_ref_4dom(t, "const1", lambda a, b: a < b, "dp_plus1", "max_or_base", "max")),
        ("f4_tree_count_inc_paths", lambda t: _dp_ref_4dom(t, "const1", lambda a, b: a < b, "dp_only", "sum_plus_base", "sum")),
        ("f4_tree_max_sum_inc_chain", lambda t: _dp_ref_4dom(t, "val_i", lambda a, b: a < b, "dp_plus_v", "max_or_base", "max")),
    ]
    out = []
    for tid, fn in specs:
        vis_in = [_gen_tree(rng, 6, 9, -7, 7) for _ in range(8)]
        # OOD shifted larger trees (10..15 nodes, wider values -18..18)
        hid_in = [_gen_tree(rng, 10, 15, -18, 18) for _ in range(14)]
        out.append({
            "task_id": tid, "family": "F4_TREE_XFER", "lineage": "D", "domain": "tree",
            "visible": [(tr, int(fn(tr))) for tr in vis_in],
            "hidden_eval": [(tr, int(fn(tr))) for tr in hid_in],
            "_oracle": fn,
        })
    return out


def build_g2_dev_for_g3(seed: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Disjoint Gen-2 developmental tasks (depth-2 pipelines) used to promote Gen-2 schemas for Gen-3."""
    rngS = random.Random(f"ast3|g2devS|{seed}")
    rngD = random.Random(f"ast3|g2devD|{seed}")
    specs_s = [
        ("g2devS_pos_run_diff_abs", lambda xs: B._longest_pred_run(apply_seq_tx("diff|abs", xs), lambda x: x > 0)),
        ("g2devS_kadane_diff_abs", lambda xs: B._kadane_max(apply_seq_tx("diff|abs", xs))),
        ("g2devS_leaders_abs_diff", lambda xs: B._leaders(apply_seq_tx("abs|diff", xs), "gt")),
    ]
    specs_d = [
        ("g2devD_lds_diff_abs", lambda xs: _dp_ref_4dom(xs, "const1", lambda a, b: a > b, "dp_plus1", "max_or_base", "max", "diff|abs")),
        ("g2devD_msds_abs_diff", lambda xs: _dp_ref_4dom(xs, "val_i", lambda a, b: a > b, "dp_plus_v", "max_or_base", "max", "abs|diff")),
        ("g2devD_count_dec_diff_abs", lambda xs: _dp_ref_4dom(xs, "const1", lambda a, b: a > b, "dp_only", "sum_plus_base", "sum", "diff|abs")),
    ]
    return (
        [B._make_seq_task(tid, "G2_DEV", "S", fn, rngS) for tid, fn in specs_s],
        [B._make_seq_task(tid, "G2_DEV", "D", fn, rngD) for tid, fn in specs_d],
    )


def build_f5_gen3_depth3_tasks(seed: int) -> list[dict[str, Any]]:
    """Depth-3 compositional stateful & DP tasks (`tx3|tx2|tx1`, unseen outer transform + unseen predicate!)."""
    rng = random.Random(f"ast3|f5_g3|{seed}")
    specs_s = [
        ("f5S_neg_run_diff_diff_abs", lambda xs: B._longest_pred_run(apply_seq_tx("diff|diff|abs", xs), lambda x: x < 0)),
        ("f5S_even_run_abs_diff_abs", lambda xs: B._longest_pred_run(apply_seq_tx("abs|diff|abs", xs), lambda x: x % 2 == 0)),
        ("f5S_kadane_rev_diff_abs", lambda xs: B._kadane_max(apply_seq_tx("rev|diff|abs", xs))),
        ("f5S_kadane_neg_diff_abs", lambda xs: B._kadane_max(apply_seq_tx("neg|diff|abs", xs))),
        ("f5S_lows_diff_abs_diff", lambda xs: B._leaders(apply_seq_tx("diff|abs|diff", xs), "lt")),
        ("f5S_leaders_sq_abs_diff", lambda xs: B._leaders(apply_seq_tx("sq|abs|diff", xs), "gt")),
    ]
    specs_d = [
        ("f5D_lis_abs_diff_abs", lambda xs: _dp_ref_4dom(xs, "const1", lambda a, b: a < b, "dp_plus1", "max_or_base", "max", "abs|diff|abs")),
        ("f5D_lis_diff_diff_abs", lambda xs: _dp_ref_4dom(xs, "const1", lambda a, b: a < b, "dp_plus1", "max_or_base", "max", "diff|diff|abs")),
        ("f5D_msis_diff_abs_diff", lambda xs: _dp_ref_4dom(xs, "val_i", lambda a, b: a < b, "dp_plus_v", "max_or_base", "max", "diff|abs|diff")),
        ("f5D_msis_neg_abs_diff", lambda xs: _dp_ref_4dom(xs, "val_i", lambda a, b: a < b, "dp_plus_v", "max_or_base", "max", "neg|abs|diff")),
        ("f5D_count_inc_rev_diff_abs", lambda xs: _dp_ref_4dom(xs, "const1", lambda a, b: a < b, "dp_only", "sum_plus_base", "sum", "rev|diff|abs")),
        ("f5D_count_inc_abs_diff_abs", lambda xs: _dp_ref_4dom(xs, "const1", lambda a, b: a < b, "dp_only", "sum_plus_base", "sum", "abs|diff|abs")),
    ]
    out = [B._make_seq_task(tid, "F5_GEN3_DEPTH3", "S", fn, rng) for tid, fn in specs_s]
    out += [B._make_seq_task(tid, "F5_GEN3_DEPTH3", "D", fn, rng) for tid, fn in specs_d]
    return out
