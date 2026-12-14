"""RSI-FDOR-1 — Falsification-Driven Ontology Revision & Recursive Self-Improvement.

Attacks three unresolved architectural limitations of the CAIN-42 meta-evolution stack:
  1. Singleton Masquerade Blindness (DECIDE-1): empty-only ontology revision never attempts
     to falsify a surviving singleton hypothesis, failing silently when visible examples
     lie on a degenerate subspace.
  2. Real Compositional Primitive Synthesis vs Hardcoded Bank: replaces DECIDE-1's fixed
     6-program lookup table with a deduplicated compositional micro-grammar (~300-500
     canonical programs per domain) across three structurally distinct data types:
       - Domain A: 1D Integer Sequences
       - Domain B: Directed Weighted Graphs
       - Domain C: 2D Integer Matrices (protected zero-shot OOD transfer domain)
  3. Domain-Agnostic Meta-Policy Evolution & Strategic Forgetting (Gen 0 -> Gen 3):
     separates first-order library inheritance, strategic forgetting (complexity control),
     and second-order meta-policy evolution (learning domain-agnostic degeneracy triggers,
     invariant-breaking probe weights, and compositional schema search priors), tested
     against compute-matched, label-matched, random-probe, static-meta, and noise controls.

Strict integrity invariants:
  - hidden_eval is NEVER read by fitting, descriptor extraction, probing, synthesis,
    promotion, forgetting, or meta-policy updates.
  - Every candidate evaluation, descriptor extraction, probe score, synthesis trial, and
    oracle label query is explicitly charged to the compute ledger.
  - Governance promotion gate enforces AGENT PROPOSES -> CAIN DECIDES -> ENFORCE -> LEDGER
    with deterministic SHA-256 receipts for every ontology / meta-policy update.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import random
from dataclasses import dataclass, field
from typing import Any, Callable

STATUS_LINE = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


# =============================================================================
# 1. Safe evaluation & canonical deduplication
# =============================================================================

def safe_eval(fn: Callable[[Any], Any], x: Any) -> Any:
    try:
        return fn(x)
    except Exception:
        return None


@dataclass(frozen=True)
class Program:
    name: str
    domain: str
    schema: str          # compositional shape family (e.g. "base", "filter_red", "xform_red", "postop")
    mdl: int             # description length (1=base, 2..4=compositional depth)
    fn: Callable[[Any], Any]
    origin: str = "base"  # "base" | "grammar" | "promoted"


# =============================================================================
# 2. Domain A — 1D Integer Sequences
# =============================================================================

SEQ_REDUCERS: dict[str, Callable[[list[int]], int]] = {
    "sum": lambda v: sum(v),
    "max": lambda v: max(v) if v else 0,
    "min": lambda v: min(v) if v else 0,
    "last": lambda v: v[-1] if v else 0,
    "first": lambda v: v[0] if v else 0,
    "abs_max": lambda v: max((abs(z) for z in v), default=0),
    "count": lambda v: len(v),
    "count_nz": lambda v: sum(1 for z in v if z != 0),
}

SEQ_BASE_REDS = ("sum", "max", "last", "abs_max")
SEQ_BASE_TS = (8, 10, 12)
SEQ_BASE_KS = (2, -2)


def _seq_id(rname: str) -> Callable[[list[int]], int]:
    rfn = SEQ_REDUCERS[rname]
    return lambda x, _r=rfn: _r(x)


def _seq_len_scale(T: int, k: int, rname: str) -> Callable[[list[int]], int]:
    rfn = SEQ_REDUCERS[rname]
    def _f(x: list[int], _T=T, _k=k, _r=rfn) -> int:
        return _r(x) if len(x) < _T else _r([_k * v for v in x])
    return _f


def build_seq_base() -> list[Program]:
    progs: list[Program] = []
    for r in SEQ_BASE_REDS:
        progs.append(Program(f"seq:id:{r}", "seq", "base_id", 1, _seq_id(r), "base"))
    for T, k, r in itertools.product(SEQ_BASE_TS, SEQ_BASE_KS, SEQ_BASE_REDS):
        progs.append(Program(f"seq:ls:{T}:{k}:{r}", "seq", "base_gated", 2, _seq_len_scale(T, k, r), "base"))
    return progs


def _seq_prefix(x: list[int]) -> list[int]:
    out, acc = [], 0
    for v in x:
        acc += v
        out.append(acc)
    return out


def _seq_diff1(x: list[int]) -> list[int]:
    return [x[i + 1] - x[i] for i in range(len(x) - 1)] if len(x) >= 2 else [0]


SEQ_FILTERS: dict[str, Callable[[list[int]], list[int]]] = {
    "pos": lambda x: [v for v in x if v > 0],
    "neg": lambda x: [v for v in x if v < 0],
    "gt2": lambda x: [v for v in x if v > 2],
    "gt3": lambda x: [v for v in x if v > 3],
    "gt4": lambda x: [v for v in x if v > 4],
    "ltm2": lambda x: [v for v in x if v < -2],
    "even": lambda x: [v for v in x if v % 2 == 0],
    "odd": lambda x: [v for v in x if v % 2 != 0],
}

SEQ_XFORMS: dict[str, Callable[[list[int]], list[int]]] = {
    "raw": lambda x: list(x),
    "abs": lambda x: [abs(v) for v in x],
    "sq": lambda x: [v * v for v in x],
    "sign": lambda x: [1 if v > 0 else (-1 if v < 0 else 0) for v in x],
    "diff1": _seq_diff1,
    "prefix": _seq_prefix,
    "rev": lambda x: list(reversed(x)),
}

POST_OPS: dict[str, Callable[[int], int]] = {
    "id": lambda y: y,
    "mod2": lambda y: y % 2,
    "mod3": lambda y: y % 3,
    "mod5": lambda y: y % 5,
}


def _seq_sketch_inputs() -> list[list[int]]:
    rng = random.Random("fdor_seq_sketch_v1")
    out = [
        [1, -1, 2, -2], [3, 4, 5, 6], [-5, -3, -1], [0, 0, 0],
        [4, -2, 5, -6, 1, 2, 3, 4, 5, 6],
        [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13],
    ]
    for L in (3, 5, 7, 9, 11, 14):
        out.append([rng.randint(-9, 9) for _ in range(L)])
    return out


def build_seq_grammar(base: list[Program]) -> tuple[list[Program], int]:
    """Build canonical deduplicated compositional sequence grammar."""
    sketch = _seq_sketch_inputs()
    seen: set[tuple[Any, ...]] = set()
    sketch_ops = 0
    for p in base:
        sig = tuple(safe_eval(p.fn, x) for x in sketch)
        sketch_ops += len(sketch)
        seen.add(sig)

    cands: list[Program] = []

    def try_add(name: str, schema: str, mdl: int, fn: Callable[[Any], Any]) -> None:
        nonlocal sketch_ops
        sig = tuple(safe_eval(fn, x) for x in sketch)
        sketch_ops += len(sketch)
        if sig not in seen:
            seen.add(sig)
            cands.append(Program(name, "seq", schema, mdl, fn, "grammar"))

    # Schema 1: raw -> reducer -> postop (mdl 2-3)
    for rname, rfn in SEQ_REDUCERS.items():
        for pname, pfn in POST_OPS.items():
            if pname == "id" and rname in SEQ_BASE_REDS:
                continue
            mdl = 2 if pname == "id" else 3
            schema = "raw_red" if pname == "id" else "red_postop"
            try_add(f"seq:raw:{rname}:{pname}", schema, mdl,
                    lambda x, _r=rfn, _p=pfn: _p(_r(x)))

    # Schema 2: filter -> reducer -> postop (mdl 3-4)
    for fname, ffn in SEQ_FILTERS.items():
        for rname, rfn in SEQ_REDUCERS.items():
            for pname, pfn in POST_OPS.items():
                mdl = 3 if pname == "id" else 4
                schema = "filter_red" if pname == "id" else "filter_red_postop"
                try_add(f"seq:flt:{fname}:{rname}:{pname}", schema, mdl,
                        lambda x, _f=ffn, _r=rfn, _p=pfn: _p(_r(_f(x))))

    # Schema 3: xform -> reducer -> postop (mdl 3-4)
    for xname, xfn in SEQ_XFORMS.items():
        if xname == "raw":
            continue
        for rname, rfn in SEQ_REDUCERS.items():
            for pname, pfn in POST_OPS.items():
                mdl = 3 if pname == "id" else 4
                schema = "xform_red" if pname == "id" else "xform_red_postop"
                try_add(f"seq:xfm:{xname}:{rname}:{pname}", schema, mdl,
                        lambda x, _xf=xfn, _r=rfn, _p=pfn: _p(_r(_xf(x))))

    return cands, sketch_ops


# =============================================================================
# 3. Domain B — Directed Weighted Graphs
# =============================================================================

# Graph representation: {"n": int, "edges": list[tuple[int, int, int]]}

def _g_sum_w(g: dict[str, Any]) -> int:
    return sum(w for _, _, w in g["edges"])


def _g_max_w(g: dict[str, Any]) -> int:
    return max((w for _, _, w in g["edges"]), default=0)


def _g_num_e(g: dict[str, Any]) -> int:
    return len(g["edges"])


def _g_max_outdeg(g: dict[str, Any]) -> int:
    deg = [0] * g["n"]
    for u, _, _ in g["edges"]:
        deg[u] += 1
    return max(deg, default=0)


GRAPH_BASE_FNS: dict[str, Callable[[dict[str, Any]], int]] = {
    "sum_w": _g_sum_w,
    "max_w": _g_max_w,
    "num_e": _g_num_e,
    "max_outdeg": _g_max_outdeg,
}


def _graph_size_gate(T: int, k: int, fname: str) -> Callable[[dict[str, Any]], int]:
    fn = GRAPH_BASE_FNS[fname]
    def _f(g: dict[str, Any], _T=T, _k=k, _fn=fn) -> int:
        v = _fn(g)
        return v if g["n"] < _T else _k * v
    return _f


def build_graph_base() -> list[Program]:
    progs: list[Program] = []
    for name, fn in GRAPH_BASE_FNS.items():
        progs.append(Program(f"graph:id:{name}", "graph", "base_id", 1, fn, "base"))
    for T, k, name in itertools.product((5, 7), (2, -2), GRAPH_BASE_FNS):
        progs.append(Program(f"graph:sz:{T}:{k}:{name}", "graph", "base_gated", 2,
                             _graph_size_gate(T, k, name), "base"))
    return progs


def _graph_edge_filter(g: dict[str, Any], kind: str) -> list[tuple[int, int, int]]:
    es = g["edges"]
    if kind == "all":
        return es
    if kind == "pos":
        return [e for e in es if e[2] > 0]
    if kind == "neg":
        return [e for e in es if e[2] < 0]
    if kind == "wgt2":
        return [e for e in es if e[2] > 2]
    if kind == "wgt4":
        return [e for e in es if e[2] > 4]
    if kind == "self":
        return [e for e in es if e[0] == e[1]]
    if kind == "nonself":
        return [e for e in es if e[0] != e[1]]
    if kind == "fwd":
        return [e for e in es if e[0] < e[1]]
    if kind == "bwd":
        return [e for e in es if e[0] > e[1]]
    if kind == "recip":
        pairs = {(u, v) for u, v, _ in es}
        return [e for e in es if (e[1], e[0]) in pairs]
    raise ValueError(kind)


def _graph_extract(g: dict[str, Any], es: list[tuple[int, int, int]], ext: str) -> list[int]:
    n = g["n"]
    if ext == "w":
        return [w for _, _, w in es]
    if ext == "abs_w":
        return [abs(w) for _, _, w in es]
    if ext == "sq_w":
        return [w * w for _, _, w in es]
    if ext == "outdeg":
        d = [0] * n
        for u, _, _ in es:
            d[u] += 1
        return d
    if ext == "indeg":
        d = [0] * n
        for _, v, _ in es:
            d[v] += 1
        return d
    if ext == "out_wsum":
        d = [0] * n
        for u, _, w in es:
            d[u] += w
        return d
    if ext == "in_wsum":
        d = [0] * n
        for _, v, w in es:
            d[v] += w
        return d
    raise ValueError(ext)


GRAPH_FILTERS = ("all", "pos", "neg", "wgt2", "wgt4", "self", "nonself", "fwd", "bwd", "recip")
GRAPH_EXTRACTS = ("w", "abs_w", "sq_w", "outdeg", "indeg", "out_wsum", "in_wsum")
GRAPH_REDS = ("sum", "max", "min", "count", "count_nz")


def _graph_sketch_inputs() -> list[dict[str, Any]]:
    rng = random.Random("fdor_graph_sketch_v1")
    out = [
        {"n": 4, "edges": [(0, 1, 2), (1, 0, 2), (1, 2, 3), (2, 1, 3)]},
        {"n": 4, "edges": [(0, 0, 5), (0, 1, -3), (2, 1, 6), (3, 0, -1)]},
        {"n": 6, "edges": [(0, 1, 4), (1, 2, -5), (2, 3, 7), (3, 3, -2), (4, 1, 3), (5, 0, 1)]},
        {"n": 8, "edges": [(i, (i + 1) % 8, (i % 5) - 2) for i in range(8)] + [(2, 2, 6)]},
    ]
    for _ in range(8):
        n = rng.randint(3, 8)
        m = rng.randint(2, n * 2)
        edges = [(rng.randrange(n), rng.randrange(n), rng.randint(-9, 9)) for _ in range(m)]
        out.append({"n": n, "edges": edges})
    return out


def build_graph_grammar(base: list[Program]) -> tuple[list[Program], int]:
    sketch = _graph_sketch_inputs()
    seen: set[tuple[Any, ...]] = set()
    sketch_ops = 0
    for p in base:
        sig = tuple(safe_eval(p.fn, x) for x in sketch)
        sketch_ops += len(sketch)
        seen.add(sig)

    cands: list[Program] = []

    def try_add(name: str, schema: str, mdl: int, fn: Callable[[Any], Any]) -> None:
        nonlocal sketch_ops
        sig = tuple(safe_eval(fn, x) for x in sketch)
        sketch_ops += len(sketch)
        if sig not in seen:
            seen.add(sig)
            cands.append(Program(name, "graph", schema, mdl, fn, "grammar"))

    for flt in GRAPH_FILTERS:
        for ext in GRAPH_EXTRACTS:
            for rname in GRAPH_REDS:
                rfn = SEQ_REDUCERS[rname]
                for pname in ("id", "mod2", "mod3"):
                    pfn = POST_OPS[pname]
                    is_flt = flt != "all"
                    is_xfm = ext != "w"
                    is_post = pname != "id"
                    mdl = 2 + int(is_flt) + int(is_xfm) + int(is_post)
                    if mdl > 4:
                        continue
                    if not is_flt and not is_post:
                        schema = "xform_red" if is_xfm else "raw_red"
                    elif is_flt and not is_post:
                        schema = "filter_red"
                    elif not is_flt and is_post:
                        schema = "red_postop"
                    else:
                        schema = "filter_red_postop"
                    def _mk(f=flt, e=ext, r=rfn, p=pfn):
                        return lambda g: p(r(_graph_extract(g, _graph_edge_filter(g, f), e)))
                    try_add(f"graph:{flt}:{ext}:{rname}:{pname}", schema, mdl, _mk())
    return cands, sketch_ops


# =============================================================================
# 4. Domain C — 2D Integer Matrices (PROTECTED UNFAMILIAR OOD TRANSFER DOMAIN)
# =============================================================================

# Grid representation: list[list[int]] (H x W)

def _m_flat(m: list[list[int]]) -> list[int]:
    return [v for row in m for v in row]


GRID_BASE_FNS: dict[str, Callable[[list[list[int]]], int]] = {
    "sum_all": lambda m: sum(_m_flat(m)),
    "max_all": lambda m: max(_m_flat(m), default=0),
    "row0_sum": lambda m: sum(m[0]) if m else 0,
    "max_rowsum": lambda m: max((sum(r) for r in m), default=0),
}


def _grid_area_gate(T: int, k: int, fname: str) -> Callable[[list[list[int]]], int]:
    fn = GRID_BASE_FNS[fname]
    def _f(m: list[list[int]], _T=T, _k=k, _fn=fn) -> int:
        area = len(m) * (len(m[0]) if m else 0)
        v = _fn(m)
        return v if area < _T else _k * v
    return _f


def build_grid_base() -> list[Program]:
    progs: list[Program] = []
    for name, fn in GRID_BASE_FNS.items():
        progs.append(Program(f"grid:id:{name}", "grid", "base_id", 1, fn, "base"))
    for T, k, name in itertools.product((12, 20), (2, -2), GRID_BASE_FNS):
        progs.append(Program(f"grid:ar:{T}:{k}:{name}", "grid", "base_gated", 2,
                             _grid_area_gate(T, k, name), "base"))
    return progs


def _grid_select(m: list[list[int]], sel: str) -> list[int]:
    H = len(m)
    W = len(m[0]) if H else 0
    if sel == "all":
        return _m_flat(m)
    if sel == "pos":
        return [v for r in m for v in r if v > 0]
    if sel == "neg":
        return [v for r in m for v in r if v < 0]
    if sel == "gt3":
        return [v for r in m for v in r if v > 3]
    if sel == "diag":
        return [m[i][i] for i in range(min(H, W))]
    if sel == "offdiag":
        return [m[i][j] for i in range(H) for j in range(W) if i != j]
    if sel == "upper":
        return [m[i][j] for i in range(H) for j in range(W) if j >= i]
    if sel == "border":
        return [m[i][j] for i in range(H) for j in range(W)
                if i == 0 or j == 0 or i == H - 1 or j == W - 1]
    if sel == "col_sums":
        return [sum(m[i][j] for i in range(H)) for j in range(W)]
    if sel == "row_sums":
        return [sum(r) for r in m]
    if sel == "col_maxs":
        return [max(m[i][j] for i in range(H)) for j in range(W)]
    if sel == "row_maxs":
        return [max(r) for r in m]
    raise ValueError(sel)


GRID_SELECTS = ("all", "pos", "neg", "gt3", "diag", "offdiag", "upper",
                "border", "col_sums", "row_sums", "col_maxs", "row_maxs")
GRID_XFORMS = ("raw", "abs", "sq")
GRID_REDS = ("sum", "max", "min", "count", "count_nz")


def _grid_sketch_inputs() -> list[list[list[int]]]:
    rng = random.Random("fdor_grid_sketch_v1")
    out = [
        [[1, 0, 0], [0, 2, 0], [0, 0, 3]],
        [[1, 2, 3], [2, 4, 5], [3, 5, 6]],
        [[-2, 4, -1], [3, -5, 2], [0, 1, -3]],
        [[5, -1, 2, 3], [4, 0, -6, 1], [-2, 3, 4, -5], [1, 2, -3, 7]],
    ]
    for _ in range(8):
        H, W = rng.randint(2, 5), rng.randint(2, 5)
        out.append([[rng.randint(-9, 9) for _ in range(W)] for _ in range(H)])
    return out


def build_grid_grammar(base: list[Program]) -> tuple[list[Program], int]:
    sketch = _grid_sketch_inputs()
    seen: set[tuple[Any, ...]] = set()
    sketch_ops = 0
    for p in base:
        sig = tuple(safe_eval(p.fn, x) for x in sketch)
        sketch_ops += len(sketch)
        seen.add(sig)

    cands: list[Program] = []

    def try_add(name: str, schema: str, mdl: int, fn: Callable[[Any], Any]) -> None:
        nonlocal sketch_ops
        sig = tuple(safe_eval(fn, x) for x in sketch)
        sketch_ops += len(sketch)
        if sig not in seen:
            seen.add(sig)
            cands.append(Program(name, "grid", schema, mdl, fn, "grammar"))

    for sel in GRID_SELECTS:
        for xf in GRID_XFORMS:
            xfn = SEQ_XFORMS[xf]
            for rname in GRID_REDS:
                rfn = SEQ_REDUCERS[rname]
                for pname in ("id", "mod2", "mod3"):
                    pfn = POST_OPS[pname]
                    is_flt = sel in ("pos", "neg", "gt3", "diag", "offdiag", "upper", "border")
                    is_xfm = (xf != "raw") or (sel in ("col_sums", "row_sums", "col_maxs", "row_maxs"))
                    is_post = pname != "id"
                    mdl = 2 + int(is_flt) + int(is_xfm) + int(is_post)
                    if mdl > 4:
                        continue
                    if not is_flt and not is_post:
                        schema = "xform_red" if is_xfm else "raw_red"
                    elif is_flt and not is_post:
                        schema = "filter_red"
                    elif not is_flt and is_post:
                        schema = "red_postop"
                    else:
                        schema = "filter_red_postop"
                    def _mk(s=sel, x=xfn, r=rfn, p=pfn):
                        return lambda m: p(r(x(_grid_select(m, s))))
                    try_add(f"grid:{sel}:{xf}:{rname}:{pname}", schema, mdl, _mk())
    return cands, sketch_ops


# Prebuilt domain registries (cached cleanly; sketch ops recorded honestly)
_DOMAIN_CACHE: dict[str, tuple[list[Program], list[Program], int]] = {}


def get_domain_spaces(domain: str) -> tuple[list[Program], list[Program], int]:
    if domain not in _DOMAIN_CACHE:
        if domain == "seq":
            b = build_seq_base()
            g, sops = build_seq_grammar(b)
        elif domain == "graph":
            b = build_graph_base()
            g, sops = build_graph_grammar(b)
        elif domain == "grid":
            b = build_grid_base()
            g, sops = build_grid_grammar(b)
        else:
            raise ValueError(f"Unknown domain: {domain}")
        _DOMAIN_CACHE[domain] = (b, g, sops)
    return _DOMAIN_CACHE[domain]


# =============================================================================
# 5. Domain-Agnostic 8-Slot Structural Descriptor & Support-Envelope Falsifier
# =============================================================================

def extract_descriptors(domain: str, x: Any) -> tuple[float, ...]:
    """Map an unlabeled input from ANY supported domain to an 8-dim structural vector.

    Slots (universal semantics):
      0: scale (size)
      1: density / nonzero fraction
      2: all_nonneg indicator (1.0 iff all values >= 0)
      3: symmetry indicator (domain structural symmetry)
      4: max_abs value
      5: min value
      6: structural degeneracy indicator (zero-sum / no-self-loop / diagonal-matrix)
      7: internal value dispersion (max - min)
    """
    if domain == "seq":
        n = len(x)
        if n == 0:
            return (0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 0.0)
        nz = sum(1 for v in x if v != 0) / n
        all_nn = 1.0 if all(v >= 0 for v in x) else 0.0
        # Symmetry: palindrome OR paired zero-sum [a, -a, b, -b, ...]
        is_pal = (x == list(reversed(x)))
        is_negpair = (n % 2 == 0 and all(x[2 * i] == -x[2 * i + 1] for i in range(n // 2)))
        sym = 1.0 if (is_pal or is_negpair) else 0.0
        max_abs = float(max(abs(v) for v in x))
        min_v = float(min(x))
        zero_sum = 1.0 if sum(x) == 0 else 0.0
        disp = float(max(x) - min(x))
        return (float(n), nz, all_nn, sym, max_abs, min_v, zero_sum, disp)

    if domain == "graph":
        n = g_n = x["n"]
        es = x["edges"]
        m = len(es)
        dens = m / max(1.0, float(n * n))
        ws = [w for _, _, w in es]
        all_nn = 1.0 if all(w >= 0 for w in ws) else 0.0
        # Adjacency weight symmetry
        emap = {}
        for u, v, w in es:
            emap[(u, v)] = emap.get((u, v), 0) + w
        sym = 1.0 if all(emap.get((v, u), None) == w for (u, v), w in emap.items()) else 0.0
        max_abs = float(max((abs(w) for w in ws), default=0))
        min_w = float(min(ws, default=0))
        no_self = 1.0 if all(u != v for u, v, _ in es) else 0.0
        disp = float((max(ws) - min(ws)) if ws else 0)
        return (float(g_n), dens, all_nn, sym, max_abs, min_w, no_self, disp)

    if domain == "grid":
        H = len(x)
        W = len(x[0]) if H else 0
        flat = [v for r in x for v in r]
        area = H * W
        if area == 0:
            return (0.0, 0.0, 1.0, 1.0, 0.0, 0.0, 1.0, 0.0)
        nz = sum(1 for v in flat if v != 0) / area
        all_nn = 1.0 if all(v >= 0 for v in flat) else 0.0
        sym = 1.0 if (H == W and all(x[i][j] == x[j][i] for i in range(H) for j in range(W))) else 0.0
        max_abs = float(max(abs(v) for v in flat))
        min_v = float(min(flat))
        is_diag = 1.0 if all(x[i][j] == 0 for i in range(H) for j in range(W) if i != j) else 0.0
        disp = float(max(flat) - min(flat))
        return (float(area), nz, all_nn, sym, max_abs, min_v, is_diag, disp)

    raise ValueError(f"Unknown domain: {domain}")


@dataclass
class MetaPolicy:
    """Domain-agnostic meta-policy for falsification and compositional synthesis."""
    tau: float = 0.25             # degeneracy trigger threshold
    w_col: float = 0.60           # weight on strictly collapsed invariants
    w_comp: float = 0.25          # weight on compressed continuous ranges
    w_shift: float = 0.15         # weight on centroid shift
    schema_weights: dict[str, float] = field(default_factory=lambda: {
        "raw_red": 1.0,
        "filter_red": 1.0,
        "xform_red": 1.0,
        "red_postop": 1.0,
        "filter_red_postop": 1.0,
        "xform_red_postop": 1.0,
    })

    def to_dict(self) -> dict[str, Any]:
        return {
            "tau": round(self.tau, 4),
            "w_col": round(self.w_col, 4),
            "w_comp": round(self.w_comp, 4),
            "w_shift": round(self.w_shift, 4),
            "schema_weights": {k: round(v, 4) for k, v in sorted(self.schema_weights.items())},
        }

    def clone(self) -> "MetaPolicy":
        return MetaPolicy(
            tau=self.tau, w_col=self.w_col, w_comp=self.w_comp, w_shift=self.w_shift,
            schema_weights=dict(self.schema_weights),
        )


def compute_support_envelope(
    domain: str,
    vis_xs: list[Any],
    pool_xs: list[Any],
    meta: MetaPolicy,
) -> tuple[float, list[float], dict[str, float], int]:
    """Compute visible support degeneracy score and per-probe leverage scores.

    Uses ONLY unlabeled visible inputs and unlabeled pool inputs (never labels/hidden).
    Joint-support formulation avoids false collapse on rare pool events and catches
    invariants that hold on 100% of visible inputs while violated in the pool.
    Returns: (degeneracy_score, probe_leverage_scores, stats_dict, charged_ops)
    """
    v_vecs = [extract_descriptors(domain, x) for x in vis_xs]
    p_vecs = [extract_descriptors(domain, x) for x in pool_xs]
    ops = len(v_vecs) + len(p_vecs)
    d = 8
    n_v = max(1, len(v_vecs))
    n_p = max(1, len(p_vecs))

    # Joint statistics across visible U pool (so invariant active on vis & absent on pool is NOT dropped!)
    all_vecs = v_vecs + p_vecs
    j_min = [min(v[k] for v in all_vecs) for k in range(d)]
    j_max = [max(v[k] for v in all_vecs) for k in range(d)]
    j_rng = [j_max[k] - j_min[k] for k in range(d)]
    j_mean = [sum(v[k] for v in all_vecs) / len(all_vecs) for k in range(d)]
    j_std = [
        math.sqrt(sum((v[k] - j_mean[k]) ** 2 for v in all_vecs) / len(all_vecs))
        for k in range(d)
    ]

    # Visible & Pool statistics
    v_min = [min(v[k] for v in v_vecs) for k in range(d)]
    v_max = [max(v[k] for v in v_vecs) for k in range(d)]
    v_rng = [v_max[k] - v_min[k] for k in range(d)]
    v_mean = [sum(v[k] for v in v_vecs) / n_v for k in range(d)]
    p_mean = [sum(v[k] for v in p_vecs) / n_p for k in range(d)]

    active = [k for k in range(d) if j_rng[k] > 1e-9]

    # 1. Anomalous Invariant Collapse:
    # For each dim constant on visible (v_rng == 0), measure fraction of pool that violates it.
    # Ignore rare-event coincidence where < 10% of pool differs from visible constant.
    col_viol: dict[int, float] = {}
    for k in active:
        if v_rng[k] <= 1e-9:
            viol = sum(1.0 for pv in p_vecs if abs(pv[k] - v_min[k]) > 1e-9) / n_p
            if viol >= 0.10:
                col_viol[k] = viol
    # Peak + mean anomalous collapse (sensitive even when 1 strong structural invariant is collapsed)
    if col_viol:
        vals_cv = sorted(col_viol.values(), reverse=True)
        f_col = 0.65 * vals_cv[0] + 0.35 * (sum(vals_cv) / len(vals_cv))
    else:
        f_col = 0.0

    # 2. Out-of-Box Excess (pool mass falling strictly outside [v_min, v_max], corrected for finite n_v)
    expected_oob = min(0.25, 2.0 / (n_v + 1.0))
    oob_excess = []
    for k in active:
        if v_rng[k] > 1e-9:
            oob = sum(1.0 for pv in p_vecs if pv[k] < v_min[k] - 1e-9 or pv[k] > v_max[k] + 1e-9) / n_p
            oob_excess.append(max(0.0, oob - expected_oob))
        elif k in col_viol:
            oob_excess.append(col_viol[k])
    f_comp = max(oob_excess) if oob_excess else 0.0

    # 3. Standardized Mean Shift (max & mean Cohen's d between visible and pool, capped at 1.0)
    shifts = [
        min(1.0, abs(v_mean[k] - p_mean[k]) / max(j_std[k], 1e-9) / 2.0)
        for k in active
    ]
    if shifts:
        shifts_s = sorted(shifts, reverse=True)
        f_shift = 0.5 * shifts_s[0] + 0.5 * (sum(shifts_s) / len(shifts_s))
    else:
        f_shift = 0.0

    degen = meta.w_col * f_col + meta.w_comp * f_comp + meta.w_shift * f_shift

    # Score every unlabeled pool probe by how strongly it breaks visible support
    leverages: list[float] = []
    for pv in p_vecs:
        # (a) Breaks anomalous collapsed invariants (weighted by rarity/strength)
        if col_viol:
            col_break = sum(
                (1.0 if abs(pv[k] - v_min[k]) > 1e-9 else 0.0) for k in col_viol
            ) / len(col_viol)
        else:
            col_break = 0.0
        # (b) Range excursion strictly outside visible [v_min, v_max]
        excs = []
        for k in active:
            if pv[k] < v_min[k]:
                excs.append(min(2.0, (v_min[k] - pv[k]) / max(j_rng[k], 1e-9)))
            elif pv[k] > v_max[k]:
                excs.append(min(2.0, (pv[k] - v_max[k]) / max(j_rng[k], 1e-9)))
            else:
                excs.append(0.0)
        exc_score = (max(excs) + sum(excs) / max(1, len(excs))) * 0.5 if excs else 0.0
        # (c) Standardized distance from visible centroid
        zdist = sum(
            min(2.0, abs(pv[k] - v_mean[k]) / max(j_std[k], 1e-9) / 2.0) for k in active
        ) / max(1, len(active))

        lev = meta.w_col * col_break + meta.w_comp * exc_score + meta.w_shift * zdist
        leverages.append(lev)
    ops += n_p

    stats = {
        "f_col": round(f_col, 4),
        "f_comp": round(f_comp, 4),
        "f_shift": round(f_shift, 4),
        "degen": round(degen, 4),
        "n_collapsed": len(col_viol),
    }
    return degen, leverages, stats, ops


# =============================================================================
# 6. Task Generators Across All 3 Domains & 6 Regimes
# =============================================================================

TASK_KINDS = (
    "IDENTIFIED_IN_BASE",
    "AMBIGUOUS_IN_BASE",
    "OUT_OF_BASE",
    "MASQUERADE_COLLAPSED",
    "MASQUERADE_SINGLETON",
    "UNLEARNABLE_NOISE",
)


def _rand_seq(rng: random.Random, lo_len: int, hi_len: int, lo_v: int = -9, hi_v: int = 9) -> list[int]:
    L = rng.randint(lo_len, hi_len)
    return [rng.randint(lo_v, hi_v) for _ in range(L)]


def _rand_graph(rng: random.Random, n_lo: int, n_hi: int, w_lo: int = -9, w_hi: int = 9,
                sym: bool = False, no_self: bool = False) -> dict[str, Any]:
    n = rng.randint(n_lo, n_hi)
    m = rng.randint(max(2, n), min(n * 2 + 2, n * n))
    edges: list[tuple[int, int, int]] = []
    seen_pairs: set[tuple[int, int]] = set()
    tries = 0
    while len(edges) < m and tries < m * 6:
        tries += 1
        u = rng.randrange(n)
        v = rng.randrange(n)
        if no_self and u == v:
            continue
        if (u, v) in seen_pairs:
            continue
        w = rng.randint(w_lo, w_hi)
        if w == 0:
            w = 1
        edges.append((u, v, w))
        seen_pairs.add((u, v))
        if sym and u != v and (v, u) not in seen_pairs:
            edges.append((v, u, w))
            seen_pairs.add((v, u))
    return {"n": n, "edges": edges}


def _rand_grid(rng: random.Random, h_lo: int, h_hi: int, w_lo: int = -9, w_hi: int = 9,
               sym: bool = False, diag_only: bool = False) -> list[list[int]]:
    H = rng.randint(h_lo, h_hi)
    W = H if (sym or diag_only) else rng.randint(h_lo, h_hi)
    mat = [[0] * W for _ in range(H)]
    for i in range(H):
        for j in range(W):
            if diag_only and i != j:
                mat[i][j] = 0
            elif sym and j < i:
                mat[i][j] = mat[j][i]
            else:
                mat[i][j] = rng.randint(w_lo, w_hi)
    return mat


def _noise_oracle(domain: str, seed: int) -> Callable[[Any], int]:
    salt = f"fdor_noise|{domain}|{seed}".encode()
    def _fn(x: Any) -> int:
        payload = json.dumps(x, sort_keys=True, separators=(",", ":")).encode()
        h = hashlib.sha256(salt + payload).digest()
        return int.from_bytes(h[:2], "big") - 32768
    return _fn


def build_task(domain: str, kind: str, seed: int, idx: int = 0) -> dict[str, Any]:
    """Generate a deterministic, self-contained task for (domain, kind, seed, idx)."""
    rng = random.Random(f"fdor1|{domain}|{kind}|{seed}|{idx}")
    base, grammar, _ = get_domain_spaces(domain)
    gmap = {p.name: p for p in grammar}

    if domain == "seq":
        return _build_seq_task(kind, seed, idx, rng, base, grammar, gmap)
    if domain == "graph":
        return _build_graph_task(kind, seed, idx, rng, base, grammar, gmap)
    if domain == "grid":
        return _build_grid_task(kind, seed, idx, rng, base, grammar, gmap)
    raise ValueError(domain)


def _build_seq_task(kind, seed, idx, rng, base, grammar, gmap) -> dict[str, Any]:
    pool = [_rand_seq(rng, 2, 16, -9, 9) for _ in range(60)]
    check = [_rand_seq(rng, 2, 16, -9, 9) for _ in range(28)]

    if kind == "UNLEARNABLE_NOISE":
        fn = _noise_oracle("seq", seed * 1000 + idx)
        vis_x = [_rand_seq(rng, 2, 14) for _ in range(10)]
        hid_x = [_rand_seq(rng, 2, 16) for _ in range(14)]
        return _pack_task("seq", kind, "noise", fn, vis_x, hid_x, pool, check, seed, idx)

    if kind in ("IDENTIFIED_IN_BASE", "AMBIGUOUS_IN_BASE"):
        red = rng.choice(SEQ_BASE_REDS)
        T = rng.choice((10, 12))
        k = rng.choice((2, -2))
        name = f"seq:ls:{T}:{k}:{red}"
        fn = _seq_len_scale(T, k, red)
        if kind == "AMBIGUOUS_IN_BASE":
            vis_x = [_rand_seq(rng, 2, T - 2) for _ in range(9)]
        else:
            vis_x = [_rand_seq(rng, 2, T - 2) for _ in range(4)] + [_rand_seq(rng, T, T + 5) for _ in range(5)]
        hid_x = [_rand_seq(rng, T, T + 6) for _ in range(14)]
        return _pack_task("seq", kind, name, fn, vis_x, hid_x, pool, check, seed, idx)

    if kind == "OUT_OF_BASE":
        # Pick a non-base grammar program that genuinely differs from all base programs on visible
        candidates = [p for p in grammar if p.mdl <= 3]
        for _ in range(40):
            p = rng.choice(candidates)
            vis_x = [_rand_seq(rng, 2, 15) for _ in range(10)]
            if not any(all(safe_eval(bp.fn, x) == safe_eval(p.fn, x) for x in vis_x) for bp in base):
                hid_x = [_rand_seq(rng, 2, 16) for _ in range(14)]
                return _pack_task("seq", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)
        p = gmap["seq:flt:gt3:count:id"]
        vis_x = [_rand_seq(rng, 2, 15) for _ in range(10)]
        hid_x = [_rand_seq(rng, 2, 16) for _ in range(14)]
        return _pack_task("seq", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)

    # MASQUERADE_COLLAPSED or MASQUERADE_SINGLETON
    # Realistic mixed pool: 75% ambient (visible-like) + 25% unrestricted/boundary probes!
    # This tests whether OOS-Falsify actually pinpoints invariant-breaking probes vs random probing.
    variant = (seed + idx) % 4
    is_singleton = (kind == "MASQUERADE_SINGLETON")

    def _ambient_seq(var: int) -> list[int]:
        if var == 0 and not is_singleton:
            n_p = rng.randint(1, 3)
            lst = []
            for _ in range(n_p):
                a = rng.randint(1, 3)
                lst.extend([a, -a])
            return lst
        if var in (0, 1):
            L_lo, L_hi = (3, 14) if is_singleton else (2, 6)
            return _rand_seq(rng, L_lo, L_hi, 1, 7)
        if var == 2:
            L_lo, L_hi = (3, 14) if is_singleton else (2, 6)
            return _rand_seq(rng, L_lo, L_hi, 4, 8)
        half = rng.randint(2, 7) if is_singleton else rng.randint(1, 3)
        h = [rng.randint(-8, 8) for _ in range(half)]
        if h[0] == 0:
            h[0] = 3
        return h + list(reversed(h))

    if variant == 0:
        if is_singleton:
            # True: abs -> sum; masquerades as id:sum on all-positive lists spanning T=8..12
            p = gmap["seq:xfm:abs:sum:id"]
            vis_x = ([_rand_seq(rng, 3, 6, 1, 7) for _ in range(4)]
                     + [_rand_seq(rng, 12, 15, 1, 7) for _ in range(5)])
        else:
            # True: count(v > 3); masquerades as id:sum on [a, -a] pairs with |a| <= 3
            p = gmap["seq:flt:gt3:count:id"]
            vis_x = [_ambient_seq(0) for _ in range(9)]
    elif variant == 1:
        # True: pos -> sum; masquerades as id:sum on all-positive lists
        p = gmap["seq:flt:pos:sum:id"]
        if is_singleton:
            vis_x = ([_rand_seq(rng, 3, 6, 1, 7) for _ in range(4)]
                     + [_rand_seq(rng, 12, 15, 1, 7) for _ in range(5)])
        else:
            vis_x = [_rand_seq(rng, 2, 6, 1, 7) for _ in range(9)]
    elif variant == 2:
        # True: gt3 -> sum; masquerades as id:sum on lists with all entries in [4, 8]
        p = gmap["seq:flt:gt3:sum:id"]
        if is_singleton:
            vis_x = ([_rand_seq(rng, 3, 6, 4, 8) for _ in range(4)]
                     + [_rand_seq(rng, 12, 15, 4, 8) for _ in range(5)])
        else:
            vis_x = [_rand_seq(rng, 2, 6, 4, 8) for _ in range(9)]
    else:
        # True: raw -> first; masquerades as id:last on palindromes!
        p = gmap["seq:raw:first:id"]
        vis_x = []
        for k_i in range(9):
            half = rng.randint(6, 8) if (is_singleton and k_i >= 4) else rng.randint(1, 3)
            h = [rng.randint(-8, 8) for _ in range(half)]
            if h[0] == 0:
                h[0] = 3
            vis_x.append(h + list(reversed(h)))

    # Realistic mixed pool: 48 ambient + 12 unrestricted boundary probes (shuffled)
    pool = [_ambient_seq(variant) for _ in range(48)] + [_rand_seq(rng, 2, 16, -9, 9) for _ in range(12)]
    rng.shuffle(pool)
    hid_x = [_rand_seq(rng, 3, 15, -9, 9) for _ in range(14)]
    return _pack_task("seq", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)


def _build_graph_task(kind, seed, idx, rng, base, grammar, gmap) -> dict[str, Any]:
    pool = [_rand_graph(rng, 3, 9, -9, 9, sym=False, no_self=False) for _ in range(55)]
    # Ensure pool includes some self-loops and negative weights
    for _ in range(5):
        g = _rand_graph(rng, 4, 8, -9, 9, sym=False, no_self=False)
        g["edges"].append((0, 0, rng.choice([-7, -4, 5, 8])))
        pool.append(g)
    check = [_rand_graph(rng, 3, 9, -9, 9) for _ in range(24)]

    if kind == "UNLEARNABLE_NOISE":
        fn = _noise_oracle("graph", seed * 1000 + idx)
        vis_x = [_rand_graph(rng, 3, 8) for _ in range(9)]
        hid_x = [_rand_graph(rng, 3, 9) for _ in range(14)]
        return _pack_task("graph", kind, "noise", fn, vis_x, hid_x, pool, check, seed, idx)

    if kind in ("IDENTIFIED_IN_BASE", "AMBIGUOUS_IN_BASE"):
        fname = rng.choice(tuple(GRAPH_BASE_FNS.keys()))
        T = rng.choice((5, 7))
        k = rng.choice((2, -2))
        name = f"graph:sz:{T}:{k}:{fname}"
        fn = _graph_size_gate(T, k, fname)
        if kind == "AMBIGUOUS_IN_BASE":
            vis_x = [_rand_graph(rng, 3, T - 1) for _ in range(9)]
        else:
            vis_x = [_rand_graph(rng, 3, T - 1) for _ in range(4)] + [_rand_graph(rng, T, T + 2) for _ in range(5)]
        hid_x = [_rand_graph(rng, T, T + 2) for _ in range(14)]
        return _pack_task("graph", kind, name, fn, vis_x, hid_x, pool, check, seed, idx)

    if kind == "OUT_OF_BASE":
        candidates = [p for p in grammar if p.mdl <= 3]
        for _ in range(40):
            p = rng.choice(candidates)
            vis_x = [_rand_graph(rng, 3, 8) for _ in range(10)]
            if not any(all(safe_eval(bp.fn, x) == safe_eval(p.fn, x) for x in vis_x) for bp in base):
                hid_x = [_rand_graph(rng, 3, 9) for _ in range(14)]
                return _pack_task("graph", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)
        p = candidates[0]
        vis_x = [_rand_graph(rng, 3, 8) for _ in range(10)]
        hid_x = [_rand_graph(rng, 3, 9) for _ in range(14)]
        return _pack_task("graph", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)

    # MASQUERADE_COLLAPSED or MASQUERADE_SINGLETON on Graphs
    # Realistic mixed pool: 75% ambient (visible-like) + 25% unrestricted/boundary graphs!
    variant = (seed + idx) % 4
    is_singleton = (kind == "MASQUERADE_SINGLETON")
    n_span = ((3, 4), (7, 9)) if is_singleton else ((3, 4), (3, 4))

    def _ambient_graph(var: int) -> dict[str, Any]:
        n_lo, n_hi = (3, 8) if is_singleton else (3, 4)
        if var == 0:
            return _rand_graph(rng, n_lo, n_hi, 1, 7)
        if var == 1:
            return _rand_graph(rng, n_lo, n_hi, -7, 7, sym=True)
        if var == 2:
            return _rand_graph(rng, n_lo, n_hi, -7, 7, no_self=True)
        return _rand_graph(rng, n_lo, n_hi, 1, 7, sym=True)

    if variant == 0:
        # True: pos edges -> sum_w; masquerades as sum_w on all-positive graphs
        p = gmap["graph:pos:w:sum:id"]
        vis_x = ([_rand_graph(rng, *n_span[0], 1, 7) for _ in range(4)]
                 + [_rand_graph(rng, *n_span[1], 1, 7) for _ in range(5)])
    elif variant == 1:
        # True: all -> indeg -> max; masquerades as max_outdeg on symmetric graphs!
        p = gmap["graph:all:indeg:max:id"]
        vis_x = ([_rand_graph(rng, *n_span[0], -7, 7, sym=True) for _ in range(4)]
                 + [_rand_graph(rng, *n_span[1], -7, 7, sym=True) for _ in range(5)])
    elif variant == 2:
        # True: nonself -> w -> sum; masquerades as sum_w on loopless graphs!
        p = gmap["graph:nonself:w:sum:id"]
        vis_x = ([_rand_graph(rng, *n_span[0], -7, 7, no_self=True) for _ in range(4)]
                 + [_rand_graph(rng, *n_span[1], -7, 7, no_self=True) for _ in range(5)])
    else:
        # True: recip -> w -> sum; masquerades as sum_w on symmetric graphs!
        p = gmap["graph:recip:w:sum:id"]
        vis_x = ([_rand_graph(rng, *n_span[0], 1, 7, sym=True) for _ in range(4)]
                 + [_rand_graph(rng, *n_span[1], 1, 7, sym=True) for _ in range(5)])

    # Mixed pool: 48 ambient + 12 unrestricted (with self-loops & neg weights)
    unrest = []
    for i in range(12):
        g = _rand_graph(rng, 3, 9, -9, 9, sym=False, no_self=False)
        if i % 2 == 0:
            g["edges"].append((0, 0, rng.choice([-7, -4, 5, 8])))
        unrest.append(g)
    pool = [_ambient_graph(variant) for _ in range(48)] + unrest
    rng.shuffle(pool)

    hid_x = [_rand_graph(rng, 3, 9, -9, 9) for _ in range(14)]
    for i in range(4):
        hid_x[i]["edges"].append((0, 0, rng.choice([-6, 7])))
    return _pack_task("graph", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)


def _build_grid_task(kind, seed, idx, rng, base, grammar, gmap) -> dict[str, Any]:
    pool = [_rand_grid(rng, 2, 5, -9, 9) for _ in range(60)]
    check = [_rand_grid(rng, 2, 5, -9, 9) for _ in range(24)]

    if kind == "UNLEARNABLE_NOISE":
        fn = _noise_oracle("grid", seed * 1000 + idx)
        vis_x = [_rand_grid(rng, 2, 5) for _ in range(9)]
        hid_x = [_rand_grid(rng, 2, 5) for _ in range(14)]
        return _pack_task("grid", kind, "noise", fn, vis_x, hid_x, pool, check, seed, idx)

    if kind in ("IDENTIFIED_IN_BASE", "AMBIGUOUS_IN_BASE"):
        fname = rng.choice(tuple(GRID_BASE_FNS.keys()))
        T = rng.choice((12, 20))
        k = rng.choice((2, -2))
        name = f"grid:ar:{T}:{k}:{fname}"
        fn = _grid_area_gate(T, k, fname)
        if kind == "AMBIGUOUS_IN_BASE":
            vis_x = [_rand_grid(rng, 2, 3) for _ in range(9)]
        else:
            vis_x = [_rand_grid(rng, 2, 3) for _ in range(4)] + [_rand_grid(rng, 5, 5) for _ in range(5)]
        hid_x = [_rand_grid(rng, 5, 5) for _ in range(14)]
        return _pack_task("grid", kind, name, fn, vis_x, hid_x, pool, check, seed, idx)

    if kind == "OUT_OF_BASE":
        candidates = [p for p in grammar if p.mdl <= 3]
        for _ in range(40):
            p = rng.choice(candidates)
            vis_x = [_rand_grid(rng, 2, 5) for _ in range(10)]
            if not any(all(safe_eval(bp.fn, x) == safe_eval(p.fn, x) for x in vis_x) for bp in base):
                hid_x = [_rand_grid(rng, 2, 5) for _ in range(14)]
                return _pack_task("grid", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)
        p = candidates[0]
        vis_x = [_rand_grid(rng, 2, 5) for _ in range(10)]
        hid_x = [_rand_grid(rng, 2, 5) for _ in range(14)]
        return _pack_task("grid", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)

    # MASQUERADE_COLLAPSED or MASQUERADE_SINGLETON on Matrices (Domain C)
    # Realistic mixed pool: 75% ambient + 25% unrestricted boundary matrices
    variant = (seed + idx) % 4
    is_singleton = (kind == "MASQUERADE_SINGLETON")
    sz_span = ((2, 3), (5, 5)) if is_singleton else ((2, 3), (2, 3))

    def _ambient_grid(var: int) -> list[list[int]]:
        h_lo, h_hi = (2, 5) if is_singleton else (2, 3)
        if var in (0, 3):
            return _rand_grid(rng, h_lo, h_hi, 1, 7)
        if var == 1:
            return _rand_grid(rng, h_lo, h_hi, -7, 7, sym=True)
        return _rand_grid(rng, h_lo, h_hi, 1, 7, diag_only=True)

    if variant == 0:
        # True: pos -> sum; masquerades as sum_all on positive matrices
        p = gmap["grid:pos:raw:sum:id"]
        vis_x = ([_rand_grid(rng, *sz_span[0], 1, 7) for _ in range(4)]
                 + [_rand_grid(rng, *sz_span[1], 1, 7) for _ in range(5)])
    elif variant == 1:
        # True: col_sums -> max; masquerades as max_rowsum on symmetric matrices!
        p = gmap["grid:col_sums:raw:max:id"]
        vis_x = ([_rand_grid(rng, *sz_span[0], -7, 7, sym=True) for _ in range(4)]
                 + [_rand_grid(rng, *sz_span[1], -7, 7, sym=True) for _ in range(5)])
    elif variant == 2:
        # True: diag -> sum; masquerades as sum_all on diagonal matrices!
        p = gmap["grid:diag:raw:sum:id"]
        vis_x = ([_rand_grid(rng, *sz_span[0], 1, 7, diag_only=True) for _ in range(4)]
                 + [_rand_grid(rng, *sz_span[1], 1, 7, diag_only=True) for _ in range(5)])
    else:
        # True: all -> abs -> sum; masquerades as sum_all on positive matrices
        p = gmap["grid:all:abs:sum:id"]
        vis_x = ([_rand_grid(rng, *sz_span[0], 1, 7) for _ in range(4)]
                 + [_rand_grid(rng, *sz_span[1], 1, 7) for _ in range(5)])

    pool = [_ambient_grid(variant) for _ in range(48)] + [_rand_grid(rng, 2, 5, -9, 9) for _ in range(12)]
    rng.shuffle(pool)
    hid_x = [_rand_grid(rng, 2, 5, -9, 9) for _ in range(14)]
    return _pack_task("grid", kind, p.name, p.fn, vis_x, hid_x, pool, check, seed, idx)


def _pack_task(domain, kind, name, fn, vis_x, hid_x, pool, check, seed, idx) -> dict[str, Any]:
    return {
        "task_id": f"{domain}:{kind}:{seed}:{idx}",
        "domain": domain,
        "kind": kind,
        "true_name": name,
        "fn": fn,
        "visible": [(x, safe_eval(fn, x)) for x in vis_x],
        "hidden": [(x, safe_eval(fn, x)) for x in hid_x],
        "pool": pool,
        "check": check,
    }


# =============================================================================
# 7. Core Scientist Solver & Policy Arms (Full-Ledger Compute Accounting)
# =============================================================================

def fit_space(space: list[Program], data: list[tuple[Any, Any]]) -> tuple[list[Program], int]:
    """Fit programs against labeled data with early-exit exact op counting."""
    consistent: list[Program] = []
    ops = 0
    for p in space:
        ok = True
        for x, y in data:
            ops += 1
            if safe_eval(p.fn, x) != y:
                ok = False
                break
        if ok:
            consistent.append(p)
    return consistent, ops


def behaviour_classes(members: list[Program], check: list[Any]) -> tuple[dict[tuple[Any, ...], list[Program]], int]:
    classes: dict[tuple[Any, ...], list[Program]] = {}
    ops = 0
    for p in members:
        sig = tuple(safe_eval(p.fn, x) for x in check)
        ops += len(check)
        classes.setdefault(sig, []).append(p)
    return classes, ops


def choose_elim_query(
    members: list[Program],
    check: list[Any],
    pool: list[Any],
    used: set[int],
) -> tuple[int, int]:
    """Greedy elimination query selector (QUERY-2 / BUDGET-2 rule) with exact op accounting."""
    ops = 0
    sig: dict[int, tuple[Any, ...]] = {}
    for idx, p in enumerate(members):
        sig[idx] = tuple(safe_eval(p.fn, x) for x in check)
        ops += len(check)

    n = len(members)
    best_j, best_key = -1, None
    for j, x in enumerate(pool):
        if j in used:
            continue
        groups: dict[Any, list[int]] = {}
        for idx, p in enumerate(members):
            y = safe_eval(p.fn, x)
            ops += 1
            groups.setdefault(y, []).append(idx)
        parts = list(groups.values())
        sing = sum((len(pt) / n) * (1.0 if len({sig[m] for m in pt}) == 1 else 0.0) for pt in parts)
        key = (sing, -len(parts))
        if best_key is None or key > best_key:
            best_j, best_key = j, key
    if best_j < 0:
        for j in range(len(pool)):
            if j not in used:
                best_j = j
                break
    return best_j, ops


def synthesize_canonical(
    grammar: list[Program],
    data: list[tuple[Any, Any]],
    meta: MetaPolicy,
    synth_op_cap: int = 8000,
) -> tuple[list[Program], int]:
    """Order compositional grammar by (meta schema priority, MDL) and search under op cap."""
    ordered = sorted(
        grammar,
        key=lambda p: (-meta.schema_weights.get(p.schema, 1.0), p.mdl, p.name),
    )
    found: list[Program] = []
    ops = 0
    for p in ordered:
        if ops >= synth_op_cap:
            break
        ok = True
        for x, y in data:
            ops += 1
            if safe_eval(p.fn, x) != y:
                ok = False
                break
        if ok:
            found.append(p)
            # Keep searching a bounded window to detect ambiguity, or stop after finding enough
            if len(found) >= 12:
                break
    return found, ops


def solve_task(
    task: dict[str, Any],
    policy: str,
    ontology: list[Program],
    grammar: list[Program],
    meta: MetaPolicy,
    query_budget: int = 4,
    synth_op_cap: int = 8000,
    seed: int = 0,
    explore_band: float = 0.0,
    explore_prob: float = 0.40,
) -> dict[str, Any]:
    """Execute one autonomous scientist policy on a single task.

    Policies:
      - QUERY_ONLY:              base ontology only, elimination queries, no synthesis, no falsification.
      - DECIDE1_BASELINE:        empty-only revision + CanonSynth, NO falsification probe.
      - INVENT_ALWAYS:           starts from full ontology + grammar union (no diagnosis).
      - ALWAYS_FALSIFY:          always spends 1 max-leverage falsification probe on any singleton.
      - RANDOM_PROBE_FALSIFY:    selective degeneracy trigger (D > tau), picks RANDOM probe from pool.
      - FDOR_SELECTIVE:          selective degeneracy trigger (D > tau), picks MAX-LEVERAGE OOS probe.
      - DECIDE1_EXTRA_RANDOM:    DECIDE1_BASELINE + 1 unconditional random verification probe on singleton.
    """
    rng = random.Random(f"solve|{policy}|{seed}|{task['task_id']}")
    domain = task["domain"]
    data = list(task["visible"])
    pool = task["pool"]
    check = task["check"]

    ops = 0
    labels = 0
    used_pool: set[int] = set()
    expanded = False
    falsify_triggered = False
    falsify_refuted = False
    degen_score = 0.0
    env_stats: dict[str, float] = {}
    leverages: list[float] | None = None

    def ensure_envelope() -> tuple[float, list[float]]:
        nonlocal ops, degen_score, leverages, env_stats
        if leverages is None:
            degen_score, leverages, env_stats, eops = compute_support_envelope(
                domain, [x for x, _ in data], pool, meta
            )
            ops += eops
        return degen_score, leverages

    # Initial fit
    if policy == "INVENT_ALWAYS":
        expanded = True
        members_base, fops = fit_space(ontology, data)
        ops += fops
        members_syn, sops = synthesize_canonical(grammar, data, meta, synth_op_cap=synth_op_cap)
        ops += sops
        members = members_base + members_syn
    else:
        members, fops = fit_space(ontology, data)
        ops += fops

    def try_expand() -> list[Program]:
        nonlocal expanded, ops
        if expanded or policy == "QUERY_ONLY":
            return []
        expanded = True
        syn, sops = synthesize_canonical(grammar, data, meta, synth_op_cap=synth_op_cap)
        ops += sops
        return syn

    if not members:
        members = try_expand()

    # Active elimination loop (resolves in-ontology ambiguity)
    while labels < query_budget and members:
        cls, cops = behaviour_classes(members, check)
        ops += cops
        if len(cls) == 1:
            break
        j, qops = choose_elim_query(members, check, pool, used_pool)
        ops += qops
        if j < 0:
            break
        used_pool.add(j)
        xj = pool[j]
        yj = safe_eval(task["fn"], xj)
        labels += 1
        data.append((xj, yj))
        ops += len(members) + 1
        members = [p for p in members if safe_eval(p.fn, xj) == yj]
        if not members:
            members = try_expand()

    # Falsification check on surviving base singleton (BEFORE committing!)
    if members and not expanded and policy in (
        "ALWAYS_FALSIFY", "FDOR_SELECTIVE", "RANDOM_PROBE_FALSIFY", "DECIDE1_EXTRA_RANDOM"
    ):
        cls, cops = behaviour_classes(members, check)
        ops += cops
        if len(cls) == 1:
            do_probe = False
            probe_j = -1
            if policy == "ALWAYS_FALSIFY":
                _, levs = ensure_envelope()
                do_probe = True
                avail = [j for j in range(len(pool)) if j not in used_pool]
                if avail:
                    probe_j = max(avail, key=lambda j: levs[j])
            elif policy == "DECIDE1_EXTRA_RANDOM":
                do_probe = True
                avail = [j for j in range(len(pool)) if j not in used_pool]
                if avail:
                    probe_j = rng.choice(avail)
            elif policy in ("FDOR_SELECTIVE", "RANDOM_PROBE_FALSIFY"):
                d_score, levs = ensure_envelope()
                in_explore = (
                    explore_band > 0.0
                    and (meta.tau - explore_band) < d_score <= meta.tau
                    and rng.random() < explore_prob
                )
                if d_score > meta.tau or in_explore:
                    do_probe = True
                    avail = [j for j in range(len(pool)) if j not in used_pool]
                    if avail:
                        if policy == "FDOR_SELECTIVE":
                            probe_j = max(avail, key=lambda j: levs[j])
                        else:
                            probe_j = rng.choice(avail)

            if do_probe and probe_j >= 0:
                falsify_triggered = True
                used_pool.add(probe_j)
                xp = pool[probe_j]
                yp = safe_eval(task["fn"], xp)
                labels += 1
                data.append((xp, yp))
                ops += len(members) + 1
                surv = [p for p in members if safe_eval(p.fn, xp) == yp]
                if not surv:
                    # MASQUERADE REFUTED!
                    falsify_refuted = True
                    members = try_expand()
                    # Disambiguate newly synthesized candidates if multiple remain
                    while labels < query_budget + 2 and members:
                        cls2, cops2 = behaviour_classes(members, check)
                        ops += cops2
                        if len(cls2) == 1:
                            break
                        j2, qops2 = choose_elim_query(members, check, pool, used_pool)
                        ops += qops2
                        if j2 < 0:
                            break
                        used_pool.add(j2)
                        xj2 = pool[j2]
                        yj2 = safe_eval(task["fn"], xj2)
                        labels += 1
                        data.append((xj2, yj2))
                        ops += len(members) + 1
                        members = [p for p in members if safe_eval(p.fn, xj2) == yj2]
                else:
                    members = surv

    # Final commitment check (abstain if empty or still ambiguous)
    committed = False
    chosen: Program | None = None
    if members:
        cls_f, cops_f = behaviour_classes(members, check)
        ops += cops_f
        if len(cls_f) == 1:
            # Pick minimum MDL representative
            chosen = min(members, key=lambda p: (p.mdl, p.name))
            committed = True

    # Hidden evaluation (ONLY for scoring, NEVER seen by scientist)
    correct = False
    wrong_accept = False
    if committed and chosen is not None:
        correct = all(safe_eval(chosen.fn, x) == y for x, y in task["hidden"])
        wrong_accept = not correct

    return {
        "task_id": task["task_id"],
        "domain": domain,
        "kind": task["kind"],
        "true_name": task["true_name"],
        "policy": policy,
        "committed": committed,
        "abstained": not committed,
        "correct": correct,
        "wrong_accept": wrong_accept,
        "chosen_name": chosen.name if chosen else None,
        "chosen_schema": chosen.schema if chosen else None,
        "chosen_origin": chosen.origin if chosen else None,
        "ops": ops,
        "labels": labels,
        "expanded": expanded,
        "falsify_triggered": falsify_triggered,
        "falsify_refuted": falsify_refuted,
        "degen_score": round(degen_score, 4),
        "env_stats": env_stats,
    }


# =============================================================================
# 8. Multi-Generation Recursive Evolution Engine (Selective Inheritance,
#    Strategic Forgetting, Governance Receipts & Meta-Policy Evolution)
# =============================================================================

@dataclass
class LineageState:
    generation: int
    ontology: list[Program]
    promoted_usage: dict[str, int]
    meta: MetaPolicy
    refuted_episodes: list[dict[str, float]] = field(default_factory=list)
    corrob_episodes: list[dict[str, float]] = field(default_factory=list)
    governance_receipts: list[dict[str, Any]] = field(default_factory=list)


def governance_gate_receipt(
    generation: int,
    action: str,
    proposal: dict[str, Any],
    approved: bool,
    reason: str,
) -> dict[str, Any]:
    """AGENT PROPOSES -> CAIN DECIDES -> ENFORCE -> LEDGER RECORDS."""
    rec = {
        "generation": generation,
        "action": action,
        "proposal": proposal,
        "decision": "ALLOW" if approved else "DENY",
        "reason": reason,
    }
    raw = json.dumps(rec, sort_keys=True, separators=(",", ":")).encode()
    rec["receipt_sha256"] = hashlib.sha256(raw).hexdigest()
    return rec


def evolve_generation(
    state: LineageState,
    train_results: list[dict[str, Any]],
    grammar_by_name: dict[str, Program],
    allow_inheritance: bool = True,
    allow_forgetting: bool = True,
    allow_meta_update: bool = True,
    allow_episodic_memory: bool = True,
    max_promoted: int = 8,
) -> tuple[LineageState, int]:
    """Update ontology (selective inheritance + strategic forgetting) and meta-policy.

    CRITICAL INTEGRITY RULE: Uses ONLY observable training telemetry (committed,
    expanded, falsify_triggered, falsify_refuted, degen_score, env_stats, chosen_name).
    NEVER reads `correct`, `wrong_accept`, or `hidden_eval`!
    """
    next_ont = list(state.ontology)
    usage = dict(state.promoted_usage)
    next_meta = state.meta.clone()
    receipts = list(state.governance_receipts)
    meta_ops = 0

    existing_names = {p.name for p in next_ont}
    base_names = {p.name for p in next_ont if p.origin == "base"}

    # 1. Track observable usage of already-promoted primitives (committed hits)
    for r in train_results:
        cn = r["chosen_name"]
        if cn and cn in usage:
            usage[cn] += 1

    # 2. Selective Inheritance: promote primitives discovered via synthesis >= 2 times
    if allow_inheritance:
        disc_counts: dict[str, int] = {}
        for r in train_results:
            if r["committed"] and r["expanded"] and r["chosen_name"] in grammar_by_name:
                cn = r["chosen_name"]
                disc_counts[cn] = disc_counts.get(cn, 0) + 1
        meta_ops += len(train_results)

        for cname, cnt in sorted(disc_counts.items(), key=lambda kv: (-kv[1], kv[0])):
            if cname in existing_names:
                continue
            min_hits = 2 if allow_forgetting else 1
            approved = cnt >= min_hits
            receipts.append(governance_gate_receipt(
                state.generation, "PROMOTE_PRIMITIVE",
                {"name": cname, "observable_hits": cnt, "min_hits": min_hits},
                approved, "recurring_utility" if approved else "single_use_rejected",
            ))
            if approved:
                src = grammar_by_name[cname]
                promoted = Program(src.name, src.domain, src.schema, src.mdl, src.fn, "promoted")
                next_ont.append(promoted)
                existing_names.add(cname)
                usage[cname] = cnt

        # 3. Strategic Forgetting: enforce ontology capacity cap by evicting lowest-utility promoted
        if allow_forgetting:
            promoted_only = [p for p in next_ont if p.name not in base_names]
            if len(promoted_only) > max_promoted:
                promoted_only.sort(key=lambda p: (usage.get(p.name, 0), -p.mdl, p.name))
                to_evict = {p.name for p in promoted_only[:len(promoted_only) - max_promoted]}
                next_ont = [p for p in next_ont if p.name not in to_evict]
                for en in sorted(to_evict):
                    receipts.append(governance_gate_receipt(
                        state.generation, "FORGET_PRIMITIVE",
                        {"name": en, "usage": usage.get(en, 0), "cap": max_promoted},
                        True, "capacity_eviction_lowest_utility",
                    ))
                    usage.pop(en, None)

    # 4. Episodic Falsification Memory (fixes Memorization-Blinds-Falsification Paradox!)
    new_ref = [dict(r["env_stats"]) for r in train_results if r["falsify_refuted"] and r["env_stats"]]
    new_cor = [
        dict(r["env_stats"]) for r in train_results
        if r["falsify_triggered"] and not r["falsify_refuted"]
        and r["chosen_origin"] == "base" and r["env_stats"]
    ]
    if allow_episodic_memory:
        ref_mem = (list(state.refuted_episodes) + new_ref)[-200:]
        cor_mem = (list(state.corrob_episodes) + new_cor)[-200:]
    else:
        ref_mem = new_ref
        cor_mem = new_cor

    # 5. Second-Order Meta-Policy Update (STRICTLY from observable telemetry!)
    if allow_meta_update:
        meta_ops += len(ref_mem) + len(cor_mem)

        if ref_mem or cor_mem:
            if ref_mem and cor_mem:
                mean_ref_col = sum(e["f_col"] for e in ref_mem) / len(ref_mem)
                mean_cor_col = sum(e["f_col"] for e in cor_mem) / len(cor_mem)
                mean_ref_comp = sum(e["f_comp"] for e in ref_mem) / len(ref_mem)
                mean_cor_comp = sum(e["f_comp"] for e in cor_mem) / len(cor_mem)
                mean_ref_sh = sum(e["f_shift"] for e in ref_mem) / len(ref_mem)
                mean_cor_sh = sum(e["f_shift"] for e in cor_mem) / len(cor_mem)

                # Weight each universal signal proportionally to its empirical positive lift
                # separating true refutations from corroborated false alarms
                g_col = max(0.05, (mean_ref_col - mean_cor_col) + 0.12)
                g_comp = max(0.05, (mean_ref_comp - mean_cor_comp) + 0.12)
                g_sh = max(0.05, (mean_ref_sh - mean_cor_sh) + 0.12)
                w_col_t = g_col / (g_col + g_comp + g_sh)
                w_comp_t = g_comp / (g_col + g_comp + g_sh)
                w_sh_t = g_sh / (g_col + g_comp + g_sh)
                next_meta.w_col = 0.5 * next_meta.w_col + 0.5 * w_col_t
                next_meta.w_comp = 0.5 * next_meta.w_comp + 0.5 * w_comp_t
                next_meta.w_shift = 0.5 * next_meta.w_shift + 0.5 * w_sh_t
                tot = next_meta.w_col + next_meta.w_comp + next_meta.w_shift
                next_meta.w_col /= tot
                next_meta.w_comp /= tot
                next_meta.w_shift /= tot

                def _re_degen(es: dict[str, float]) -> float:
                    return (next_meta.w_col * es["f_col"]
                            + next_meta.w_comp * es["f_comp"]
                            + next_meta.w_shift * es["f_shift"])

                ref_scores = [_re_degen(e) for e in ref_mem]
                cor_scores = [_re_degen(e) for e in cor_mem]
                # Cost-sensitive ERM over tau grid: missing a masquerade costs 4x a false-alarm probe,
                # normalized by class count so class imbalance does not bias tau.
                best_tau, best_loss = next_meta.tau, 1e9
                for k in range(3, 30):
                    cand_tau = k * 0.015
                    miss_rate = sum(1 for s in ref_scores if s <= cand_tau) / len(ref_scores)
                    fa_rate = sum(1 for s in cor_scores if s > cand_tau) / len(cor_scores)
                    # Gentle margin bias (-0.015) for safety below lowest observed refutation
                    loss = 3.5 * miss_rate + 1.0 * fa_rate
                    meta_ops += len(ref_scores) + len(cor_scores)
                    if loss < best_loss:
                        best_loss, best_tau = loss, cand_tau
                # Safety margin below empirical optimum (0.015) so borderline novel masquerades are caught
                target_tau = max(0.06, best_tau - 0.015)
                next_meta.tau = 0.4 * next_meta.tau + 0.6 * target_tau
            elif ref_mem and not cor_mem:
                next_meta.tau = max(0.08, next_meta.tau - 0.03)
            elif cor_mem and not ref_mem:
                next_meta.tau = min(0.50, next_meta.tau + 0.04)

            receipts.append(governance_gate_receipt(
                state.generation, "UPDATE_FALSIFY_META",
                {"n_refuted_mem": len(ref_mem), "n_corrob_mem": len(cor_mem),
                 "episodic_memory": allow_episodic_memory,
                 "new_tau": round(next_meta.tau, 4),
                 "new_weights": [round(next_meta.w_col, 4), round(next_meta.w_comp, 4), round(next_meta.w_shift, 4)]},
                True, "observable_falsification_erm_update",
            ))

        # (b) Update compositional schema search prior from observable synthesis discoveries
        schema_hits: dict[str, int] = {}
        for r in train_results:
            if r["committed"] and r["expanded"] and r["chosen_schema"] in next_meta.schema_weights:
                sc = r["chosen_schema"]
                schema_hits[sc] = schema_hits.get(sc, 0) + 1
        if schema_hits:
            total_hits = sum(schema_hits.values())
            for sc in next_meta.schema_weights:
                emp = (schema_hits.get(sc, 0) + 0.5) / (total_hits + 0.5 * len(next_meta.schema_weights))
                next_meta.schema_weights[sc] = 0.5 * next_meta.schema_weights[sc] + 0.5 * (emp * len(next_meta.schema_weights))
            receipts.append(governance_gate_receipt(
                state.generation, "UPDATE_SYNTH_PRIOR",
                {"schema_hits": schema_hits, "new_weights": next_meta.to_dict()["schema_weights"]},
                True, "observable_synthesis_yield_update",
            ))

    return LineageState(
        generation=state.generation + 1,
        ontology=next_ont,
        promoted_usage=usage,
        meta=next_meta,
        refuted_episodes=ref_mem,
        corrob_episodes=cor_mem,
        governance_receipts=receipts,
    ), meta_ops
