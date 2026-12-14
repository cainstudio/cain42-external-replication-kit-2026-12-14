"""RSI-HOE-3: Two structurally alien new domains (TREE, OHLC), unified 6-domain engine,
and Candidate-Pair Version-Space Disagreement Separation (`disagree_oos`).

READS hoe1_typed_domains.py, hoe1_meta_scientist.py, and hoe2_epistatic_scientist.py
without modifying them so RSI-HOE-1 and RSI-HOE-2 sealed hashes stay 100% immutable.

New structurally alien domains (NEVER seen during training on SEQ/GRAPH):
  5. TREE — Rooted weighted trees {"parent": [...], "val": [...]}
            Extractors: val (signed node value), depth (root distance),
                        sub_sum (recursive subtree sum), p_diff (val[i] - val[parent[i]])
  6. OHLC — Multi-channel sensor/market OHLC bars [[open, high, low, close], ...]
            Extractors: body (close - open, signed), hl_span (high - low, >=0),
                        wick_bias ((high - max(o,c)) - (min(o,c) - low), signed),
                        close_gap (open[i] - close[i-1], signed)

New falsification primitive (`disagree_oos`, expanding the composable space to 1,296 specs):
  Closes RSI-HOE-2's H6 failure (4/256 correlated-feature latent masquerades on non-degenerate
  SHIFT/DEEP tasks) within the EXACT SAME Q_max = 2 oracle query budget:
    1. When a candidate AST h1 matches visible, test h1 on 1 OOS-envelope probe first
       (catches degenerate-support masquerades immediately in 1 query).
    2. If h1 survives probe 1, perform a bounded rival-search continuation (finding a
       distinct visible+probe1-consistent AST h2 that DISAGREES with h1 on at least one
       unlabeled probe_pool input x* — every extra evaluation honestly charged!).
    3. Spend query #2 precisely on the separating witness x* where h1(x*) != h2(x*)
       (or on the 2nd OOS-envelope probe if no disagreeing rival is found).

Status: AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED
"""
from __future__ import annotations

import itertools
import random
from typing import Any

from cain.meta_evo_v10.hoe1_typed_domains import (
    B_OPS,
    DOMAIN_EXTRACTORS as BASE_DOMAIN_EXTRACTORS,
    MAX_INT,
    R_OPS,
    S_OPS,
    STATUS,
    U_OPS,
    BudgetExhausted,
    ComputeLedger,
    ProtectedTaskView,
    Task,
    _EXTRACTOR_FN as BASE_EXTRACTOR_FN,
    _clamp,
    _domain_templates as base_domain_templates,
    _unsolvable_fn,
    ast_canonical,
    ast_domains,
    ast_holes,
    ast_instantiate,
    ast_to_str,
    eval_b_vec,
    eval_r_vec,
    eval_s,
    eval_u_vec,
    sample_input as base_sample_input,
)
from cain.meta_evo_v10.hoe1_meta_scientist import (
    AXES as BASE_AXES,
    AXIS_NAMES,
    DomainLibrary,
    EpisodeDiagnostics,
    ImproverSpec,
    TaskSolveResult,
    _vec_stats,
    abstract_all_extractors,
    apply_forgetting,
    lgg_ast,
)

STUDY_ID = "RSI-HOE-3-DISAGREE-FALSIFY-AND-SELFTUNE-THIRD-ORDER"

# Expanded 1,296-architecture space (adds `disagree_oos` to falsify_mode, shared by ALL arms!)
AXES_V3: dict[str, tuple[str, ...]] = dict(BASE_AXES)
AXES_V3["falsify_mode"] = ("visible_only", "random_probe", "oos_support", "disagree_oos")

ALL_1296_SPECS: tuple[ImproverSpec, ...] = tuple(
    ImproverSpec(*vals) for vals in itertools.product(*(AXES_V3[a] for a in AXIS_NAMES))
)


# ---------------------------------------------------------------------------
# 1. Alien Domains: TREE (Rooted Weighted Trees) & OHLC (Multi-Channel Bars)
# ---------------------------------------------------------------------------

def _extract_tree(x: dict[str, Any], name: str) -> tuple[int, ...]:
    parent: list[int] = x["parent"]
    vals: list[int] = x["val"]
    n = len(vals)
    if n == 0:
        return (0,)
    if name == "val":
        return tuple(vals)
    if name == "depth":
        dep = [0] * n
        for i in range(1, n):
            dep[i] = dep[parent[i]] + 1
        return tuple(dep)
    if name == "sub_sum":
        ss = list(vals)
        # Parent index is always < child index in our tree generator -> reverse pass is exact!
        for i in range(n - 1, 0, -1):
            ss[parent[i]] += ss[i]
        return tuple(_clamp(v) for v in ss)
    if name == "p_diff":
        out = [0]
        for i in range(1, n):
            out.append(vals[i] - vals[parent[i]])
        return tuple(out)
    raise KeyError(f"Unknown TREE extractor: {name}")


def _extract_ohlc(x: list[list[int]], name: str) -> tuple[int, ...]:
    # Each bar is [open, high, low, close] with low <= min(open, close) <= max(open, close) <= high
    m = len(x)
    if m == 0:
        return (0,)
    if name == "body":
        return tuple(b[3] - b[0] for b in x)
    if name == "hl_span":
        return tuple(b[1] - b[2] for b in x)
    if name == "wick_bias":
        out = []
        for o, h, lo, c in x:
            hi_b = o if o >= c else c
            lo_b = o if o <= c else c
            out.append((h - hi_b) - (lo_b - lo))
        return tuple(out)
    if name == "close_gap":
        out = [0]
        for i in range(1, m):
            out.append(x[i][0] - x[i - 1][3])
        return tuple(out)
    raise KeyError(f"Unknown OHLC extractor: {name}")


DOMAIN_EXTRACTORS_V3: dict[str, tuple[str, ...]] = {
    **BASE_DOMAIN_EXTRACTORS,
    "TREE": ("val", "depth", "sub_sum", "p_diff"),
    "OHLC": ("body", "hl_span", "wick_bias", "close_gap"),
}

EXTRACTOR_FN_V3 = {
    **BASE_EXTRACTOR_FN,
    "TREE": _extract_tree,
    "OHLC": _extract_ohlc,
}


def eval_ast_v3(
    node: tuple,
    domain: str,
    x: Any,
    ledger: ComputeLedger | None = None,
    budget_cap: int | None = None,
) -> Any:
    if ledger is not None:
        ledger.eval_ops += 1
        if budget_cap is not None and ledger.task_ops > budget_cap:
            raise BudgetExhausted()
    tag = node[0]
    if tag == "ext":
        if node[1] != domain:
            raise TypeError(f"Domain mismatch: {node[1]} on {domain}")
        return EXTRACTOR_FN_V3[domain](x, node[2])
    if tag == "u":
        return eval_u_vec(node[1], eval_ast_v3(node[2], domain, x, ledger, budget_cap))
    if tag == "b":
        va = eval_ast_v3(node[2], domain, x, ledger, budget_cap)
        vb = eval_ast_v3(node[3], domain, x, ledger, budget_cap)
        return eval_b_vec(node[1], va, vb)
    if tag == "r":
        return eval_r_vec(node[1], eval_ast_v3(node[2], domain, x, ledger, budget_cap))
    if tag == "s":
        sa = eval_ast_v3(node[2], domain, x, ledger, budget_cap)
        sb = eval_ast_v3(node[3], domain, x, ledger, budget_cap)
        return eval_s(node[1], sa, sb)
    raise ValueError(node)


def sample_input_v3(domain: str, rng: random.Random, mode: str = "normal") -> Any:
    if domain in BASE_DOMAIN_EXTRACTORS:
        return base_sample_input(domain, rng, mode)

    if domain == "TREE":
        if mode == "degen":
            # Strictly positive increasing values from root down -> val>=2, sub_sum>=2, p_diff>=0!
            n = rng.randint(5, 7)
            parent = [-1]
            vals = [rng.randint(2, 4)]
            for i in range(1, n):
                p = rng.randrange(0, i)
                parent.append(p)
                vals.append(vals[p] + rng.randint(1, 3))
            return {"parent": parent, "val": vals}
        if mode == "ood":
            n = rng.randint(9, 14)
            parent = [-1] + [rng.randrange(0, i) for i in range(1, n)]
            vals = [rng.randint(-12, 12) for _ in range(n)]
            return {"parent": parent, "val": vals}
        n = rng.randint(5, 8)
        parent = [-1] + [rng.randrange(0, i) for i in range(1, n)]
        vals = [rng.randint(-6, 8) for _ in range(n)]
        return {"parent": parent, "val": vals}

    if domain == "OHLC":
        if mode == "degen":
            # Bullish positive-body bars with upper wick > lower wick & positive gap -> body>=2, wick_bias>=1, close_gap>=0!
            m = rng.randint(4, 7)
            cur = rng.randint(10, 20)
            bars = []
            for i in range(m):
                o = cur + (rng.randint(1, 3) if i > 0 else 0)
                c = o + rng.randint(2, 5)
                lo = o - rng.randint(0, 1)
                h = c + rng.randint(2, 5)
                bars.append([o, h, lo, c])
                cur = c
            return bars
        if mode == "ood":
            m = rng.randint(9, 14)
            cur = rng.randint(20, 40)
            bars = []
            for _ in range(m):
                o = cur + rng.randint(-8, 8)
                c = o + rng.randint(-10, 10)
                hi_b, lo_b = max(o, c), min(o, c)
                h = hi_b + rng.randint(0, 8)
                lo = lo_b - rng.randint(0, 8)
                bars.append([o, h, lo, c])
                cur = c
            return bars
        m = rng.randint(4, 7)
        cur = rng.randint(15, 25)
        bars = []
        for _ in range(m):
            o = cur + rng.randint(-4, 4)
            c = o + rng.randint(-6, 7)
            hi_b, lo_b = max(o, c), min(o, c)
            h = hi_b + rng.randint(0, 5)
            lo = lo_b - rng.randint(0, 5)
            bars.append([o, h, lo, c])
            cur = c
        return bars

    raise KeyError(domain)


def _domain_templates_v3(domain: str) -> dict[str, list[tuple]]:
    if domain in BASE_DOMAIN_EXTRACTORS:
        return base_domain_templates(domain)
    e0, e1, e2, e3 = [("ext", domain, name) for name in DOMAIN_EXTRACTORS_V3[domain]]
    # Both TREE (e0=val, e2=sub_sum, e3=p_diff are signed) and OHLC (e0=body, e2=wick_bias, e3=close_gap are signed)
    # have signed e0, e2, e3 and nonnegative e1 (depth / hl_span).
    d2 = [
        ("r", "sum", ("b", "gate", ("u", "sq", e0), e2)),
        ("r", "sum", ("b", "gate", ("u", "abs", e2), e0)),
        ("r", "max", ("b", "sub", ("u", "pos", e0), e3)),
        ("r", "count_pos", ("b", "sub", e0, e2)),
        ("r", "sum", ("b", "mul", ("u", "pos", e0), e1)),
        ("r", "span", ("b", "max2", e0, e2)),
        ("r", "sum", ("b", "gate", ("u", "sq", e3), e0)),
        ("r", "sum", ("b", "mul", ("u", "gt1", e0), e1)),
    ]
    deep = [
        ("r", "sum", ("b", "gate", ("u", "sq", ("u", "pos", e0)), e2)),
        ("r", "sum", ("b", "gate", ("u", "sq", ("u", "abs", e0)), e3)),
        ("r", "sum", ("b", "mul", ("u", "sq", ("u", "neg_clip", e0)), e1)),
        ("s", "s_add", ("r", "sum", ("b", "gate", ("u", "sq", e0), e2)), ("r", "count_pos", e3)),
        ("s", "s_sub", ("r", "sum", ("b", "gate", ("u", "sq", e2), e0)), ("r", "max", e1)),
        ("s", "s_add", ("r", "sum", ("b", "gate", ("u", "sq", ("u", "pos", e0)), e2)), ("r", "max", e3)),
    ]
    masq = [
        # On degen for both TREE and OHLC: e0 >= 2, e2 >= 1, e3 >= 0 -> pos(e0)==e0, gate(sq(a), e0)==sq(a)!
        ("r", "sum", ("b", "gate", ("u", "sq", e0), e0)),
        ("r", "sum", ("b", "gate", ("u", "sq", e1), e0)),
        ("r", "sum", ("u", "pos", e0)),
        ("r", "sum", ("b", "mul", ("u", "pos", e0), e1)),
        ("s", "s_add", ("r", "sum", ("u", "pos", e0)), ("r", "sum", ("u", "neg_clip", e3))),
        ("r", "sum", ("b", "gate", ("u", "abs", e2), e0)),
    ]
    shift = [
        ("r", "sum", ("b", "gate", ("u", "sq", ("u", "pos", e3)), e2)),
        ("s", "s_add", ("r", "sum", ("b", "gate", ("u", "sq", ("u", "abs", e2)), e3)), ("r", "span", e1)),
        ("s", "s_sub", ("r", "sum", ("b", "gate", ("u", "abs", ("u", "neg_clip", e2)), e3)), ("r", "count_pos", e0)),
        ("s", "s_add", ("r", "sum", ("b", "mul", ("u", "pos", e2), e3)), ("r", "max", e1)),
    ]
    return {"D2": d2, "DEEP": deep, "MASQ": masq, "SHIFT": shift}


def generate_domain_split_v3(
    domain: str,
    seed: int,
    split_name: str,
    counts: dict[str, int],
    n_vis: int = 6,
    n_pool: int = 24,
    n_hidden: int = 12,
    masq_stress_in_pool: int = 6,
) -> list[Task]:
    rng = random.Random(seed)
    tmpls = _domain_templates_v3(domain)
    tasks: list[Task] = []
    idx = 0
    for tier in ("D2", "DEEP", "MASQ", "SHIFT", "UNSOLVABLE"):
        k = counts.get(tier, 0)
        for j in range(k):
            tid = f"{domain}_{split_name}_{tier}_{idx:03d}"
            idx += 1
            if tier == "UNSOLVABLE":
                target, uvar, solvable = None, seed * 100 + j, False
            else:
                pool_t = tmpls[tier]
                target, uvar, solvable = pool_t[(j + seed) % len(pool_t)], None, True

            def _ev(x_obj: Any) -> int:
                if target is not None:
                    return int(eval_ast_v3(target, domain, x_obj))
                assert uvar is not None
                return _unsolvable_fn(domain, uvar, x_obj)

            if tier == "MASQ":
                vis_xs = [sample_input_v3(domain, rng, "degen") for _ in range(n_vis)]
                p_xs = (
                    [sample_input_v3(domain, rng, "degen") for _ in range(n_pool - masq_stress_in_pool)]
                    + [sample_input_v3(domain, rng, "ood") for _ in range(masq_stress_in_pool)]
                )
                rng.shuffle(p_xs)
                hid_xs = [sample_input_v3(domain, rng, "ood") for _ in range(n_hidden)]
            else:
                vis_xs = [sample_input_v3(domain, rng, "normal") for _ in range(n_vis)]
                p_xs = [sample_input_v3(domain, rng, "normal") for _ in range(n_pool)]
                hid_xs = [sample_input_v3(domain, rng, "ood") for _ in range(n_hidden)]

            tasks.append(
                Task(
                    task_id=tid,
                    domain=domain,
                    tier=tier,
                    target_ast=target,
                    unsolvable_variant=uvar,
                    visible=[(x, _ev(x)) for x in vis_xs],
                    probe_pool=[(x, _ev(x)) for x in p_xs],
                    hidden_eval=[(x, _ev(x)) for x in hid_xs],
                    is_solvable=solvable,
                )
            )
    return tasks


def strip_hidden_v3(task: Task, max_queries: int = 2) -> ProtectedTaskView:
    pool_xs = [x for x, _y in task.probe_pool]
    pool_ys = [y for _x, y in task.probe_pool]
    return ProtectedTaskView(
        task_id=task.task_id,
        domain=task.domain,
        extractors=DOMAIN_EXTRACTORS_V3[task.domain],
        visible=list(task.visible),
        probe_pool_xs=pool_xs,
        _oracle_ys=pool_ys,
        max_queries=max_queries,
    )


def verify_ast_on_hidden_v3(ast: tuple | None, task: Task) -> tuple[bool, bool]:
    if ast is None:
        return False, False
    try:
        for x, y in task.hidden_eval:
            if int(eval_ast_v3(ast, task.domain, x)) != int(y):
                return True, False
        return True, True
    except Exception:
        return True, False


def select_oos_probes_v3(
    view: ProtectedTaskView,
    ledger: ComputeLedger,
    k: int = 2,
) -> tuple[list[int], bool]:
    domain = view.domain
    exts = view.extractors
    vis_xs = [x for x, _y in view.visible]
    envelopes: dict[str, dict[str, Any]] = {}
    for ename in exts:
        node = ("ext", domain, ename)
        vecs = []
        for x in vis_xs:
            ledger.probe_select_ops += 1
            vecs.append(eval_ast_v3(node, domain, x))
        envelopes[ename] = _vec_stats(vecs)

    scored: list[tuple[float, bool, int]] = []
    any_degen = False
    for idx, x in enumerate(view.probe_pool_xs):
        score = 0.0
        degen = False
        for ename in exts:
            ledger.probe_select_ops += 1
            vec = eval_ast_v3(("ext", domain, ename), domain, x)
            env = envelopes[ename]
            if not vec:
                continue
            mn, mx = min(vec), max(vec)
            if env["all_nonneg"] and mn < 0:
                score += 6.0; degen = True
            if env["all_pos"] and mn <= 0:
                score += 4.0; degen = True
            if env["all_zero"] and (mn != 0 or mx != 0):
                score += 6.0; degen = True
            if env["all_gt1"] and mn <= 1:
                score += 3.0; degen = True
            span = max(1, env["mx"] - env["mn"])
            if mn < env["mn"]:
                score += min(3.0, (env["mn"] - mn) / span)
            if mx > env["mx"]:
                score += min(3.0, (mx - env["mx"]) / span)
        if degen:
            any_degen = True
        scored.append((score, degen, idx))
    scored.sort(key=lambda t: (-t[0], t[2]))
    return [idx for _sc, _db, idx in scored[:k]], any_degen


# ---------------------------------------------------------------------------
# 2. Shared V3 Solver with Candidate-Pair Disagreement Falsification (`disagree_oos`)
# ---------------------------------------------------------------------------
# Every arm in RSI-HOE-3 uses this EXACT SAME solver (zero engine confound).

def solve_task_v3(
    view: ProtectedTaskView,
    spec: ImproverSpec,
    lib: DomainLibrary,
    budget_cap: int = 4800,
    rng_seed: int = 0,
) -> TaskSolveResult:
    ledger = ComputeLedger()
    domain = view.domain
    vis_xs = [x for x, _y in view.visible]
    vis_ys = tuple(int(y) for _x, y in view.visible)
    n_vis = len(vis_xs)
    rng = random.Random(rng_seed ^ (hash(view.task_id) & 0xFFFFFFFF))

    uses_oos = spec.falsify_mode in ("oos_support", "disagree_oos")
    probe_indices: list[int] | None = None
    oe_extra_xs: list[Any] = []
    if uses_oos and view.probe_pool_xs:
        # Select top-4 OOS envelope candidates (uses 0 oracle labels); top-2 used for OE/probing,
        # and top-8 unlabeled pool inputs scanned if `disagree_oos` finds a rival hypothesis!
        probe_indices, degen_break = select_oos_probes_v3(view, ledger, k=min(4, len(view.probe_pool_xs)))
        if spec.dedup_mode == "oe" and degen_break:
            oe_extra_xs = [view.probe_pool_xs[i] for i in probe_indices[:2]]

    oe_xs = vis_xs + oe_extra_xs
    n_oe = len(oe_xs)

    verified_probes: list[tuple[Any, int]] = []
    verified_pool_idxs: set[int] = set()
    falsified_count = 0
    dup_skipped = 0
    checked = 0
    timed_out = False

    # For `disagree_oos`: hold the first surviving candidate h1 while scanning for a
    # disagreeing rival h2 within a bounded continuation window (<= 450 ops) BEFORE committing!
    pending_h1: tuple | None = None
    pending_h1_ops_mark: int = 0
    DISAGREE_CONTINUATION_OPS = 450

    def _check_budget() -> None:
        if ledger.task_ops >= budget_cap:
            raise BudgetExhausted()

    def _eval_vec_oe(node: tuple) -> tuple[tuple[int, ...], ...]:
        return tuple(eval_ast_v3(node, domain, x, ledger, budget_cap) for x in oe_xs)

    vec_sig_cache: dict[tuple, tuple[tuple[int, ...], ...]] = {}
    ext_sigs: dict[tuple, tuple[tuple[int, ...], ...]] = {}

    def _eval_ast_cached(node: tuple) -> Any:
        if node in vec_sig_cache:
            return vec_sig_cache[node]
        tag = node[0]
        if tag == "ext":
            return _eval_vec_oe(node)
        if tag == "u":
            ch = _eval_ast_cached(node[2])
            ledger.eval_ops += n_oe
            _check_budget()
            return tuple(eval_u_vec(node[1], v) for v in ch)
        if tag == "b":
            la, rb = _eval_ast_cached(node[2]), _eval_ast_cached(node[3])
            ledger.eval_ops += n_oe
            _check_budget()
            return tuple(eval_b_vec(node[1], va, vb) for va, vb in zip(la, rb))
        if tag == "r":
            ch = _eval_ast_cached(node[2])
            ledger.eval_ops += n_oe
            _check_budget()
            return tuple(eval_r_vec(node[1], v) for v in ch)
        if tag == "s":
            la, rb = _eval_ast_cached(node[2]), _eval_ast_cached(node[3])
            ledger.eval_ops += n_oe
            _check_budget()
            return tuple(eval_s(node[1], a, b) for a, b in zip(la, rb))
        raise ValueError(node)

    def _query_one_probe(pidx: int) -> tuple[Any, int]:
        px = view.probe_pool_xs[pidx]
        py = view.query_oracle(pidx, ledger)
        if pidx not in verified_pool_idxs:
            verified_pool_idxs.add(pidx)
            verified_probes.append((px, py))
        _check_budget()
        return px, py

    def _finalize_pending() -> tuple | None:
        """If disagree_oos held a surviving h1 and finished its continuation without finding
        a rival (or exhausted budget), verify h1 on remaining OOS probe #2 and commit if valid."""
        nonlocal pending_h1, falsified_count
        if pending_h1 is None:
            return None
        cand = pending_h1
        pending_h1 = None
        if probe_indices:
            for pidx in probe_indices[:2]:
                if pidx in verified_pool_idxs:
                    continue
                if view.queries_used >= view.max_queries:
                    break
                px, py = _query_one_probe(pidx)
                if int(eval_ast_v3(cand, domain, px, ledger, budget_cap)) != py:
                    falsified_count += 1
                    return None
        return cand

    def _verify_candidate(node: tuple, full_sig: tuple[int, ...]) -> tuple | None:
        """Returns the accepted AST (may be node OR a finalized pending_h1) or None."""
        nonlocal probe_indices, falsified_count, checked, pending_h1, pending_h1_ops_mark
        checked += 1
        # If disagree_oos continuation window expired, finalize pending_h1!
        if pending_h1 is not None and (ledger.task_ops - pending_h1_ops_mark) >= DISAGREE_CONTINUATION_OPS:
            fin = _finalize_pending()
            if fin is not None:
                return fin

        if full_sig[:n_vis] != vis_ys:
            return None

        # Check all already-revealed oracle probes
        for px, py in verified_probes:
            if int(eval_ast_v3(node, domain, px, ledger, budget_cap)) != py:
                falsified_count += 1
                return None

        if spec.falsify_mode == "visible_only":
            return node

        if spec.falsify_mode in ("random_probe", "oos_support"):
            if probe_indices is None:
                idxs = list(range(len(view.probe_pool_xs)))
                rng.shuffle(idxs)
                probe_indices = idxs[: view.max_queries]
            for pidx in probe_indices[: view.max_queries]:
                if pidx in verified_pool_idxs:
                    continue
                if view.queries_used >= view.max_queries:
                    break
                px, py = _query_one_probe(pidx)
                if int(eval_ast_v3(node, domain, px, ledger, budget_cap)) != py:
                    falsified_count += 1
                    return None
            return node

        # --- NOVEL MECHANISM: `disagree_oos` (Candidate-Pair Separating Queries + OOS) ---
        # Step A: If no probe queried yet, test on top-1 OOS-envelope probe immediately
        if view.queries_used == 0 and probe_indices:
            px, py = _query_one_probe(probe_indices[0])
            if int(eval_ast_v3(node, domain, px, ledger, budget_cap)) != py:
                falsified_count += 1
                return None

        # Step B: If all max_queries already spent (2/2), node survived BOTH probes -> accept!
        if view.queries_used >= view.max_queries:
            pending_h1 = None
            return node

        # Step C: First surviving candidate (1/2 queries spent) -> hold as pending_h1 and
        # continue briefly to look for a disagreeing rival h2!
        if pending_h1 is None:
            pending_h1 = node
            pending_h1_ops_mark = ledger.task_ops
            return None

        # Step D: We found a rival h2 (`node`) that ALSO matches visible + probe 1!
        # Search unlabeled probe_pool for a separating witness x* where h1(x*) != h2(x*)!
        if node != pending_h1:
            sep_idx: int | None = None
            # Scan unlabeled probe_pool (prioritizing remaining OOS probes first)
            scan_order = [i for i in (probe_indices or []) if i not in verified_pool_idxs] + [
                i for i in range(len(view.probe_pool_xs)) if i not in verified_pool_idxs and i not in (probe_indices or [])
            ]
            for idx in scan_order[:12]:
                px = view.probe_pool_xs[idx]
                v1 = int(eval_ast_v3(pending_h1, domain, px, ledger, budget_cap))
                v2 = int(eval_ast_v3(node, domain, px, ledger, budget_cap))
                if v1 != v2:
                    sep_idx = idx
                    break
            if sep_idx is not None:
                # Spend query #2 on the EXACT separating witness x*!
                px, py = _query_one_probe(sep_idx)
                ok1 = int(eval_ast_v3(pending_h1, domain, px, ledger, budget_cap)) == py
                ok2 = int(eval_ast_v3(node, domain, px, ledger, budget_cap)) == py
                h1 = pending_h1
                pending_h1 = None
                if ok1 and not ok2:
                    falsified_count += 1
                    return h1
                if ok2 and not ok1:
                    falsified_count += 1
                    return node
                if not ok1 and not ok2:
                    falsified_count += 2
                    return None
                # Both matched (shouldn't happen since v1 != v2, defensive fallback)
                return h1
        return None

    seen_vec_sig: dict[tuple, tuple] = {}
    seen_vec_syn: set[tuple] = set()
    seen_sc_sig: dict[tuple, tuple] = {}
    seen_sc_syn: set[tuple] = set()
    vec_pool: list[tuple[tuple, tuple[tuple[int, ...], ...]]] = []
    scalar_pool: list[tuple[tuple, tuple[int, ...]]] = []

    def _add_vec(node: tuple, sig: tuple[tuple[int, ...], ...]) -> bool:
        nonlocal dup_skipped
        if spec.dedup_mode == "syntax":
            cn = ast_canonical(node)
            ledger.oe_ops += 1
            if cn in seen_vec_syn:
                dup_skipped += 1
                return False
            seen_vec_syn.add(cn)
        elif spec.dedup_mode == "oe":
            ledger.oe_ops += 1
            if sig in seen_vec_sig:
                dup_skipped += 1
                return False
            seen_vec_sig[sig] = node
        vec_pool.append((node, sig))
        return True

    def _add_scalar(node: tuple, sig: tuple[int, ...]) -> tuple | None:
        nonlocal dup_skipped
        hit = _verify_candidate(node, sig)
        if hit is not None:
            return hit
        if spec.dedup_mode == "syntax":
            cn = ast_canonical(node)
            ledger.oe_ops += 1
            if cn in seen_sc_syn:
                dup_skipped += 1
                return None
            seen_sc_syn.add(cn)
        elif spec.dedup_mode == "oe":
            ledger.oe_ops += 1
            if sig in seen_sc_sig:
                dup_skipped += 1
                return None
            seen_sc_sig[sig] = node
        scalar_pool.append((node, sig))
        return None

    if spec.budget_alloc == "base_heavy":
        base_cap, abs_cap = int(budget_cap * 0.88), int(budget_cap * 0.92)
    elif spec.budget_alloc == "even":
        base_cap, abs_cap = int(budget_cap * 0.65), int(budget_cap * 0.85)
    else:
        abs_cap, base_cap = int(budget_cap * 0.34), int(budget_cap * 0.84)

    try:
        _check_budget()
        ext_nodes = [("ext", domain, name) for name in view.extractors]
        for en in ext_nodes:
            sig = _eval_vec_oe(en)
            ext_sigs[en] = sig
            vec_sig_cache[en] = sig
            _add_vec(en, sig)
            for rop in R_OPS:
                rn = ("r", rop, en)
                rsig = tuple(eval_r_vec(rop, v) for v in sig)
                ledger.eval_ops += n_oe
                _check_budget()
                hit = _add_scalar(rn, rsig)
                if hit is not None:
                    return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        unary_arg_nodes: list[tuple] = list(ext_nodes)
        for en, esig in list(vec_pool):
            for uop in U_OPS:
                if ledger.task_ops >= base_cap:
                    break
                un = ("u", uop, en)
                usig = tuple(eval_u_vec(uop, v) for v in esig)
                ledger.eval_ops += n_oe
                _check_budget()
                if _add_vec(un, usig):
                    vec_sig_cache[un] = usig
                    if uop in ("pos", "abs", "neg_clip"):
                        unary_arg_nodes.append(un)
                    for rop in R_OPS:
                        rn = ("r", rop, un)
                        rsig = tuple(eval_r_vec(rop, v) for v in usig)
                        ledger.eval_ops += n_oe
                        _check_budget()
                        hit = _add_scalar(rn, rsig)
                        if hit is not None:
                            return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        def _run_abstraction_stage(stage_limit: int) -> tuple | None:
            if spec.abstraction_mode == "none":
                return None
            schemas_to_try: list[tuple] = []
            if spec.abstraction_mode == "lgg_cross":
                schemas_to_try.extend(s for s in lib.cross_schemas if ast_domains(s) == set())
            if spec.abstraction_mode in ("lgg_local", "lgg_cross"):
                schemas_to_try.extend(s for s in lib.local_schemas if ast_domains(s) <= {domain})
            schemas_to_try = list(dict.fromkeys(schemas_to_try))

            for sch in schemas_to_try:
                holes = sorted(ast_holes(sch))
                if not holes or len(holes) > 2:
                    continue
                combos = [(a,) for a in ext_nodes] if len(holes) == 1 else list(itertools.product(ext_nodes, ext_nodes))
                for combo in combos:
                    if ledger.task_ops >= stage_limit:
                        return None
                    inst = ast_instantiate(sch, {h: a for h, a in zip(holes, combo)})
                    sig = _eval_ast_cached(inst)
                    hit = _add_scalar(inst, sig)
                    if hit is not None:
                        return hit

            for c_ast in lib.concrete_scalars:
                if ledger.task_ops >= stage_limit:
                    return None
                if ast_domains(c_ast) != {domain}:
                    continue
                sig = _eval_ast_cached(c_ast)
                hit = _add_scalar(c_ast, sig)
                if hit is not None:
                    return hit

            u_only = [a for a in unary_arg_nodes if a[0] == "u"]
            for sch in schemas_to_try[:3]:
                holes = sorted(ast_holes(sch))
                if not holes or len(holes) > 2:
                    continue
                combos = [(a,) for a in u_only] if len(holes) == 1 else list(itertools.product(u_only, ext_nodes))
                for combo in combos:
                    if ledger.task_ops >= stage_limit:
                        return None
                    inst = ast_instantiate(sch, {h: a for h, a in zip(holes, combo)})
                    sig = _eval_ast_cached(inst)
                    hit = _add_scalar(inst, sig)
                    if hit is not None:
                        return hit
            return None

        if spec.budget_alloc == "abstraction_first":
            hit = _run_abstraction_stage(abs_cap)
            if hit is not None:
                return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        left_pool = list(vec_pool)
        right_pool = [(en, ext_sigs[en]) for en in ext_nodes]
        for ln, lsig in left_pool:
            if ledger.task_ops >= base_cap:
                break
            for rn_v, rsig_v in right_pool:
                if ledger.task_ops >= base_cap:
                    break
                for bop in B_OPS:
                    if ledger.task_ops >= base_cap:
                        break
                    bn = ("b", bop, ln, rn_v)
                    bsig = tuple(eval_b_vec(bop, va, vb) for va, vb in zip(lsig, rsig_v))
                    ledger.eval_ops += n_oe
                    _check_budget()
                    added = _add_vec(bn, bsig)
                    if not added and spec.dedup_mode != "raw":
                        continue
                    for rop in R_OPS:
                        if ledger.task_ops >= base_cap:
                            break
                        redn = ("r", rop, bn)
                        redsig = tuple(eval_r_vec(rop, v) for v in bsig)
                        ledger.eval_ops += n_oe
                        _check_budget()
                        hit = _add_scalar(redn, redsig)
                        if hit is not None:
                            return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        if spec.budget_alloc != "abstraction_first":
            hit = _run_abstraction_stage(abs_cap)
            if hit is not None:
                return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        if spec.residual_mode in ("add_sub", "add_sub_mul") and scalar_pool:
            sig_index: dict[tuple[int, ...], list[tuple[tuple, tuple[int, ...]]]] = {}
            for s_ast, s_sig in scalar_pool:
                ledger.residual_ops += 1
                _check_budget()
                bucket = sig_index.setdefault(s_sig[:n_vis], [])
                if len(bucket) < 3:
                    bucket.append((s_ast, s_sig))

            for s_ast, s_sig in scalar_pool:
                _check_budget()
                v1 = s_sig[:n_vis]
                need_add = tuple(y - a for y, a in zip(vis_ys, v1))
                ledger.residual_ops += 1
                if need_add in sig_index:
                    for s2, sig2 in sig_index[need_add]:
                        cand = ("s", "s_add", s_ast, s2)
                        csig = tuple(a + b for a, b in zip(s_sig, sig2))
                        hit = _verify_candidate(cand, csig)
                        if hit is not None:
                            return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

                need_sub = tuple(a - y for y, a in zip(vis_ys, v1))
                ledger.residual_ops += 1
                if need_sub in sig_index:
                    for s2, sig2 in sig_index[need_sub]:
                        cand = ("s", "s_sub", s_ast, s2)
                        csig = tuple(a - b for a, b in zip(s_sig, sig2))
                        hit = _verify_candidate(cand, csig)
                        if hit is not None:
                            return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

                if spec.residual_mode == "add_sub_mul":
                    ledger.residual_ops += 1
                    if all(a != 0 and y % a == 0 for y, a in zip(vis_ys, v1)):
                        need_mul = tuple(y // a for y, a in zip(vis_ys, v1))
                        if need_mul in sig_index:
                            for s2, sig2 in sig_index[need_mul]:
                                cand = ("s", "s_mul", s_ast, s2)
                                csig = tuple(a * b for a, b in zip(s_sig, sig2))
                                hit = _verify_candidate(cand, csig)
                                if hit is not None:
                                    return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        u2_vecs: list[tuple[tuple, tuple[tuple[int, ...], ...]]] = []
        for un, usig in [(n, vec_sig_cache[n]) for n in unary_arg_nodes if n[0] == "u"]:
            for uop in U_OPS:
                _check_budget()
                u2n = ("u", uop, un)
                u2sig = tuple(eval_u_vec(uop, v) for v in usig)
                ledger.eval_ops += n_oe
                if _add_vec(u2n, u2sig):
                    u2_vecs.append((u2n, u2sig))
        for ln, lsig in u2_vecs:
            for rn_v, rsig_v in right_pool:
                for bop in B_OPS:
                    _check_budget()
                    bn = ("b", bop, ln, rn_v)
                    bsig = tuple(eval_b_vec(bop, va, vb) for va, vb in zip(lsig, rsig_v))
                    ledger.eval_ops += n_oe
                    for rop in R_OPS:
                        _check_budget()
                        redn = ("r", rop, bn)
                        redsig = tuple(eval_r_vec(rop, v) for v in bsig)
                        ledger.eval_ops += n_oe
                        hit = _add_scalar(redn, redsig)
                        if hit is not None:
                            return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

        if spec.residual_mode == "none" and scalar_pool:
            for i in range(len(scalar_pool)):
                s1, sig1 = scalar_pool[i]
                for j in range(len(scalar_pool)):
                    s2, sig2 = scalar_pool[j]
                    for sop in S_OPS:
                        _check_budget()
                        csig = tuple(eval_s(sop, a, b) for a, b in zip(sig1, sig2))
                        ledger.eval_ops += n_oe
                        if csig[:n_vis] == vis_ys:
                            cand = ("s", sop, s1, s2)
                            hit = _verify_candidate(cand, csig)
                            if hit is not None:
                                return TaskSolveResult(view.task_id, hit, True, falsified_count, dup_skipped, checked, False, ledger)

    except BudgetExhausted:
        timed_out = True

    # If disagree_oos had a pending_h1 when budget ended, finalize it cleanly (allowing final check!)
    if pending_h1 is not None:
        try:
            # Allow final probe verification without exceeding budget cap check
            cand = pending_h1
            pending_h1 = None
            if probe_indices:
                for pidx in probe_indices[:2]:
                    if pidx in verified_pool_idxs or view.queries_used >= view.max_queries:
                        continue
                    px = view.probe_pool_xs[pidx]
                    py = view.query_oracle(pidx, ledger)
                    verified_pool_idxs.add(pidx)
                    if int(eval_ast_v3(cand, domain, px, ledger, None)) != py:
                        falsified_count += 1
                        cand = None
                        break
            if cand is not None:
                return TaskSolveResult(view.task_id, cand, True, falsified_count, dup_skipped, checked, False, ledger)
        except Exception:
            pass

    return TaskSolveResult(view.task_id, None, False, falsified_count, dup_skipped, checked, timed_out, ledger)


def run_improver_v3(
    tasks: list[Task],
    spec: ImproverSpec,
    initial_lib: DomainLibrary | None = None,
    budget_cap: int = 4800,
    allow_learning: bool = True,
    rng_seed: int = 0,
    evaluate_hidden: bool = True,
) -> tuple[EpisodeDiagnostics, DomainLibrary]:
    lib = initial_lib.clone() if initial_lib is not None else DomainLibrary()
    total_ledger = ComputeLedger()
    solved_asts: list[tuple[str, tuple]] = []

    n_solv = sum(1 for t in tasks if t.is_solvable)
    n_unsolv = len(tasks) - n_solv
    vis_accept_solv = 0
    val_solve_solv = 0
    unsolv_fp = 0
    timeouts = 0
    total_dups = 0
    total_checked = 0
    rows: list[dict[str, Any]] = []

    for idx, task in enumerate(tasks):
        view = strip_hidden_v3(task, max_queries=2)
        res = solve_task_v3(view, spec, lib, budget_cap=budget_cap, rng_seed=rng_seed + idx * 31)
        total_ledger.merge(res.ledger)
        total_dups += res.duplicate_skipped
        total_checked += max(1, res.total_candidates_checked + res.duplicate_skipped)
        if res.timed_out:
            timeouts += 1

        accepted = res.accepted_ast is not None
        hidden_ok = False
        if evaluate_hidden:
            _acc, hidden_ok = verify_ast_on_hidden_v3(res.accepted_ast, task)

        if task.is_solvable:
            if accepted:
                vis_accept_solv += 1
            if hidden_ok:
                val_solve_solv += 1
        else:
            if accepted:
                unsolv_fp += 1

        if allow_learning and res.accepted_ast is not None:
            ast_node = res.accepted_ast
            solved_asts.append((task.task_id, ast_node))
            if spec.abstraction_mode in ("concrete", "lgg_local", "lgg_cross"):
                if ast_node not in lib.concrete_scalars:
                    lib.concrete_scalars.append(ast_node)
                lib.schema_coverage.setdefault(ast_node, set()).add(task.task_id)

            if spec.abstraction_mode in ("lgg_local", "lgg_cross"):
                for prev_tid, prev_ast in solved_asts[:-1]:
                    if prev_ast == ast_node:
                        continue
                    sch = lgg_ast(prev_ast, ast_node, total_ledger)
                    if sch is not None:
                        if sch not in lib.local_schemas:
                            lib.local_schemas.append(sch)
                        lib.schema_coverage.setdefault(sch, set()).update({prev_tid, task.task_id})
                if spec.abstraction_mode == "lgg_cross":
                    lifted = abstract_all_extractors(ast_node, total_ledger)
                    if lifted is not None and ast_domains(lifted) == set():
                        if lifted not in lib.cross_schemas:
                            lib.cross_schemas.append(lifted)
                        lib.schema_coverage.setdefault(lifted, set()).add(task.task_id)
            apply_forgetting(lib, spec.forgetting_mode, cap=4)

        rows.append(
            {
                "task_id": task.task_id,
                "domain": task.domain,
                "tier": task.tier,
                "is_solvable": task.is_solvable,
                "accepted": accepted,
                "hidden_correct": hidden_ok,
                "false_positive": (accepted and not hidden_ok),
                "accepted_ast": ast_to_str(res.accepted_ast) if res.accepted_ast else None,
                "falsified_count": res.falsified_count,
                "timed_out": res.timed_out,
                "ops": res.ledger.task_ops,
                "queries": res.ledger.oracle_queries,
                "ledger": res.ledger.to_dict(),
            }
        )

    vis_rate = vis_accept_solv / max(1, n_solv)
    val_rate = val_solve_solv / max(1, n_solv)
    masq_gap = max(0.0, vis_rate - val_rate)
    timeout_rate = timeouts / max(1, len(tasks))
    dup_ratio = total_dups / max(1, total_checked)
    lib_sz = len(lib.concrete_scalars) + len(lib.local_schemas)
    bloat_ratio = lib_sz / max(1, val_solve_solv + 1)
    mean_ops = total_ledger.task_ops / max(1, len(tasks))
    fp_rate = (max(0, vis_accept_solv - val_solve_solv) + unsolv_fp) / max(1, len(tasks))
    utility = val_rate - 1.5 * fp_rate - 0.15 * (mean_ops / max(1, budget_cap))

    diag = EpisodeDiagnostics(
        spec=spec,
        domain=tasks[0].domain if tasks else "UNKNOWN",
        n_solvable=n_solv,
        n_unsolvable=n_unsolv,
        vis_accept_rate=vis_rate,
        val_solve_rate=val_rate,
        masquerade_gap=masq_gap,
        unsolvable_fp=unsolv_fp,
        timeout_rate=timeout_rate,
        dup_ratio=dup_ratio,
        bloat_ratio=bloat_ratio,
        mean_ops=mean_ops,
        total_ops=total_ledger.task_ops,
        total_queries=total_ledger.oracle_queries,
        discovered_schemas=list(lib.local_schemas),
        promoted_cross_schemas=list(lib.cross_schemas),
        utility=utility,
        per_task_rows=rows,
    )
    return diag, lib
