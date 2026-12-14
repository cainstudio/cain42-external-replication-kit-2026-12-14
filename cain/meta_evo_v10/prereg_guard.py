"""Preregistration write guard.

PRIM-19 was executed twice. The second execution silently produced a *different* protocol: each
run calls `get_drand_beacon()`, which draws fresh public randomness, so the RANDOM control's
permutations (and, in other studies, the test seeds) changed, and the frozen prereg file was
overwritten with a new hash.

That is preventable. Every study must write its prereg exactly once:

    from cain.meta_evo_v10.prereg_guard import freeze
    freeze(OUT / "PREREGISTRATION.json", pre)

`freeze` refuses to overwrite an existing file. A legitimate re-freeze (a disclosed invalid
attempt) must first move the old file into ATTEMPTn_INVALID/, which is an explicit, auditable act
rather than an accident.
"""
from __future__ import annotations

import json
import pathlib


class FrozenPreregExists(RuntimeError):
    pass


def freeze(path, payload, indent: int = 1) -> pathlib.Path:
    p = pathlib.Path(path)
    if p.exists():
        raise FrozenPreregExists(
            f"{p} already exists: refusing to overwrite a frozen preregistration. "
            "If this is a deliberate re-freeze after an invalid attempt, move the existing "
            "file into ATTEMPTn_INVALID/ first, then re-run.")
    p.write_text(json.dumps(payload, indent=indent) + "\n")
    return p


# --- power checks (PRIM-20 froze a bound that n=48 could not certify) -------------------------

import math as _math


def cp_upper(k: int, n: int, alpha: float = 0.05) -> float:
    """Exact Clopper-Pearson one-sided upper bound for k errors in n trials."""
    if n == 0 or k == n:
        return 1.0
    lo, hi = k / n, 1.0
    for _ in range(200):
        mid = (lo + hi) / 2
        cdf = 0.0
        for i in range(k + 1):
            cdf += _math.exp(_math.lgamma(n + 1) - _math.lgamma(i + 1) - _math.lgamma(n - i + 1)
                             + i * _math.log(mid) + (n - i) * _math.log(1 - mid))
        if cdf > alpha:
            lo = mid
        else:
            hi = mid
    return hi


def required_n(p: float, alpha: float = 0.05) -> int:
    """Smallest n such that a zero-error run certifies a rate <= p at 1-alpha.

    Use before freezing any 'false accepts <= p' gate.
    """
    n = 1
    while cp_upper(0, n, alpha) > p:
        n += 1
    return n


class NonIdentifying(RuntimeError):
    pass


def preflight_variance(values, min_rel: float = 0.01, name: str = "intervention") -> float:
    """Refuse to freeze a gate on a metric the intervention cannot move.

    PRIM-24 found that permuting candidates in the basis-invention space changes ops by 0.025%,
    because the greedy loop scans every remaining candidate each round. A gate on such a metric is
    unpassable and the study is non-identifying no matter what the mechanism does. Call this on a
    small pilot before freeze:

        preflight_variance([ops_arm0, ops_arm1], 0.01, "candidate ordering")

    Returns the relative spread; raises NonIdentifying if it is below min_rel.
    """
    lo, hi = min(values), max(values)
    base = max(abs(lo), abs(hi), 1e-12)
    rel = (hi - lo) / base
    if rel < min_rel:
        raise NonIdentifying(
            f"{name} moves the metric by {rel:.4%} (< {min_rel:.2%}); the planned gate cannot "
            "distinguish the arms and the study would be non-identifying")
    return rel
