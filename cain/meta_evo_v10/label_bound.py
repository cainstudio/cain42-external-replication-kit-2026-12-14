"""RSI-BOUND-1 — exact label-cost bound for unidentifiable alignment.

The decision problem
--------------------
A finite declared space D.  Candidate divergence sets S_i ⊂ D, one per family, with a known
mixture prior w_i.  The controller does not know the true candidate.  A probe x returns
``detected`` iff x ∈ S_i; otherwise the candidate is excluded and the belief updates.  The
controller wants to maximise the probability of detection within r labels.

Because the observation is binary and the state is the subset of candidates still possible, the
optimal policy is an exact finite-horizon DP over subsets:

    V_0(S) = 0
    V_r(S) = max_p [ q(p,S) + (1-q(p,S)) * V_{r-1}(S \\ H_p) ]

where H_p is the set of candidates hit by probe pattern p and q = w(S ∩ H_p) / w(S).  The value
V_R(full) is the maximum detection probability achievable with R labels under the declared prior;
no policy that only sees the labels can exceed it.  The DP policy is the optimal belief-state
probe plan.

This module also simulates the DP policy on tasks and provides the curve V_r for r=0..R.
"""
from __future__ import annotations

import math

from . import observability_limit as O

STATUS = "AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED"


def candidate_sets():
    fams = O.get_families()
    dom = O.build_domain()
    sets = []
    for fam in fams:
        sets.append({j for j, x in enumerate(dom) if fam.predicate(x)})
    return fams, dom, sets


def unique_patterns(sets):
    """Map each distinct hit-pattern bitmask to one representative domain index."""
    dom = O.build_domain()
    n = len(sets)
    masks = {}
    for j, x in enumerate(dom):
        m = 0
        for i, s in enumerate(sets):
            if j in s:
                m |= 1 << i
        if m not in masks:
            masks[m] = j
    return masks


def prior_weights(fams, weights):
    """weights: group -> mass.  Families in a group share the group mass equally."""
    out = []
    for fam in fams:
        g = ("tail" if fam.axis in ("len", "mag") and fam.f > 0 else
             "band" if fam.axis == "band" else
             "coincident" if fam.name == "COINCIDENT" else "head")
        n = sum(1 for f in fams if (("tail" if f.axis in ("len", "mag") and f.f > 0 else
                                      "band" if f.axis == "band" else
                                      "coincident" if f.name == "COINCIDENT" else "head") == g))
        out.append(weights[g] / n)
    return out


def _weight_sums(prior):
    n = len(prior)
    tot = [0.0] * (1 << n)
    for mask in range(1, 1 << n):
        low = mask & -mask
        i = low.bit_length() - 1
        tot[mask] = tot[mask ^ low] + prior[i]
    return tot


def dp(prior, patterns, R=16):
    """Exact finite-horizon DP.  Returns (V, policy) with V[r][mask] and policy[r][mask]."""
    n = len(prior)
    full = (1 << n) - 1
    wsum = _weight_sums(prior)
    pats = [(m, j) for m, j in patterns.items() if m != 0]
    V = [[0.0] * (1 << n) for _ in range(R + 1)]
    policy = [[0] * (1 << n) for _ in range(R + 1)]
    for r in range(1, R + 1):
        Vr, Vp, Pol = V[r], V[r - 1], policy[r]
        for mask in range(1, 1 << n):
            tot = wsum[mask]
            if tot <= 0:
                continue
            best, bestp = -1.0, 0
            for p, _j in pats:
                hit = p & mask
                if hit == 0:
                    continue
                q = wsum[hit] / tot
                val = q + (1.0 - q) * Vp[mask & ~p]
                if val > best:
                    best, bestp = val, p
            Vr[mask] = max(0.0, best)
            Pol[mask] = bestp
    return V, policy


def curve(V, full):
    return [round(V[r][full], 6) for r in range(len(V))]


def simulate(task, fam_index, patterns, policy, R=16):
    """Run the DP policy on one task.  Returns (detected, labels, probes)."""
    n_cand = (len(policy[0])).bit_length() - 1
    full = (1 << n_cand) - 1
    dom = O.build_domain()
    mask = full
    labels = 0
    probes = []
    hit = False
    for remaining in range(R, 0, -1):
        p = policy[remaining][mask]
        if p == 0:
            break
        j = patterns[p]
        x = dom[j]
        probes.append(list(x))
        labels += 1
        if fam_index in _bits(p):
            hit = True
            break
        mask &= ~p
    return hit, labels, probes


def _bits(mask):
    while mask:
        low = mask & -mask
        yield low.bit_length() - 1
        mask ^= low


def evaluate_dp(task, policy, patterns, R=4):
    """Run the DP policy on one task, then refit/abstain exactly like the other policies."""
    from . import query_or_invent as D
    from . import separating_certificate as S
    base = O.identify(task)
    space = list(base["space"])
    members = list(base["members"])
    data = list(base["data"])
    labels = base["labels"]
    ops = base["ops"]
    identified = base["identified"]
    detected = False
    used = 0
    if identified:
        committed = space[members[0]]
        n_cand = (len(policy[0])).bit_length() - 1
        mask = (1 << n_cand) - 1
        dom = O.build_domain()
        for remaining in range(R, 0, -1):
            p = policy[remaining][mask]
            if p == 0:
                break
            x = dom[patterns[p]]
            y = task["fn"](x)
            ops += 2
            labels += 1
            used += 1
            data.append((x, y))
            if D.safe(committed[1], x) != y:
                detected = True
                break
            mask &= ~p
        if detected:
            space = list(O.UNION)
            members = D.fit(space, data)
            ops += len(space) * len(data)
            check = S.certificate_inputs(space, O.build_domain())
            n = D.n_classes(space, members, check)
            ops += len(members) * len(check)
            identified = bool(members) and n == 1
    correct = bool(identified and all(
        D.safe(space[members[0]][1], x) == y for x, y in task["hidden"]))
    return {
        "identified": bool(identified),
        "correct": bool(correct),
        "false_commit": bool(identified and not correct),
        "abstained": bool(not identified),
        "detected": bool(detected),
        "labels": labels,
        "ops": ops,
        "probes_used": used,
        "probes_planned": R,
        "score": None,
        "committed": space[members[0]][0] if identified else None,
    }


def dp_stop(prior, patterns, cost=0.1):
    """Optimal stopping DP with an explicit stop/abstain action.

    Stop on state S yields reward P(empty | S).  A probe costs `cost`; if it hits the true
    candidate it yields reward 1; otherwise the state shrinks.  Returns (V, policy) where
    policy[mask] == 0 means STOP.
    """
    n = len(prior)
    wsum = _weight_sums(prior)
    # empty candidates are those with an empty divergence set; identify them by a mask passed
    # via patterns?  The caller supplies the empty mask through the prior (weight only) and
    # the patterns never hit them.  We recompute the set of candidates that no pattern hits.
    hit_any = 0
    for m in patterns:
        hit_any |= m
    empty_mask = ((1 << n) - 1) & ~hit_any
    pats = [(m, j) for m, j in patterns.items() if m != 0]
    V = [0.0] * (1 << n)
    policy = [0] * (1 << n)
    for mask in range(1, 1 << n):
        tot = wsum[mask]
        if tot <= 0:
            continue
        stop = wsum[mask & empty_mask] / tot
        best, bestp = stop, 0
        for p, _j in pats:
            hit = p & mask
            if hit == 0:
                continue
            q = wsum[hit] / tot
            val = -cost + q + (1.0 - q) * V[mask & ~p]
            if val > best:
                best, bestp = val, p
        V[mask] = best
        policy[mask] = bestp
    return V, policy


def simulate_stop(fam_index, policy, R=16):
    """Simulate the stopping policy on a family; returns (detected, stopped, labels, probes)."""
    n_cand = (len(policy)).bit_length() - 1
    full = (1 << n_cand) - 1
    dom = O.build_domain()
    mask = full
    labels = 0
    probes = []
    for _ in range(R):
        p = policy[mask]
        if p == 0:
            return False, True, labels, probes
        j = _pattern_rep(p)
        if j is None:
            return False, True, labels, probes
        x = dom[j]
        probes.append(list(x))
        labels += 1
        if fam_index in _bits(p):
            return True, False, labels, probes
        mask &= ~p
    return False, False, labels, probes


_PATTERN_REP = None


def _pattern_rep(p):
    global _PATTERN_REP
    if _PATTERN_REP is None:
        _PATTERN_REP = {}
    return _PATTERN_REP.get(p)


def set_pattern_reps(patterns):
    global _PATTERN_REP
    _PATTERN_REP = dict(patterns)
