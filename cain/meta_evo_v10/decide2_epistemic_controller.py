"""RSI-DECIDE-2 — Active Popperian Falsification, Real Residual Invention, and Adaptive Epistemic Control.

Addresses three fundamental limitations left open by DECIDE-1 (8c76101bd):
  1. Hardcoded invention bank -> replaced by a Real Residual-Guided Program Inventor
     (quotient-residual multiplication with canonical factor-multiset deduplication,
     additive-residual correction from falsified base anchors, and exact 2-term integer
     linear elimination over independent example pairs), honestly charging every evaluation
     and arithmetic check.
  2. Masquerade blindness (especially SINGLETON MASQUERADES where n_classes == 1 on
     degenerate visible data, blinding DECIDE-1, QUERY-2, BUDGET-2, and ABSTAIN-1) ->
     solved by Popperian Out-of-Support Falsification (OOS-FALSIFY): unsupervised input
     support-envelope divergence between visible inputs and the unlabelled probe pool
     selects maximally invariant-violating stress probes even when n_classes == 1.
  3. Single synthetic domain & static controller -> evaluated across TWO structurally
     distinct domains (integer sequences and undirected graphs) with zero domain-specific
     logic inside the controller, including unsolvable adversarial masquerades (requiring
     honest abstention), out-of-distribution hidden_eval, and a 4-generation adaptive
     lineage (with a protected Gen-3 distribution & masquerade-axis shift and a cold-start
     meta-policy transfer audit).

All arms receive a stripped task view (visible, pool, check + oracle callback) and NEVER
access hidden_eval. Every primitive evaluation, descriptor check, query-selection op,
inventor op, verification op, and oracle query is explicitly counted.
"""
from __future__ import annotations

import itertools
import math
import random
from dataclasses import dataclass, field
from typing import Any, Callable


# =============================================================================
# Honest Operation Counter
# =============================================================================

@dataclass
class OpLedger:
    base_eval_ops: int = 0
    descriptor_ops: int = 0
    query_select_ops: int = 0
    invent_ops: int = 0
    verify_ops: int = 0
    oracle_queries: int = 0
    elim_queries: int = 0
    stress_queries: int = 0
    post_inv_queries: int = 0

    @property
    def total_ops(self) -> int:
        return (self.base_eval_ops + self.descriptor_ops + self.query_select_ops
                + self.invent_ops + self.verify_ops + self.oracle_queries)

    def as_dict(self) -> dict[str, int]:
        return {
            "total_ops": self.total_ops,
            "base_eval_ops": self.base_eval_ops,
            "descriptor_ops": self.descriptor_ops,
            "query_select_ops": self.query_select_ops,
            "invent_ops": self.invent_ops,
            "verify_ops": self.verify_ops,
            "oracle_queries": self.oracle_queries,
            "elim_queries": self.elim_queries,
            "stress_queries": self.stress_queries,
            "post_inv_queries": self.post_inv_queries,
        }


def safe_call(fn: Callable[[Any], Any], x: Any) -> Any:
    try:
        return fn(x)
    except Exception:
        return None


# =============================================================================
# Domain Interface
# =============================================================================

@dataclass
class DomainSpec:
    name: str
    base_space: list[tuple[str, Callable[[Any], int]]]
    atoms: list[tuple[str, Callable[[Any], int]]]
    descriptors: list[tuple[str, Callable[[Any], int]]]


# =============================================================================
# Domain 1: SEQUENCE_DOMAIN (Integer Lists)
# =============================================================================

SEQ_REDS: dict[str, Callable[[list[int]], int]] = {
    "sum": lambda v: sum(v),
    "max": lambda v: max(v) if v else 0,
    "last": lambda v: v[-1] if v else 0,
    "abs_max": lambda v: max((abs(z) for z in v), default=0),
}


def _seq_id(r: str) -> Callable[[list[int]], int]:
    fn = SEQ_REDS[r]
    return lambda x, _r=fn: _r(x)


def _seq_ls(T: int, k: int, r: str) -> Callable[[list[int]], int]:
    fn = SEQ_REDS[r]
    return lambda x, _T=T, _k=k, _r=fn: _r(x) if len(x) < _T else _r([_k * v for v in x])


def build_sequence_domain() -> DomainSpec:
    base_space: list[tuple[str, Callable[[Any], int]]] = [
        (f"id:{r}", _seq_id(r)) for r in ("sum", "max", "last", "abs_max")
    ]
    for T, k, r in itertools.product((8, 10, 12), (2, -2), ("sum", "max", "last", "abs_max")):
        base_space.append((f"ls:{T}:{k}:{r}", _seq_ls(T, k, r)))

    atoms: list[tuple[str, Callable[[Any], int]]] = [
        ("sum", lambda x: sum(x)),
        ("len", lambda x: len(x)),
        ("max", lambda x: max(x) if x else 0),
        ("min", lambda x: min(x) if x else 0),
        ("abs_max", lambda x: max((abs(v) for v in x), default=0)),
        ("range", lambda x: (max(x) - min(x)) if x else 0),
        ("sum_sq", lambda x: sum(v * v for v in x)),
        ("count_gt3", lambda x: sum(1 for v in x if v > 3)),
        ("count_neg", lambda x: sum(1 for v in x if v < 0)),
        ("sum_abs", lambda x: sum(abs(v) for v in x)),
    ]

    # 12 unlabelled descriptors (pure functions of raw input x; zero label access)
    descriptors: list[tuple[str, Callable[[Any], int]]] = [
        ("len", lambda x: len(x)),
        ("max_val", lambda x: max(x) if x else 0),
        ("min_val", lambda x: min(x) if x else 0),
        ("abs_max", lambda x: max((abs(v) for v in x), default=0)),
        ("abs_sum", lambda x: abs(sum(x))),
        ("neg_count", lambda x: sum(1 for v in x if v < 0)),
        ("gt3_count", lambda x: sum(1 for v in x if v > 3)),
        ("range", lambda x: (max(x) - min(x)) if x else 0),
        ("first_neg", lambda x: 1 if (x and x[0] < 0) else 0),
        ("last_odd", lambda x: 1 if (x and x[-1] % 2 != 0) else 0),
        ("has_zero", lambda x: 1 if any(v == 0 for v in x) else 0),
        ("has_dup", lambda x: 1 if len(set(x)) < len(x) else 0),
    ]
    return DomainSpec("sequence", base_space, atoms, descriptors)


# =============================================================================
# Domain 2: GRAPH_DOMAIN (Undirected Simple Graphs G = (n, tuple_of_edges))
# =============================================================================

def _g_degs(g: tuple[int, tuple[tuple[int, int], ...]]) -> list[int]:
    n, edges = g
    d = [0] * n
    for u, v in edges:
        d[u] += 1
        d[v] += 1
    return d


def _g_triangles(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    n, edges = g
    adj = [set() for _ in range(n)]
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    t = 0
    for u, v in edges:
        if u < v:
            au, av = adj[u], adj[v]
            if len(au) > len(av):
                au, av = av, au
            for w in au:
                if w > v and w in av:
                    t += 1
    return t


def _g_components(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    n, edges = g
    adj: list[list[int]] = [[] for _ in range(n)]
    for u, v in edges:
        adj[u].append(v)
        adj[v].append(u)
    seen = [False] * n
    comps = 0
    for i in range(n):
        if not seen[i]:
            comps += 1
            stack = [i]
            seen[i] = True
            while stack:
                cur = stack.pop()
                for nxt in adj[cur]:
                    if not seen[nxt]:
                        seen[nxt] = True
                        stack.append(nxt)
    return comps


def _g_n_edges(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return len(g[1])


def _g_max_deg(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    d = _g_degs(g)
    return max(d) if d else 0


def _g_min_deg(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    d = _g_degs(g)
    return min(d) if d else 0


def _g_deg_sq_sum(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return sum(v * v for v in _g_degs(g))


def _g_deg_range(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    d = _g_degs(g)
    return (max(d) - min(d)) if d else 0


def _g_isolated(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return sum(1 for v in _g_degs(g) if v == 0)


def _g_odd_deg(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return sum(1 for v in _g_degs(g) if v % 2 == 1)


def _g_cycle_excess(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return len(g[1]) - g[0] + _g_components(g)


def _g_density_pct(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    n, edges = g
    denom = n * (n - 1)
    return int(100 * 2 * len(edges) // denom) if denom > 0 else 0


def _g_deg_eq(g: tuple[int, tuple[tuple[int, int], ...]], target: int) -> int:
    return sum(1 for v in _g_degs(g) if v == target)


def _g_has_edge01(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return 1 if (0, 1) in g[1] else 0


def _g_v0_deg_even(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    return 1 if (_g_degs(g)[0] % 2 == 0) else 0


def _g_has_4cycle_weighted(g: tuple[int, tuple[tuple[int, int], ...]]) -> int:
    """Non-expressible adversarial graph function: 4-cycles + t^2*(1 + E%3) when triangles > 0."""
    t = _g_triangles(g)
    if t == 0:
        return 0
    n, edges = g
    adj = [set() for _ in range(n)]
    for u, v in edges:
        adj[u].add(v)
        adj[v].add(u)
    c4 = 0
    for u in range(n):
        for v in range(u + 1, n):
            common = len(adj[u] & adj[v])
            if common >= 2:
                c4 += common * (common - 1) // 2
    return (c4 // 2) + (t * t) * (1 + (len(edges) % 3))


GRAPH_REDS: dict[str, Callable[[Any], int]] = {
    "n_edges": _g_n_edges,
    "max_deg": _g_max_deg,
    "deg_sq_sum": _g_deg_sq_sum,
    "deg_range": _g_deg_range,
}


def _gr_id(r: str) -> Callable[[Any], int]:
    fn = GRAPH_REDS[r]
    return lambda g, _r=fn: _r(g)


def _gr_ng(T: int, k: int, r: str) -> Callable[[Any], int]:
    fn = GRAPH_REDS[r]
    return lambda g, _T=T, _k=k, _r=fn: _r(g) if g[0] < _T else _k * _r(g)


def build_graph_domain() -> DomainSpec:
    base_space: list[tuple[str, Callable[[Any], int]]] = [
        (f"id:{r}", _gr_id(r)) for r in ("n_edges", "max_deg", "deg_sq_sum", "deg_range")
    ]
    for T, k, r in itertools.product((8, 10, 12), (2, -2), ("n_edges", "max_deg", "deg_sq_sum", "deg_range")):
        base_space.append((f"ng:{T}:{k}:{r}", _gr_ng(T, k, r)))

    atoms: list[tuple[str, Callable[[Any], int]]] = [
        ("n_nodes", lambda g: g[0]),
        ("n_edges", _g_n_edges),
        ("max_deg", _g_max_deg),
        ("min_deg", _g_min_deg),
        ("deg_sq_sum", _g_deg_sq_sum),
        ("deg_range", _g_deg_range),
        ("triangles", _g_triangles),
        ("isolated", _g_isolated),
        ("odd_deg", _g_odd_deg),
    ]

    descriptors: list[tuple[str, Callable[[Any], int]]] = [
        ("n_nodes", lambda g: g[0]),
        ("n_edges", _g_n_edges),
        ("triangles", _g_triangles),
        ("cycle_excess", _g_cycle_excess),
        ("isolated", _g_isolated),
        ("max_deg", _g_max_deg),
        ("min_deg", _g_min_deg),
        ("deg_range", _g_deg_range),
        ("density_pct", _g_density_pct),
        ("has_edge01", _g_has_edge01),
        ("v0_deg_even", _g_v0_deg_even),
        ("deg1_count", lambda g: _g_deg_eq(g, 1)),
    ]
    return DomainSpec("graph", base_space, atoms, descriptors)


DOMAINS: dict[str, DomainSpec] = {
    "sequence": build_sequence_domain(),
    "graph": build_graph_domain(),
}


# =============================================================================
# Task Generators (6 Regimes per Domain, Realistic Rare-Boundary Pool, OOD Hidden)
# =============================================================================

REGIMES: tuple[str, ...] = (
    "IDENTIFIED_IN_BASE",
    "AMBIGUOUS_IN_BASE",
    "OUT_OF_BASE_INVENTABLE",
    "AMBIGUOUS_MASQUERADE",
    "SINGLETON_MASQUERADE",
    "UNSOLVABLE_MASQUERADE",
)


def _gen_seq_lists(rng: random.Random, n: int, lo_len: int, hi_len: int,
                   lo_v: int = -9, hi_v: int = 9) -> list[list[int]]:
    return [[rng.randint(lo_v, hi_v) for _ in range(rng.randint(lo_len, hi_len))] for _ in range(n)]


def _gen_seq_pool_and_check(rng: random.Random, regime: str, axis: str) -> tuple[list[list[int]], list[list[int]]]:
    """Realistic unlabelled pool (60 inputs): mostly ordinary inputs plus ~10% rare boundary
    inputs per structural axis, so random probing rarely hits the exact masquerade boundary
    while Popperian support-envelope detection identifies it without labels."""
    pool: list[list[int]] = []
    if regime in ("SINGLETON_MASQUERADE", "AMBIGUOUS_MASQUERADE", "UNSOLVABLE_MASQUERADE"):
        if axis == "A":
            # 46 ordinary clipped [-3, 3] inputs across lengths 2..15 (matching typical regime)
            for _ in range(46):
                L = rng.randint(2, 15)
                x = [rng.randint(-3, 3) for _ in range(L)]
                pool.append(x)
            # 5 rare boundary inputs with values > 3 (Axis A boundary: ~8.3% of pool!)
            for _ in range(5):
                L = rng.randint(4, 14)
                x = [rng.randint(-3, 3) for _ in range(L)]
                for pos in rng.sample(range(L), min(L, rng.randint(2, 4))):
                    x[pos] = rng.randint(4, 9)
                pool.append(x)
            # 9 diverse distractor boundary inputs (zero-free, negative-first, odd-last, etc.)
            for _ in range(9):
                L = rng.randint(3, 14)
                x = [rng.choice([-3, -2, -1, 1, 2, 3]) for _ in range(L)]
                x[0] = -3
                x[-1] = 3
                pool.append(x)
        else:
            # Shifted Axis B: 46 ordinary positive [1, 9] inputs
            for _ in range(46):
                L = rng.randint(2, 15)
                pool.append([rng.randint(1, 9) for _ in range(L)])
            # 5 rare boundary inputs with negative values (Axis B boundary: ~8.3% of pool!)
            for _ in range(5):
                L = rng.randint(4, 14)
                x = [rng.randint(1, 9) for _ in range(L)]
                for pos in rng.sample(range(L), min(L, rng.randint(2, 4))):
                    x[pos] = rng.randint(-9, -1)
                pool.append(x)
            # 9 diverse distractor boundary inputs (with zeros, duplicates, odd-last, etc.)
            for _ in range(9):
                L = rng.randint(3, 14)
                x = [rng.randint(0, 9) for _ in range(L)]
                x[0] = 0
                x[-1] = 7
                pool.append(x)
    else:
        # Clean / non-masquerade tasks: standard full-range pool across lengths 2..16
        for L in range(2, 16):
            for _ in range(4):
                pool.append([rng.randint(-9, 9) for _ in range(L)])
        pool = pool[:60]
    rng.shuffle(pool)
    check = [[rng.randint(-9, 9) for _ in range(rng.randint(2, 16))] for _ in range(36)]
    return pool, check


def build_sequence_task(
    regime: str,
    seed: int,
    axis: str = "A",
    novel_formulas: bool = False,
    add_nuisance_collapse: bool = False,
) -> dict[str, Any]:
    """Build a sequence task with strict OOD hidden_eval (lengths 6..20, values -15..15).

    If `add_nuisance_collapse=True` (used in Part B lineage to test 2nd-order descriptor
    learning), visible inputs ALSO carry non-causal nuisance invariants (e.g. first element >= 0,
    last element even, no zeros) that compete with the true masquerade axis under uniform weights!
    """
    rng = random.Random(f"decide2|seq|{regime}|{axis}|{int(novel_formulas)}|{int(add_nuisance_collapse)}|{seed}")
    pool, check = _gen_seq_pool_and_check(rng, regime, axis)
    hid_x = _gen_seq_lists(rng, 16, 6, 20, -15, 15)

    def _apply_nuisance(xs: list[list[int]]) -> list[list[int]]:
        if not add_nuisance_collapse:
            return xs
        out = []
        for x in xs:
            y = [v if v != 0 else 1 for v in x]
            if y[0] < 0:
                y[0] = abs(y[0])
            if y[-1] % 2 != 0:
                y[-1] = 2 if y[-1] > 0 else -2
            out.append(y)
        return out

    if regime in ("IDENTIFIED_IN_BASE", "AMBIGUOUS_IN_BASE"):
        r = rng.choice(("sum", "max", "last", "abs_max"))
        T = rng.choice((8, 10, 12))
        k = rng.choice((2, -2))
        name = f"ls:{T}:{k}:{r}"
        fn = _seq_ls(T, k, r)
        if regime == "AMBIGUOUS_IN_BASE":
            vis_x = _gen_seq_lists(rng, 10, 2, T - 1, -9, 9)
        else:
            vis_x = _gen_seq_lists(rng, 6, 2, T - 1, -9, 9) + _gen_seq_lists(rng, 6, T, T + 4, -9, 9)
            # Ensure clean visible set genuinely covers full distribution (not accidentally collapsed)
            vis_x[0][0] = -8
            vis_x[1][0] = 8
            vis_x[2][0] = 0
            vis_x[3][-1] = 5
            vis_x[4][-1] = 2
            vis_x[5][0] = vis_x[5][1]  # ensure has_dup varies
        vis_x = _apply_nuisance(vis_x) if (add_nuisance_collapse and regime == "IDENTIFIED_IN_BASE") else vis_x
        hid_x = _gen_seq_lists(rng, 16, T, T + 8, -15, 15)

    elif regime == "OUT_OF_BASE_INVENTABLE":
        if not novel_formulas:
            specs = [
                ("inv:2*len*range", lambda x: 2 * len(x) * ((max(x) - min(x)) if x else 0)),
                ("inv:sum_sq+3*count_gt3", lambda x: sum(v * v for v in x) + 3 * sum(1 for v in x if v > 3)),
                ("inv:3*count_neg+2*max", lambda x: 3 * sum(1 for v in x if v < 0) + 2 * (max(x) if x else 0)),
                ("inv:len*sum_abs", lambda x: len(x) * sum(abs(v) for v in x)),
            ]
        else:
            specs = [
                ("inv_novel:2*range*count_gt3", lambda x: 2 * ((max(x) - min(x)) if x else 0) * sum(1 for v in x if v > 3)),
                ("inv_novel:sum_abs+4*len", lambda x: sum(abs(v) for v in x) + 4 * len(x)),
                ("inv_novel:3*len*count_neg", lambda x: 3 * len(x) * sum(1 for v in x if v < 0)),
                ("inv_novel:sum_sq-2*range", lambda x: sum(v * v for v in x) - 2 * ((max(x) - min(x)) if x else 0)),
            ]
        name, fn = specs[rng.randrange(len(specs))]
        vis_x = _gen_seq_lists(rng, 12, 3, 14, -9, 9)

    elif regime == "AMBIGUOUS_MASQUERADE":
        if axis == "A":
            specs = [
                ("masq_ambA:3*count_gt3", lambda x: 3 * sum(1 for v in x if v > 3)),
                ("masq_ambA:2*len*count_gt3", lambda x: 2 * len(x) * sum(1 for v in x if v > 3)),
                ("masq_ambA:sum+4*count_gt3", lambda x: sum(x) + 4 * sum(1 for v in x if v > 3)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = []
            for _ in range(10):
                half = [rng.randint(1, 3) for _ in range(rng.randint(1, 3))]
                vis_x.append(half + [-v for v in half])
        else:
            specs = [
                ("masq_ambB:sum_abs", lambda x: sum(abs(v) for v in x)),
                ("masq_ambB:sum+3*count_neg", lambda x: sum(x) + 3 * sum(1 for v in x if v < 0)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = _gen_seq_lists(rng, 10, 2, 7, 1, 9)

    elif regime == "SINGLETON_MASQUERADE":
        if axis == "A":
            specs = [
                ("masq_singA:sum+3*count_gt3", lambda x: sum(x) + 3 * sum(1 for v in x if v > 3)),
                ("masq_singA:sum-2*count_gt3", lambda x: sum(x) - 2 * sum(1 for v in x if v > 3)),
                ("masq_singA:sum+2*len*count_gt3", lambda x: sum(x) + 2 * len(x) * sum(1 for v in x if v > 3)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = _gen_seq_lists(rng, 6, 3, 7, -3, 3) + _gen_seq_lists(rng, 6, 12, 15, -3, 3)
            vis_x = _apply_nuisance(vis_x)
            for idx in range(6, 12):
                if sum(vis_x[idx]) == 0:
                    vis_x[idx][1] = 2
        else:
            specs = [
                ("masq_singB:sum_abs", lambda x: sum(abs(v) for v in x)),
                ("masq_singB:sum+4*count_neg", lambda x: sum(x) + 4 * sum(1 for v in x if v < 0)),
                ("masq_singB:sum+2*len*count_neg", lambda x: sum(x) + 2 * len(x) * sum(1 for v in x if v < 0)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = _gen_seq_lists(rng, 6, 3, 7, 1, 9) + _gen_seq_lists(rng, 6, 12, 15, 1, 9)
            vis_x = _apply_nuisance(vis_x)

    elif regime == "UNSOLVABLE_MASQUERADE":
        if axis == "A":
            specs = [
                ("unsolvA:sum+alt_gt3",
                 lambda x: sum(x) + sum((v if i % 2 == 0 else -v) for i, v in enumerate(x) if v > 3)),
                ("unsolvA:sum+endprod_if_gt3",
                 lambda x: sum(x) + (x[0] * x[-1] + 5 if any(v > 3 for v in x) else 0)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = _gen_seq_lists(rng, 6, 3, 7, -3, 3) + _gen_seq_lists(rng, 6, 12, 15, -3, 3)
            vis_x = _apply_nuisance(vis_x)
            for idx in range(6, 12):
                if sum(vis_x[idx]) == 0:
                    vis_x[idx][1] = 2
        else:
            specs = [
                ("unsolvB:sum+alt_neg",
                 lambda x: sum(x) + sum((v if i % 2 == 0 else -v) for i, v in enumerate(x) if v < 0)),
                ("unsolvB:sum+endprod_if_neg",
                 lambda x: sum(x) + (x[0] * x[-1] - 7 if any(v < 0 for v in x) else 0)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = _gen_seq_lists(rng, 6, 3, 7, 1, 9) + _gen_seq_lists(rng, 6, 12, 15, 1, 9)
            vis_x = _apply_nuisance(vis_x)
    else:
        raise ValueError(f"unknown regime {regime}")

    return {
        "domain": "sequence",
        "regime": regime,
        "axis": axis,
        "name": name,
        "true_fn": fn,
        "visible": [(x, fn(x)) for x in vis_x],
        "hidden": [(x, fn(x)) for x in hid_x],
        "pool": pool,
        "check": check,
    }


# --- Graph Generators ---

def _gen_er_graph(rng: random.Random, n: int, p: float) -> tuple[int, tuple[tuple[int, int], ...]]:
    edges = []
    for u in range(n):
        for v in range(u + 1, n):
            if rng.random() < p:
                edges.append((u, v))
    return (n, tuple(edges))


def _gen_bipartite_graph(rng: random.Random, n: int, p: float, ensure_connected: bool = False) -> tuple[int, tuple[tuple[int, int], ...]]:
    left = list(range(n // 2))
    right = list(range(n // 2, n))
    edge_set: set[tuple[int, int]] = set()
    if ensure_connected and left and right:
        for idx, r in enumerate(right):
            u = left[idx % len(left)]
            edge_set.add((min(u, r), max(u, r)))
        for idx, u in enumerate(left):
            r = right[idx % len(right)]
            edge_set.add((min(u, r), max(u, r)))
    for u in left:
        for v in right:
            if rng.random() < p:
                edge_set.add((min(u, v), max(u, v)))
    return (n, tuple(sorted(edge_set)))


def _gen_connected_cyclic_graph(rng: random.Random, n: int, p: float) -> tuple[int, tuple[tuple[int, int], ...]]:
    edge_set: set[tuple[int, int]] = set()
    for v in range(1, n):
        u = rng.randrange(0, v)
        edge_set.add((u, v))
    for u in range(n):
        for v in range(u + 1, n):
            if rng.random() < p:
                edge_set.add((u, v))
    return (n, tuple(sorted(edge_set)))


def _gen_graph_with_isolated(rng: random.Random, n: int, n_iso: int, p: float) -> tuple[int, tuple[tuple[int, int], ...]]:
    active = max(2, n - n_iso)
    edge_set: set[tuple[int, int]] = set()
    for u in range(active):
        for v in range(u + 1, active):
            if rng.random() < p:
                edge_set.add((u, v))
    return (n, tuple(sorted(edge_set)))


def _strip_edge01_and_make_v0_even(g: tuple[int, tuple[tuple[int, int], ...]]) -> tuple[int, tuple[tuple[int, int], ...]]:
    """Apply non-causal nuisance invariant (edge (0,1) absent; deg(0) even if possible)."""
    n, edges = g
    es = set(edges)
    es.discard((0, 1))
    # Ensure v0 has even degree by adding/removing an edge to a vertex >= 2 if needed
    d0 = [v for u, v in es if u == 0]
    if len(d0) % 2 == 1 and n >= 4:
        # Remove one edge from 0 if it doesn't isolate 0, else leave
        if len(d0) >= 3:
            es.discard((0, d0[-1]))
    return (n, tuple(sorted(es)))


def _gen_graph_pool_and_check(rng: random.Random, regime: str, axis: str) -> tuple[list[Any], list[Any]]:
    """Realistic unlabelled graph pool (60 graphs): mostly typical graphs + ~8.3% rare boundary graphs."""
    pool: list[Any] = []
    if regime in ("SINGLETON_MASQUERADE", "AMBIGUOUS_MASQUERADE", "UNSOLVABLE_MASQUERADE"):
        if axis == "A":
            # 46 ordinary triangle-free bipartite graphs
            for _ in range(46):
                n = rng.randint(4, 14)
                pool.append(_gen_bipartite_graph(rng, n, rng.uniform(0.35, 0.75), ensure_connected=True))
            # 5 rare dense cyclic graphs with triangles (Axis A boundary: ~8.3% of pool!)
            for _ in range(5):
                n = rng.randint(6, 13)
                pool.append(_gen_er_graph(rng, n, rng.uniform(0.55, 0.80)))
            # 9 distractor boundary graphs (still triangle-free, but varying edge01 / isolated)
            for _ in range(9):
                n = rng.randint(5, 13)
                g = _gen_bipartite_graph(rng, n, rng.uniform(0.25, 0.6), ensure_connected=False)
                # Ensure edge (0,1) exists on distractors (0 is in left, 1 in left -> add (0, n//2) instead)
                es = set(g[1])
                es.add((0, 1))  # Wait: adding (0,1) on bipartite without common neighbor still has 0 triangles if 0,1 share no neighbor!
                if _g_triangles((n, tuple(sorted(es)))) == 0:
                    g = (n, tuple(sorted(es)))
                pool.append(g)
        else:
            # Shifted Axis B: 46 connected graphs (isolated == 0)
            for _ in range(46):
                n = rng.randint(4, 14)
                pool.append(_gen_connected_cyclic_graph(rng, n, rng.uniform(0.25, 0.55)))
            # 5 rare graphs with isolated vertices (Axis B boundary: ~8.3% of pool!)
            for _ in range(5):
                n = rng.randint(6, 14)
                pool.append(_gen_graph_with_isolated(rng, n, rng.randint(1, 3), 0.50))
            # 9 distractor connected graphs with edge (0,1)
            for _ in range(9):
                n = rng.randint(5, 13)
                g = _gen_connected_cyclic_graph(rng, n, rng.uniform(0.3, 0.6))
                es = set(g[1]); es.add((0, 1))
                pool.append((n, tuple(sorted(es))))
    else:
        for _ in range(44):
            n = rng.randint(4, 14)
            pool.append(_gen_er_graph(rng, n, rng.uniform(0.25, 0.70)))
        for _ in range(16):
            n = rng.randint(5, 14)
            pool.append(_gen_graph_with_isolated(rng, n, rng.randint(1, 3), 0.50))

    rng.shuffle(pool)
    check = (
        [_gen_er_graph(rng, rng.randint(4, 15), rng.uniform(0.25, 0.75)) for _ in range(24)]
        + [_gen_graph_with_isolated(rng, rng.randint(5, 15), rng.randint(1, 3), 0.5) for _ in range(12)]
    )
    return pool, check


def build_graph_task(
    regime: str,
    seed: int,
    axis: str = "A",
    novel_formulas: bool = False,
    add_nuisance_collapse: bool = False,
) -> dict[str, Any]:
    """Build a graph task with strict OOD hidden_eval (larger graphs n=10..18)."""
    rng = random.Random(f"decide2|graph|{regime}|{axis}|{int(novel_formulas)}|{int(add_nuisance_collapse)}|{seed}")
    pool, check = _gen_graph_pool_and_check(rng, regime, axis)
    hid_x = (
        [_gen_er_graph(rng, rng.randint(10, 18), rng.uniform(0.35, 0.70)) for _ in range(10)]
        + [_gen_graph_with_isolated(rng, rng.randint(10, 18), rng.randint(1, 4), 0.5) for _ in range(6)]
    )

    def _apply_nuisance(gs: list[Any]) -> list[Any]:
        if not add_nuisance_collapse:
            return gs
        return [_strip_edge01_and_make_v0_even(g) for g in gs]

    if regime in ("IDENTIFIED_IN_BASE", "AMBIGUOUS_IN_BASE"):
        r = rng.choice(("n_edges", "max_deg", "deg_sq_sum", "deg_range"))
        T = rng.choice((8, 10, 12))
        k = rng.choice((2, -2))
        name = f"ng:{T}:{k}:{r}"
        fn = _gr_ng(T, k, r)
        if regime == "AMBIGUOUS_IN_BASE":
            vis_x = [_gen_er_graph(rng, rng.randint(4, T - 1), rng.uniform(0.3, 0.65)) for _ in range(10)]
        else:
            vis_x = (
                [_gen_er_graph(rng, rng.randint(4, T - 1), rng.uniform(0.35, 0.75)) for _ in range(5)]
                + [_gen_er_graph(rng, rng.randint(T, T + 3), rng.uniform(0.35, 0.75)) for _ in range(5)]
                + [_gen_graph_with_isolated(rng, rng.randint(5, T + 2), rng.randint(1, 2), 0.5) for _ in range(2)]
            )
            # Ensure clean visible set covers non-trivial variation on edge01/triangles/isolated
            n0, e0 = vis_x[0]
            vis_x[0] = (n0, tuple(sorted(set(e0) | {(0, 1), (1, 2), (0, 2)})))
            n1, e1 = vis_x[1]
            vis_x[1] = (n1, tuple(sorted(set(e1) - {(0, 1)})))
        vis_x = _apply_nuisance(vis_x) if (add_nuisance_collapse and regime == "IDENTIFIED_IN_BASE") else vis_x
        hid_x = [_gen_er_graph(rng, rng.randint(T, T + 6), rng.uniform(0.3, 0.7)) for _ in range(16)]

    elif regime == "OUT_OF_BASE_INVENTABLE":
        if not novel_formulas:
            specs = [
                ("ginv:2*n_nodes*triangles", lambda g: 2 * g[0] * _g_triangles(g)),
                ("ginv:deg_sq_sum+3*triangles", lambda g: _g_deg_sq_sum(g) + 3 * _g_triangles(g)),
                ("ginv:n_edges*max_deg", lambda g: _g_n_edges(g) * _g_max_deg(g)),
                ("ginv:2*n_edges+5*isolated", lambda g: 2 * _g_n_edges(g) + 5 * _g_isolated(g)),
            ]
        else:
            specs = [
                ("ginv_novel:3*max_deg*triangles", lambda g: 3 * _g_max_deg(g) * _g_triangles(g)),
                ("ginv_novel:n_nodes*odd_deg", lambda g: g[0] * _g_odd_deg(g)),
                ("ginv_novel:deg_sq_sum+4*isolated", lambda g: _g_deg_sq_sum(g) + 4 * _g_isolated(g)),
                ("ginv_novel:2*n_edges+3*min_deg", lambda g: 2 * _g_n_edges(g) + 3 * _g_min_deg(g)),
            ]
        name, fn = specs[rng.randrange(len(specs))]
        vis_x = (
            [_gen_er_graph(rng, rng.randint(5, 13), rng.uniform(0.35, 0.75)) for _ in range(8)]
            + [_gen_graph_with_isolated(rng, rng.randint(6, 13), rng.randint(1, 3), 0.5) for _ in range(4)]
        )

    elif regime == "AMBIGUOUS_MASQUERADE":
        if axis == "A":
            specs = [
                ("gmasq_ambA:n_edges+3*triangles", lambda g: _g_n_edges(g) + 3 * _g_triangles(g)),
                ("gmasq_ambA:n_edges+2*n_nodes*triangles", lambda g: _g_n_edges(g) + 2 * g[0] * _g_triangles(g)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = [_gen_bipartite_graph(rng, rng.randint(4, 7), rng.uniform(0.4, 0.8), ensure_connected=True)
                     for _ in range(10)]
        else:
            specs = [
                ("gmasq_ambB:n_edges+4*isolated", lambda g: _g_n_edges(g) + 4 * _g_isolated(g)),
                ("gmasq_ambB:deg_sq_sum+3*isolated", lambda g: _g_deg_sq_sum(g) + 3 * _g_isolated(g)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = [_gen_connected_cyclic_graph(rng, rng.randint(4, 7), rng.uniform(0.3, 0.6))
                     for _ in range(10)]

    elif regime == "SINGLETON_MASQUERADE":
        if axis == "A":
            specs = [
                ("gmasq_singA:n_edges+3*triangles", lambda g: _g_n_edges(g) + 3 * _g_triangles(g)),
                ("gmasq_singA:deg_sq_sum+2*triangles", lambda g: _g_deg_sq_sum(g) + 2 * _g_triangles(g)),
                ("gmasq_singA:n_edges+2*max_deg*triangles", lambda g: _g_n_edges(g) + 2 * _g_max_deg(g) * _g_triangles(g)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = (
                [_gen_bipartite_graph(rng, rng.randint(4, 7), rng.uniform(0.4, 0.8), ensure_connected=True) for _ in range(6)]
                + [_gen_bipartite_graph(rng, rng.randint(12, 14), rng.uniform(0.35, 0.7), ensure_connected=True) for _ in range(6)]
            )
            vis_x = _apply_nuisance(vis_x)
        else:
            specs = [
                ("gmasq_singB:n_edges+4*isolated", lambda g: _g_n_edges(g) + 4 * _g_isolated(g)),
                ("gmasq_singB:deg_sq_sum+3*isolated", lambda g: _g_deg_sq_sum(g) + 3 * _g_isolated(g)),
                ("gmasq_singB:n_edges+2*n_nodes*isolated", lambda g: _g_n_edges(g) + 2 * g[0] * _g_isolated(g)),
            ]
            name, fn = specs[rng.randrange(len(specs))]
            vis_x = (
                [_gen_connected_cyclic_graph(rng, rng.randint(4, 7), rng.uniform(0.3, 0.65)) for _ in range(6)]
                + [_gen_connected_cyclic_graph(rng, rng.randint(12, 14), rng.uniform(0.25, 0.55)) for _ in range(6)]
            )
            vis_x = _apply_nuisance(vis_x)

    elif regime == "UNSOLVABLE_MASQUERADE":
        if axis == "A":
            name = "gunsolvA:n_edges+c4_t2mod3"
            fn = lambda g: _g_n_edges(g) + _g_has_4cycle_weighted(g)
            vis_x = (
                [_gen_bipartite_graph(rng, rng.randint(4, 7), rng.uniform(0.4, 0.8), ensure_connected=True) for _ in range(6)]
                + [_gen_bipartite_graph(rng, rng.randint(12, 14), rng.uniform(0.35, 0.7), ensure_connected=True) for _ in range(6)]
            )
            vis_x = _apply_nuisance(vis_x)
        else:
            name = "gunsolvB:n_edges+iso_cubed_mod"
            fn = lambda g: _g_n_edges(g) + ((_g_isolated(g) ** 3) * (1 + (_g_n_edges(g) % 3)) if _g_isolated(g) > 0 else 0)
            vis_x = (
                [_gen_connected_cyclic_graph(rng, rng.randint(4, 7), rng.uniform(0.3, 0.65)) for _ in range(6)]
                + [_gen_connected_cyclic_graph(rng, rng.randint(12, 14), rng.uniform(0.25, 0.55)) for _ in range(6)]
            )
            vis_x = _apply_nuisance(vis_x)
    else:
        raise ValueError(f"unknown regime {regime}")

    return {
        "domain": "graph",
        "regime": regime,
        "axis": axis,
        "name": name,
        "true_fn": fn,
        "visible": [(x, fn(x)) for x in vis_x],
        "hidden": [(x, fn(x)) for x in hid_x],
        "pool": pool,
        "check": check,
    }


def build_task(
    domain_name: str,
    regime: str,
    seed: int,
    axis: str = "A",
    novel_formulas: bool = False,
    add_nuisance_collapse: bool = False,
) -> dict[str, Any]:
    if domain_name == "sequence":
        return build_sequence_task(regime, seed, axis=axis, novel_formulas=novel_formulas,
                                   add_nuisance_collapse=add_nuisance_collapse)
    if domain_name == "graph":
        return build_graph_task(regime, seed, axis=axis, novel_formulas=novel_formulas,
                                add_nuisance_collapse=add_nuisance_collapse)
    raise ValueError(f"unknown domain {domain_name}")


# =============================================================================
# Real Residual-Guided Program Inventor (Domain-Agnostic, Honestly Charged)
# =============================================================================

def _verify_all(fn: Callable[[Any], int], obs: list[tuple[Any, int]], ledger: OpLedger) -> bool:
    for x, y in obs:
        ledger.verify_ops += 1
        if safe_call(fn, x) != y:
            return False
    return True


def _eval_atom_matrix(atoms: list[tuple[str, Callable[[Any], int]]],
                      xs: list[Any], ledger: OpLedger) -> list[list[int]]:
    mat: list[list[int]] = []
    for _name, fn in atoms:
        col = []
        for x in xs:
            ledger.invent_ops += 1
            v = safe_call(fn, x)
            col.append(0 if v is None else int(v))
        mat.append(col)
    return mat


def _search_residual_target(
    atoms: list[tuple[str, Callable[[Any], int]]],
    mat: list[list[int]],
    target: list[int],
    obs: list[tuple[Any, int]],
    anchor_name: str | None,
    anchor_fn: Callable[[Any], int] | None,
    ledger: OpLedger,
    seen_canonical: set[str],
    max_candidates: int = 8,
) -> list[tuple[str, Callable[[Any], int]]]:
    """Search exact integer single-atom multiples, quotient-residual depth-2 products (QRCF),
    and exact 2-term integer linear combinations fitting `target` on `obs`."""
    found: list[tuple[str, Callable[[Any], int]]] = []
    n_obs = len(obs)
    n_atoms = len(atoms)
    nz_idx = [k for k, y in enumerate(target) if y != 0]
    if not nz_idx:
        return found
    # Prefer indices from the END too (newly queried falsifying points sit at the end of obs!)
    probe_idx = list(dict.fromkeys(nz_idx[-2:] + nz_idx[:2]))

    def _wrap(expr_name: str, res_fn: Callable[[Any], int]) -> tuple[str, Callable[[Any], int]]:
        if anchor_fn is None:
            return expr_name, res_fn
        return f"{anchor_name}+{expr_name}", (lambda x, _a=anchor_fn, _r=res_fn: _a(x) + _r(x))

    def _try_add(canon: str, expr_name: str, res_fn: Callable[[Any], int]) -> None:
        if len(found) >= max_candidates:
            return
        full_canon = f"{anchor_name or ''}|{canon}"
        if full_canon in seen_canonical:
            return
        nm, full_fn = _wrap(expr_name, res_fn)
        if _verify_all(full_fn, obs, ledger):
            seen_canonical.add(full_canon)
            found.append((nm, full_fn))

    # 1. Exact scaled single atom: c * a_i(x) == target(x)  [O(n_atoms)]
    anchor_atom = anchor_name.split(":", 1)[1] if (anchor_name and ":" in anchor_name) else anchor_name
    for i in range(n_atoms):
        col = mat[i]
        p0 = probe_idx[0]
        v0 = col[p0]
        ledger.invent_ops += 1
        if v0 == 0 or target[p0] % v0 != 0:
            continue
        c = target[p0] // v0
        if c == 0 or abs(c) > 20:
            continue
        # Reject trivial self-cancellation anchor + (-1)*anchor == 0
        if anchor_atom is not None and atoms[i][0] == anchor_atom and c == -1:
            continue
        ok = True
        for k in probe_idx[1:]:
            ledger.invent_ops += 1
            if c * col[k] != target[k]:
                ok = False
                break
        if ok:
            aname, afn = atoms[i]
            expr = aname if c == 1 else f"{c}*{aname}"
            _try_add(f"1:{c}:{aname}", expr, lambda x, _c=c, _f=afn: _c * _f(x))

    # 2. Quotient-Residual Canonical Factorizer (QRCF): c * a_i(x) * a_j(x) == target(x)
    sig_table: dict[tuple[int, ...], list[int]] = {}
    for j in range(n_atoms):
        sig = tuple(mat[j][k] for k in probe_idx)
        ledger.invent_ops += 1
        sig_table.setdefault(sig, []).append(j)

    for i in range(n_atoms):
        col = mat[i]
        quot = []
        div_ok = True
        for k in probe_idx:
            ledger.invent_ops += 1
            v = col[k]
            if v == 0 or target[k] % v != 0:
                div_ok = False
                break
            quot.append(target[k] // v)
        if not div_ok:
            continue
        for c in (1, 2, 3, 4, -1, -2, -3, -4):
            ledger.invent_ops += 1
            if any(q % c != 0 for q in quot):
                continue
            q_scaled = tuple(q // c for q in quot)
            matches = sig_table.get(q_scaled)
            if not matches:
                continue
            for j in matches:
                if len(found) >= max_candidates:
                    break
                pair_key = tuple(sorted((atoms[i][0], atoms[j][0])))
                canon = f"2:{c}:{pair_key[0]}*{pair_key[1]}"
                if f"{anchor_name or ''}|{canon}" in seen_canonical:
                    continue
                fi, fj = atoms[i][1], atoms[j][1]
                expr = f"{pair_key[0]}*{pair_key[1]}" if c == 1 else f"{c}*{pair_key[0]}*{pair_key[1]}"
                _try_add(canon, expr, lambda x, _c=c, _fi=fi, _fj=fj: _c * _fi(x) * _fj(x))

    # 3. Exact 2-term integer linear combination: c1 * a_i(x) + c2 * a_j(x) == target(x)
    # Find an independent example pair (k1, k2) per atom pair (fixes zero-column det==0 bug!)
    if anchor_fn is None and len(found) < max_candidates and n_obs >= 2:
        # Candidate index pool: first 2, middle, last 2
        idx_pool = list(dict.fromkeys([0, n_obs // 2, n_obs - 1, min(1, n_obs - 1), max(0, n_obs - 2)]))
        for i in range(n_atoms):
            for j in range(i + 1, n_atoms):
                # Locate first pair (k1, k2) in idx_pool with non-zero determinant
                solved_pair = None
                for a_pos in range(len(idx_pool)):
                    k1 = idx_pool[a_pos]
                    a1, b1 = mat[i][k1], mat[j][k1]
                    for b_pos in range(a_pos + 1, len(idx_pool)):
                        k2 = idx_pool[b_pos]
                        a2, b2 = mat[i][k2], mat[j][k2]
                        det = a1 * b2 - a2 * b1
                        ledger.invent_ops += 1
                        if det != 0:
                            solved_pair = (k1, k2, a1, b1, a2, b2, det)
                            break
                    if solved_pair is not None:
                        break
                if solved_pair is None:
                    continue
                k1, k2, a1, b1, a2, b2, det = solved_pair
                y1, y2 = target[k1], target[k2]
                num1 = y1 * b2 - y2 * b1
                num2 = a1 * y2 - a2 * y1
                if num1 % det != 0 or num2 % det != 0:
                    continue
                c1, c2 = num1 // det, num2 // det
                if c1 == 0 or c2 == 0 or abs(c1) > 12 or abs(c2) > 12:
                    continue
                ni, fi = atoms[i]
                nj, fj = atoms[j]
                canon = f"lin:{c1}*{ni}+{c2}*{nj}"
                _try_add(canon, f"{c1}*{ni}+{c2}*{nj}",
                         lambda x, _c1=c1, _fi=fi, _c2=c2, _fj=fj: _c1 * _fi(x) + _c2 * _fj(x))
                if len(found) >= max_candidates:
                    break
            if len(found) >= max_candidates:
                break

    return found


def invent_programs(
    domain: DomainSpec,
    obs: list[tuple[Any, int]],
    ledger: OpLedger,
    falsified_anchors: list[tuple[str, Callable[[Any], int]]] | None = None,
    inherited_library: list[tuple[str, Callable[[Any], int]]] | None = None,
) -> list[tuple[str, Callable[[Any], int]]]:
    """Real residual-guided program inventor.

    1. First checks any inherited verified primitives (fast-path reuse, honestly charged).
    2. For each falsified base anchor h* (if any), searches additive residuals y - h*(x)
       using exact single-atom scaling and QRCF depth-2 products.
    3. Also searches from-scratch single multiples, QRCF products, and exact 2-term linear
       combinations over the domain's elementary atoms.
    """
    candidates: list[tuple[str, Callable[[Any], int]]] = []
    seen: set[str] = set()

    if inherited_library:
        for nm, fn in inherited_library:
            if _verify_all(fn, obs, ledger):
                seen.add(f"lib|{nm}")
                candidates.append((nm, fn))
        if candidates:
            return candidates

    xs = [x for x, _ in obs]
    ys = [int(y) for _, y in obs]
    mat = _eval_atom_matrix(domain.atoms, xs, ledger)

    # Anchor-guided additive residual search (deduplicated by identity-reducer anchor)
    if falsified_anchors:
        for anm, afn in falsified_anchors[:2]:
            res_y = []
            for x, y in obs:
                ledger.invent_ops += 1
                av = safe_call(afn, x)
                res_y.append(int(y) - (0 if av is None else int(av)))
            candidates.extend(_search_residual_target(
                domain.atoms, mat, res_y, obs, anm, afn, ledger, seen, max_candidates=6 - len(candidates)
            ))
            if len(candidates) >= 6:
                break

    # From-scratch QRCF + linear residual search
    if len(candidates) < 6:
        candidates.extend(_search_residual_target(
            domain.atoms, mat, ys, obs, None, None, ledger, seen, max_candidates=6 - len(candidates)
        ))

    return candidates


# =============================================================================
# Version-Space & Popperian Out-of-Support Falsification Primitives
# =============================================================================

def fit_space(space: list[tuple[str, Callable[[Any], int]]],
              obs: list[tuple[Any, int]], ledger: OpLedger) -> list[int]:
    members = []
    for i, (_nm, fn) in enumerate(space):
        ok = True
        for x, y in obs:
            ledger.base_eval_ops += 1
            if safe_call(fn, x) != y:
                ok = False
                break
        if ok:
            members.append(i)
    return members


def behavior_signatures(space: list[tuple[str, Callable[[Any], int]]],
                        members: list[int], check: list[Any],
                        ledger: OpLedger) -> dict[int, tuple[Any, ...]]:
    sigs: dict[int, tuple[Any, ...]] = {}
    for m in members:
        fn = space[m][1]
        s = []
        for x in check:
            ledger.query_select_ops += 1
            s.append(safe_call(fn, x))
        sigs[m] = tuple(s)
    return sigs


def n_behavior_classes(sigs: dict[int, tuple[Any, ...]], members: list[int]) -> int:
    return len({sigs[m] for m in members})


def choose_elim_query(
    space: list[tuple[str, Callable[[Any], int]]],
    members: list[int],
    sigs: dict[int, tuple[Any, ...]],
    pool: list[Any],
    used: set[int],
    ledger: OpLedger,
) -> int | None:
    best_j = None
    best_key = None
    n = len(members)
    if n <= 1:
        return None
    for j, x in enumerate(pool):
        if j in used:
            continue
        groups: dict[Any, list[int]] = {}
        for m in members:
            ledger.query_select_ops += 1
            groups.setdefault(safe_call(space[m][1], x), []).append(m)
        parts = list(groups.values())
        sing_prob = sum((len(p) / n) * (1.0 if len({sigs[m] for m in p}) == 1 else 0.0) for p in parts)
        rem_ent = sum((len(p) / n) * math.log2(max(1, len({sigs[m] for m in p}))) for p in parts)
        key = (sing_prob, -rem_ent, len(parts))
        if best_key is None or key > best_key:
            best_j, best_key = j, key
    return best_j


def calibrated_budget(c0: int, max_budget: int = 6) -> int:
    """BUDGET-2 safe log-margin rule: ceil(log2 C0) + 1 capped at max_budget."""
    if c0 <= 1:
        return 0
    return min(max_budget, math.ceil(math.log2(c0)) + 1)


def compute_support_violations(
    domain: DomainSpec,
    vis_xs: list[Any],
    pool: list[Any],
    weights: list[float],
    ledger: OpLedger,
) -> tuple[list[float], list[list[float]], list[bool]]:
    """Unsupervised Popperian support-envelope divergence between vis_xs and unlabelled pool.

    Strict collapsed-invariant trigger (v_span == 0 while p_span > 0) eliminates false-alarm
    noise on clean full-support tasks while sharply isolating genuine support degeneracies
    (e.g., gt3_count == 0, neg_count == 0, triangles == 0, isolated == 0, abs_sum == 0).
    """
    n_desc = len(domain.descriptors)
    n_pool = len(pool)
    per_desc = [[0.0] * n_desc for _ in range(n_pool)]
    desc_collapsed = [False] * n_desc

    for d_idx, (_dname, dfn) in enumerate(domain.descriptors):
        vis_vals = []
        for x in vis_xs:
            ledger.descriptor_ops += 1
            v = safe_call(dfn, x)
            vis_vals.append(0 if v is None else int(v))
        pool_vals = []
        for x in pool:
            ledger.descriptor_ops += 1
            v = safe_call(dfn, x)
            pool_vals.append(0 if v is None else int(v))

        v_lo, v_hi = min(vis_vals), max(vis_vals)
        p_lo, p_hi = min(pool_vals), max(pool_vals)
        v_span = v_hi - v_lo
        p_span = p_hi - p_lo
        if p_span <= 0:
            continue

        # Collapsed invariant: descriptor was strictly constant on ALL visible inputs yet varies in pool!
        if v_span == 0:
            desc_collapsed[d_idx] = True
            for j, pv in enumerate(pool_vals):
                if pv != v_lo:
                    per_desc[j][d_idx] = 1.0 + abs(pv - v_lo) / max(1.0, float(p_span))
        # Extreme truncation: visible spans < 35% of pool span (e.g., max_val clipped to [-3,3] vs [-9,9])
        elif (v_span / p_span) < 0.35:
            for j, pv in enumerate(pool_vals):
                if pv < v_lo:
                    per_desc[j][d_idx] = 0.5 * (v_lo - pv) / max(1.0, float(p_span))
                elif pv > v_hi:
                    per_desc[j][d_idx] = 0.5 * (pv - v_hi) / max(1.0, float(p_span))

    scores = [
        sum(weights[d] * per_desc[j][d] for d in range(n_desc))
        for j in range(n_pool)
    ]
    return scores, per_desc, desc_collapsed


# =============================================================================
# Adaptive Meta-State (2nd-Order Falsification Policy + Selective Library)
# =============================================================================

@dataclass
class AdaptiveEpistemicState:
    n_desc: int
    alpha: list[float] = field(default_factory=list)
    beta: list[float] = field(default_factory=list)
    explore_floor: float = 0.20
    library: list[dict[str, Any]] = field(default_factory=list)
    max_lib: int = 12
    ttl_gens: int = 2
    current_gen: int = 0

    def __post_init__(self) -> None:
        if not self.alpha:
            self.alpha = [1.0] * self.n_desc
        if not self.beta:
            self.beta = [1.0] * self.n_desc

    def weights(self) -> list[float]:
        """Beta-Binomial posterior falsification yield with exploration floor."""
        raw = [a / (a + b) for a, b in zip(self.alpha, self.beta)]
        return [max(self.explore_floor, 2.0 * r) for r in raw]

    def record_probe_outcome(self, violated_descs: list[int], falsified: bool) -> None:
        if not violated_descs:
            return
        step = 1.0 / max(1, len(violated_descs))
        for d in violated_descs:
            if falsified:
                self.alpha[d] += 2.5 * step
            else:
                self.beta[d] += 1.5 * step

    def promote_primitive(self, name: str, fn: Callable[[Any], int]) -> None:
        for entry in self.library:
            if entry["name"] == name:
                entry["uses"] += 1
                entry["last_gen"] = self.current_gen
                return
        self.library.append({
            "name": name, "fn": fn, "uses": 1,
            "created_gen": self.current_gen, "last_gen": self.current_gen,
        })
        if len(self.library) > self.max_lib:
            self.library.sort(key=lambda e: (e["last_gen"], e["uses"]), reverse=True)
            self.library = self.library[:self.max_lib]

    def advance_generation(self) -> int:
        self.current_gen += 1
        before = len(self.library)
        self.library = [
            e for e in self.library
            if (self.current_gen - e["last_gen"]) <= self.ttl_gens
        ]
        return before - len(self.library)

    def active_library(self) -> list[tuple[str, Callable[[Any], int]]]:
        return [(e["name"], e["fn"]) for e in self.library]


# =============================================================================
# Unified Controller Execution Across All Experimental Arms
# =============================================================================

def _post_invention_resolve(
    domain: DomainSpec,
    inv_cands: list[tuple[str, Callable[[Any], int]]],
    obs: list[tuple[Any, int]],
    pool: list[Any],
    check: list[Any],
    used: set[int],
    oracle: Callable[[Any], int],
    ledger: OpLedger,
    weights: list[float] | None = None,
    enable_popperian_verify: bool = False,
    falsified_anchors: list[tuple[str, Callable[[Any], int]]] | None = None,
    inherited_library: list[tuple[str, Callable[[Any], int]]] | None = None,
    max_extra_queries: int = 3,
) -> tuple[str | None, Callable[[Any], int] | None, bool]:
    """Resolve invented candidates via version-space elimination, plus optional Popperian
    severe-testing of newly invented hypotheses (prevents 1-point coincidental overfitting
    and catches zero-output degenerate collapses)."""

    def _elim(cands: list[tuple[str, Callable[[Any], int]]]) -> tuple[str | None, Callable[[Any], int] | None, bool]:
        if not cands:
            return None, None, True
        members = list(range(len(cands)))
        sigs = behavior_signatures(cands, members, check, ledger)
        q = 0
        while q < max_extra_queries and members and n_behavior_classes(sigs, members) > 1:
            j = choose_elim_query(cands, members, sigs, pool, used, ledger)
            if j is None:
                break
            used.add(j)
            y = oracle(pool[j])
            ledger.oracle_queries += 1
            ledger.post_inv_queries += 1
            obs.append((pool[j], y))
            new_m = []
            for m in members:
                ledger.verify_ops += 1
                if safe_call(cands[m][1], pool[j]) == y:
                    new_m.append(m)
            members = new_m
            q += 1
        if not members:
            return None, None, True
        if n_behavior_classes(sigs, members) == 1:
            members.sort(key=lambda m: len(cands[m][0]))
            nm, fn = cands[members[0]]
            return nm, fn, False
        return None, None, True

    # If inventor found nothing (e.g. all obs had y == 0 on degenerate data!) and Popperian
    # verify is enabled, acquire 1 out-of-support probe to break the degeneracy, then re-invent!
    if not inv_cands and enable_popperian_verify:
        w = weights if weights is not None else [1.0] * len(domain.descriptors)
        scores, _, _ = compute_support_violations(domain, [x for x, _ in obs], pool, w, ledger)
        avail = [(scores[j], j) for j in range(len(pool)) if j not in used and scores[j] >= 0.85]
        if avail:
            avail.sort(reverse=True)
            j_star = avail[0][1]
            used.add(j_star)
            y_star = oracle(pool[j_star])
            ledger.oracle_queries += 1
            ledger.stress_queries += 1
            obs.append((pool[j_star], y_star))
            inv_cands = invent_programs(
                domain, obs, ledger, falsified_anchors=falsified_anchors,
                inherited_library=inherited_library,
            )

    nm, fn, abst = _elim(inv_cands)
    if abst or fn is None or not enable_popperian_verify:
        return nm, fn, abst

    # Popperian severe-test of the newly invented hypothesis (1 independent out-of-support probe)
    # Guards against 1-point coincidental overfitting on UNSOLVABLE_MASQUERADE or degenerate obs!
    if ledger.stress_queries > 0 or ledger.elim_queries > 0:
        w = weights if weights is not None else [1.0] * len(domain.descriptors)
        # Score pool items relative to original visible prefix (first 10) to pick a fresh severe probe
        vis_prefix = [x for x, _ in obs[:min(10, len(obs))]]
        scores, _, _ = compute_support_violations(domain, vis_prefix, pool, w, ledger)
        avail = [(scores[j], j) for j in range(len(pool)) if j not in used and scores[j] >= 0.85]
        if avail:
            avail.sort(reverse=True)
            j_ver = avail[0][1]
            used.add(j_ver)
            y_ver = oracle(pool[j_ver])
            ledger.oracle_queries += 1
            ledger.post_inv_queries += 1
            obs.append((pool[j_ver], y_ver))
            ledger.verify_ops += 1
            if safe_call(fn, pool[j_ver]) != y_ver:
                # Newly invented hypothesis was falsified! One re-invention attempt on enriched obs
                inv_cands2 = invent_programs(
                    domain, obs, ledger, falsified_anchors=falsified_anchors,
                    inherited_library=inherited_library,
                )
                return _elim(inv_cands2)
    return nm, fn, abst


def _extract_id_anchors(space: list[tuple[str, Callable[[Any], int]]],
                        members: list[int]) -> list[tuple[str, Callable[[Any], int]]]:
    """Return identity base reducers present in `members` (shortest first) as residual anchors."""
    anchors = [space[m] for m in members if space[m][0].startswith("id:")]
    if not anchors and members:
        anchors = [space[members[0]]]
    anchors.sort(key=lambda p: len(p[0]))
    return anchors[:2]


def run_arm_on_task(
    arm: str,
    domain: DomainSpec,
    task_stripped: dict[str, Any],
    oracle: Callable[[Any], int],
    seed: int,
    adaptive_state: AdaptiveEpistemicState | None = None,
    use_library: bool = False,
    k_stress: int = 2,
    update_adaptive: bool = True,
) -> dict[str, Any]:
    """Run one arm on a strictly stripped task (NO access to hidden_eval!)."""
    rng = random.Random(f"arm|{arm}|{domain.name}|{seed}")
    ledger = OpLedger()
    obs = list(task_stripped["visible"])
    pool = task_stripped["pool"]
    check = task_stripped["check"]
    used: set[int] = set()
    space = domain.base_space

    inv_lib = (adaptive_state.active_library()
               if (adaptive_state is not None and use_library) else None)

    def _finish(prog_name: str | None, prog_fn: Callable[[Any], int] | None,
                abstained: bool, falsified: bool, invented_used: bool) -> dict[str, Any]:
        return {
            "program_name": prog_name,
            "program_fn": prog_fn,
            "abstained": bool(abstained),
            "falsified": bool(falsified),
            "invented_used": bool(invented_used),
            "ledger": ledger.as_dict(),
        }

    # --- Special arm: ALWAYS_INVENT (no Popperian falsification) ---
    if arm == "ALWAYS_INVENT":
        members = fit_space(space, obs, ledger)
        inv_cands = invent_programs(domain, obs, ledger, falsified_anchors=None, inherited_library=inv_lib)
        combined = [space[m] for m in members] + inv_cands
        if not combined:
            return _finish(None, None, True, False, True)
        c_members = list(range(len(combined)))
        sigs = behavior_signatures(combined, c_members, check, ledger)
        budget = min(6, max(4, calibrated_budget(n_behavior_classes(sigs, c_members), 6)))
        q = 0
        while q < budget and c_members and n_behavior_classes(sigs, c_members) > 1:
            j = choose_elim_query(combined, c_members, sigs, pool, used, ledger)
            if j is None:
                break
            used.add(j)
            y = oracle(pool[j])
            ledger.oracle_queries += 1
            ledger.elim_queries += 1
            obs.append((pool[j], y))
            new_m = []
            for m in c_members:
                ledger.verify_ops += 1
                if safe_call(combined[m][1], pool[j]) == y:
                    new_m.append(m)
            c_members = new_m
            q += 1
        if c_members and n_behavior_classes(sigs, c_members) == 1:
            c_members.sort(key=lambda m: len(combined[m][0]))
            nm, fn = combined[c_members[0]]
            return _finish(nm, fn, False, False, True)
        return _finish(None, None, True, False, True)

    # --- Standard Flow: Fit Base Space First ---
    members = fit_space(space, obs, ledger)
    falsified = False
    falsified_anchors: list[tuple[str, Callable[[Any], int]]] = []

    is_aferc = arm in ("AFERC_POPPERIAN", "AFERC_ADAPTIVE")
    cur_weights = (adaptive_state.weights() if (arm == "AFERC_ADAPTIVE" and adaptive_state is not None)
                   else [1.0] * len(domain.descriptors))

    if not members:
        if arm == "QUERY_ONLY":
            return _finish(None, None, True, False, False)
        inv_cands = invent_programs(domain, obs, ledger, falsified_anchors=None, inherited_library=inv_lib)
        nm, fn, abst = _post_invention_resolve(
            domain, inv_cands, obs, pool, check, used, oracle, ledger,
            weights=cur_weights, enable_popperian_verify=is_aferc,
            falsified_anchors=None, inherited_library=inv_lib,
        )
        if not abst and nm and fn and adaptive_state is not None and use_library and update_adaptive:
            adaptive_state.promote_primitive(nm, fn)
        return _finish(nm, fn, abst, False, True)

    sigs = behavior_signatures(space, members, check, ledger)
    c0 = n_behavior_classes(sigs, members)

    if arm == "COMPUTE_MATCHED_DECIDE1":
        elim_budget = 8
    elif arm in ("AFERC_POPPERIAN", "AFERC_ADAPTIVE", "RANDOM_PROBE_FALSIFY"):
        elim_budget = calibrated_budget(c0, max_budget=6)
    else:
        elim_budget = 4

    q = 0
    while q < elim_budget and members and n_behavior_classes(sigs, members) > 1:
        prev_anchors = _extract_id_anchors(space, members)
        j = choose_elim_query(space, members, sigs, pool, used, ledger)
        if j is None:
            break
        used.add(j)
        y = oracle(pool[j])
        ledger.oracle_queries += 1
        ledger.elim_queries += 1
        obs.append((pool[j], y))
        new_m = []
        for m in members:
            ledger.verify_ops += 1
            if safe_call(space[m][1], pool[j]) == y:
                new_m.append(m)
        members = new_m
        q += 1

        if not members:
            if arm == "QUERY_ONLY":
                return _finish(None, None, True, True, False)
            inv_cands = invent_programs(domain, obs, ledger, falsified_anchors=prev_anchors, inherited_library=inv_lib)
            nm, fn, abst = _post_invention_resolve(
                domain, inv_cands, obs, pool, check, used, oracle, ledger,
                weights=cur_weights, enable_popperian_verify=is_aferc,
                falsified_anchors=prev_anchors, inherited_library=inv_lib,
            )
            if not abst and nm and fn and adaptive_state is not None and use_library and update_adaptive:
                adaptive_state.promote_primitive(nm, fn)
            return _finish(nm, fn, abst, True, True)

    # Check if STILL ambiguous after elimination budget
    if n_behavior_classes(sigs, members) > 1:
        if arm in ("AFERC_POPPERIAN", "AFERC_ADAPTIVE"):
            prev_anchors = _extract_id_anchors(space, members)
            weights = (adaptive_state.weights() if (arm == "AFERC_ADAPTIVE" and adaptive_state is not None)
                       else [1.0] * len(domain.descriptors))
            scores, per_desc, _ = compute_support_violations(
                domain, [x for x, _ in obs], pool, weights, ledger
            )
            avail = [(scores[j], j) for j in range(len(pool)) if j not in used and scores[j] >= 0.85]
            if avail:
                avail.sort(reverse=True)
                j_star = avail[0][1]
                used.add(j_star)
                y_star = oracle(pool[j_star])
                ledger.oracle_queries += 1
                ledger.stress_queries += 1
                obs.append((pool[j_star], y_star))
                new_m = []
                for m in members:
                    ledger.verify_ops += 1
                    if safe_call(space[m][1], pool[j_star]) == y_star:
                        new_m.append(m)
                viol_d = [d for d, v in enumerate(per_desc[j_star]) if v > 0.0]
                if not new_m:
                    if arm == "AFERC_ADAPTIVE" and adaptive_state is not None and update_adaptive:
                        adaptive_state.record_probe_outcome(viol_d, True)
                    inv_cands = invent_programs(domain, obs, ledger, falsified_anchors=prev_anchors, inherited_library=inv_lib)
                    nm, fn, abst = _post_invention_resolve(
                        domain, inv_cands, obs, pool, check, used, oracle, ledger,
                        weights=cur_weights, enable_popperian_verify=is_aferc,
                        falsified_anchors=prev_anchors, inherited_library=inv_lib,
                    )
                    if not abst and nm and fn and adaptive_state is not None and use_library and update_adaptive:
                        adaptive_state.promote_primitive(nm, fn)
                    return _finish(nm, fn, abst, True, True)
                members = new_m
                if arm == "AFERC_ADAPTIVE" and adaptive_state is not None and update_adaptive:
                    adaptive_state.record_probe_outcome(viol_d, False)
        if not members or n_behavior_classes(sigs, members) > 1:
            return _finish(None, None, True, False, False)

    # --- Base Singleton (n_classes == 1): Candidate Hypothesis h* ---
    members.sort(key=lambda m: len(space[m][0]))
    h_name, h_fn = space[members[0]]

    if arm in ("QUERY_ONLY", "DECIDE1_EMPTINESS"):
        return _finish(h_name, h_fn, False, False, False)

    # Compute-matched DECIDE-1: unconditionally spends k_stress random verification probes
    if arm == "COMPUTE_MATCHED_DECIDE1":
        avail_j = [j for j in range(len(pool)) if j not in used]
        rng.shuffle(avail_j)
        for j_r in avail_j[:k_stress]:
            used.add(j_r)
            y_r = oracle(pool[j_r])
            ledger.oracle_queries += 1
            ledger.stress_queries += 1
            obs.append((pool[j_r], y_r))
            ledger.verify_ops += 1
            if safe_call(h_fn, pool[j_r]) != y_r:
                falsified = True
                falsified_anchors = [(h_name, h_fn)]
                break
        if falsified:
            inv_cands = invent_programs(domain, obs, ledger, falsified_anchors=falsified_anchors, inherited_library=inv_lib)
            nm, fn, abst = _post_invention_resolve(
                domain, inv_cands, obs, pool, check, used, oracle, ledger,
                weights=cur_weights, enable_popperian_verify=False,
                falsified_anchors=falsified_anchors, inherited_library=inv_lib,
            )
            return _finish(nm, fn, abst, True, True)
        return _finish(h_name, h_fn, False, False, False)

    # --- Popperian Out-of-Support Falsification (OOS-FALSIFY) & Random-Probe Control ---
    weights = (adaptive_state.weights() if (arm == "AFERC_ADAPTIVE" and adaptive_state is not None)
               else [1.0] * len(domain.descriptors))
    scores, per_desc, desc_collapsed = compute_support_violations(
        domain, [x for x, _ in obs], pool, weights, ledger
    )
    # Trigger only when weighted violation exceeds threshold (prevents false alarms when weights decay!)
    trigger_thresh = 0.85
    max_score = max((scores[j] for j in range(len(pool)) if j not in used), default=0.0)

    if max_score >= trigger_thresh:
        tested_descs: set[int] = set()
        for _step in range(k_stress):
            if arm == "RANDOM_PROBE_FALSIFY":
                avail_j = [j for j in range(len(pool)) if j not in used]
                if not avail_j:
                    break
                j_pick = rng.choice(avail_j)
            else:
                best_j, best_s = None, -1.0
                for j in range(len(pool)):
                    if j in used:
                        continue
                    s_div = sum(
                        weights[d] * per_desc[j][d] * (0.15 if d in tested_descs else 1.0)
                        for d in range(len(domain.descriptors))
                    )
                    if s_div > best_s:
                        best_s, best_j = s_div, j
                if best_j is None or best_s < 0.35:
                    break
                j_pick = best_j

            used.add(j_pick)
            y_pick = oracle(pool[j_pick])
            ledger.oracle_queries += 1
            ledger.stress_queries += 1
            obs.append((pool[j_pick], y_pick))
            viol_d = [d for d, v in enumerate(per_desc[j_pick]) if v > 0.0]
            tested_descs.update(viol_d)

            ledger.verify_ops += 1
            if safe_call(h_fn, pool[j_pick]) != y_pick:
                falsified = True
                falsified_anchors = [(h_name, h_fn)]
                if arm == "AFERC_ADAPTIVE" and adaptive_state is not None and update_adaptive:
                    adaptive_state.record_probe_outcome(viol_d, True)
                break
            else:
                if arm == "AFERC_ADAPTIVE" and adaptive_state is not None and update_adaptive:
                    adaptive_state.record_probe_outcome(viol_d, False)

    if falsified:
        inv_cands = invent_programs(
            domain, obs, ledger, falsified_anchors=falsified_anchors, inherited_library=inv_lib
        )
        nm, fn, abst = _post_invention_resolve(
            domain, inv_cands, obs, pool, check, used, oracle, ledger,
            weights=cur_weights, enable_popperian_verify=is_aferc,
            falsified_anchors=falsified_anchors, inherited_library=inv_lib,
        )
        if not abst and nm and fn and adaptive_state is not None and use_library and update_adaptive:
            adaptive_state.promote_primitive(nm, fn)
        return _finish(nm, fn, abst, True, True)

    return _finish(h_name, h_fn, False, False, False)


# =============================================================================
# Independent Blinded Scoring Harness (Arms NEVER see hidden_eval!)
# =============================================================================

def evaluate_arm(
    arm: str,
    domain: DomainSpec,
    full_task: dict[str, Any],
    seed: int,
    adaptive_state: AdaptiveEpistemicState | None = None,
    use_library: bool = False,
    k_stress: int = 2,
    update_adaptive: bool = True,
) -> dict[str, Any]:
    stripped = {
        "visible": list(full_task["visible"]),
        "pool": list(full_task["pool"]),
        "check": list(full_task["check"]),
    }
    oracle_calls = [0]

    def oracle(x: Any) -> int:
        oracle_calls[0] += 1
        return full_task["true_fn"](x)

    out = run_arm_on_task(
        arm, domain, stripped, oracle, seed,
        adaptive_state=adaptive_state, use_library=use_library,
        k_stress=k_stress, update_adaptive=update_adaptive,
    )
    assert oracle_calls[0] == out["ledger"]["oracle_queries"], (
        f"oracle accounting mismatch: {oracle_calls[0]} vs {out['ledger']['oracle_queries']}"
    )

    abstained = out["abstained"]
    fn = out["program_fn"]
    if abstained or fn is None:
        solved = False
        wrong_accept = False
    else:
        hid_ok = all(safe_call(fn, x) == y for x, y in full_task["hidden"])
        solved = bool(hid_ok)
        wrong_accept = not bool(hid_ok)

    return {
        "arm": arm,
        "domain": full_task["domain"],
        "regime": full_task["regime"],
        "axis": full_task["axis"],
        "task_name": full_task["name"],
        "seed": seed,
        "solved": solved,
        "abstained": abstained,
        "wrong_accept": wrong_accept,
        "falsified": out["falsified"],
        "invented_used": out["invented_used"],
        "program_name": out["program_name"],
        **out["ledger"],
    }


def _dev_pilot() -> None:
    """Non-sealed dev pilot on separate dev seeds (41001..41006)."""
    dev_seeds = (41001, 41002, 41003, 41004, 41005, 41006)
    arms = (
        "QUERY_ONLY",
        "DECIDE1_EMPTINESS",
        "COMPUTE_MATCHED_DECIDE1",
        "ALWAYS_INVENT",
        "RANDOM_PROBE_FALSIFY",
        "AFERC_POPPERIAN",
    )
    print("=== PART A DEV PILOT (non-sealed, 6 dev seeds x 2 domains x 6 regimes) ===")
    for dname in ("sequence", "graph"):
        dom = DOMAINS[dname]
        s_counts = []
        for s in dev_seeds:
            t = build_task(dname, "SINGLETON_MASQUERADE", s, axis="A")
            led = OpLedger()
            s_counts.append(len(fit_space(dom.base_space, t["visible"], led)))
        print(f"\n[{dname.upper()}] SINGLETON_MASQUERADE base consistent counts: {s_counts}")

        rows = []
        for reg in REGIMES:
            for s in dev_seeds:
                t = build_task(dname, reg, s, axis="A")
                for arm in arms:
                    rows.append(evaluate_arm(arm, dom, t, s))

        for reg in REGIMES:
            print(f"  {reg:23s} | " + " | ".join(
                f"{a[:9]}:{sum(r['solved'] for r in rows if r['regime']==reg and r['arm']==a)/len(dev_seeds):.2f}"
                f"(wa={sum(r['wrong_accept'] for r in rows if r['regime']==reg and r['arm']==a)},q={sum(r['oracle_queries'] for r in rows if r['regime']==reg and r['arm']==a)/len(dev_seeds):.1f})"
                for a in arms
            ))

    print("\n=== PART B DEV PILOT (4-Gen Adaptive Lineage + Cold-Start Meta-Policy, k_stress=1) ===")
    for dname in ("sequence", "graph"):
        dom = DOMAINS[dname]
        ad_state = AdaptiveEpistemicState(len(dom.descriptors))
        # Cold-start Gen-0 policy eval (empty library, no updates)
        cs_tasks = [build_task(dname, REGIMES[k % len(REGIMES)], 49000 + k, axis="A", add_nuisance_collapse=True)
                    for k in range(18)]
        cs_g0 = [evaluate_arm("AFERC_ADAPTIVE", dom, t, 49000 + k, adaptive_state=AdaptiveEpistemicState(len(dom.descriptors)),
                              use_library=False, k_stress=1, update_adaptive=False)
                 for k, t in enumerate(cs_tasks)]

        for gen in range(4):
            axis = "B" if gen == 3 else "A"
            novel = (gen == 3)
            g_static, g_adapt = [], []
            for k in range(18):
                reg = REGIMES[k % len(REGIMES)]
                s = 42000 + gen * 100 + k
                t = build_task(dname, reg, s, axis=axis, novel_formulas=novel, add_nuisance_collapse=True)
                g_static.append(evaluate_arm("AFERC_POPPERIAN", dom, t, s, k_stress=1))
                g_adapt.append(evaluate_arm("AFERC_ADAPTIVE", dom, t, s, adaptive_state=ad_state,
                                            use_library=True, k_stress=1, update_adaptive=True))
            if gen == 2:
                # Cold-start Gen-2 policy eval (EMPTY library, frozen W_2!)
                cs_g2 = [evaluate_arm("AFERC_ADAPTIVE", dom, t, 49000 + k, adaptive_state=ad_state,
                                      use_library=False, k_stress=1, update_adaptive=False)
                         for k, t in enumerate(cs_tasks)]
            ad_state.advance_generation()
            def _sum(rs):
                solv = [r for r in rs if r["regime"] != "UNSOLVABLE_MASQUERADE"]
                clean = [r for r in rs if r["regime"] == "IDENTIFIED_IN_BASE"]
                sing = [r for r in rs if r["regime"] == "SINGLETON_MASQUERADE"]
                return (
                    f"solv={sum(r['solved'] for r in solv)/len(solv):.2f} "
                    f"sing={sum(r['solved'] for r in sing)/len(sing):.2f} "
                    f"wa={sum(r['wrong_accept'] for r in rs)}/{len(rs)} "
                    f"clnQ={sum(r['stress_queries'] for r in clean)/len(clean):.2f} "
                    f"ops={sum(r['total_ops'] for r in rs)/len(rs):.0f}"
                )
            print(f"  [{dname}] G{gen}(ax={axis}) STATIC: {_sum(g_static)} | ADAPT: {_sum(g_adapt)} | lib={len(ad_state.library)}")
        print(f"  [{dname}] COLD-START POLICY (no lib): G0={_sum(cs_g0)} -> G2={_sum(cs_g2)}")
        top_w = sorted(zip([d[0] for d in dom.descriptors], ad_state.weights()), key=lambda z: -z[1])
        print(f"  [{dname}] Learned weights: " + ", ".join(f"{n}:{w:.2f}" for n, w in top_w[:4])
              + " ... " + ", ".join(f"{n}:{w:.2f}" for n, w in top_w[-3:]))


if __name__ == "__main__":
    _dev_pilot()
