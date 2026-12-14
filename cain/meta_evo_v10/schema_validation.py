"""RSI-SCHEMA-2 — schema misspecification detection by discriminating validation.

SCHEMA-1 solved outside-class parameters when the declared schema matched the truth, but H4
failed: with only the wrong schema available, fixed validation probes `[-40,-5]` agreed with
`guard:3` on `count>60` tasks and the critic committed a wrong program (7.5 % pooled, 37 % at
count>60).  The diagnosis is that *where* the validation probe is drawn determines whether a
schema misspecification is detected; the number of probes is secondary.

This module keeps SCHEMA-1's inference and behavioural certificate unchanged and varies only
the validation policy:

  FIXED       SCHEMA-1's `[-40, -5, 5, 40, 80]`
  EXTREMAL    the pilot's `[64, -64, 40, -40, 5]` (support-boundary probes)
  DISCRIM     probes chosen to maximise disagreement between the candidate program and the
              rival programs still consistent with the observations (base program + the other
              declared schema at its consistent parameters)
  NO_INVENTION  abstain whenever a schema candidate exists (SCHEMA-1's ABSTAIN safety baseline)

The DISCRIM selection is charged: every rival evaluation on every candidate unit input is
counted, as is each oracle label.  No extra computation is hidden behind "validation".

Boundary: a truth outside both schemas (NEG_SCHEMA) and a truth identical on every observable
input (COINCIDENT) are measured, not claimed.  A probe design is a bet on where the error lives;
OBS-1 showed an interior band defeats an extremal probe.
"""
from __future__ import annotations

from . import query_or_invent as D
from . import validity_gate as V

INF = 10 ** 9
SUPPORT = [[v] for v in range(-64, 65)]
SUP_LO, SUP_HI = -64, 64
UNIT_VALUES = list(range(-64, 65))

VALID_FIXED = [-40, -5, 5, 40, 80]
VALID_EXTREMAL = [64, -64, 40, -40, 5]


# --- schema inference (unchanged from SCHEMA-1) --------------------------------------

def count_interval(obs):
    lo, hi = -INF, INF
    for x, y in obs:
        z = sorted(x, reverse=True)
        n = len(z)
        if y < 0 or y > n:
            return None
        if n == 0:
            if y != 0:
                return None
            continue
        if y == 0:
            l, h = z[0], INF
        elif y == n:
            l, h = -INF, z[-1] - 1
        else:
            l, h = z[y], z[y - 1] - 1
        lo, hi = max(lo, l), min(hi, h)
        if lo > hi:
            return None
    return (lo, hi)


def guard_interval(obs):
    lo, hi = -INF, INF
    for x, y in obs:
        s = sum(x)
        m = max((abs(v) for v in x), default=0)
        if y == 0 and s == 0:
            # Ambiguous: the guard may be satisfied (sum = 0) or violated (0).  This
            # observation constrains neither branch and must be skipped.  Treating it as
            # "inside" (the SCHEMA-1 behaviour) is unsound on zero-sum visible data.
            continue
        if y == s:
            lo = max(lo, m)
        elif y == 0:
            hi = min(hi, m - 1)
        else:
            return None
    return (lo, hi) if lo <= hi else None


def _count_fn(c):
    return lambda x, _c=c: sum(1 for v in x if v > _c)


def _guard_fn(M):
    return lambda x, _M=M: sum(x) if (not x or max(abs(v) for v in x) <= _M) else 0


def same_behaviour(f, g):
    return all(f(x) == g(x) for x in SUPPORT)


def _ambiguous(iv):
    lo, hi = iv
    a, b = max(lo, SUP_LO), min(hi, SUP_HI)
    return list(range(a, b + 1)) if a <= b else []


def _probe_value(schema, iv):
    a, b = max(iv[0], SUP_LO), min(iv[1], SUP_HI)
    if a > b:
        return None
    if schema == "guard":
        return min(b, a + 1)
    if b - a <= 4:
        return b
    return max(a + 1, min(b, (a + b) // 2))


# --- discriminating validation -------------------------------------------------------

def rival_programs(obs, committed):
    """Functions consistent with the observations that serve as validation rivals.

    Includes the base committed program (if any) and, for each declared schema, a small
    representative set of parameters from its consistent interval (endpoints, midpoint,
    neighbours).  This is a declared rival set, not an oracle.
    """
    out = []
    if committed is not None:
        out.append(committed)
    for schema, iv_fn, mk in (("count", count_interval, _count_fn),
                              ("guard", guard_interval, _guard_fn)):
        iv = iv_fn(obs)
        if iv is None:
            continue
        a, b = max(iv[0], SUP_LO), min(iv[1], SUP_HI)
        if a > b:
            continue
        ps = {a, b, (a + b) // 2, min(b, a + 1), max(a, b - 1)}
        for p in sorted(ps):
            if SUP_LO <= p <= SUP_HI:
                out.append(mk(p))
    # dedupe by behaviour on the support to avoid paying for identical rivals
    uniq = []
    for f in out:
        if not any(same_behaviour(f, g) for g in uniq):
            uniq.append(f)
    return uniq


def choose_discriminating(fn, obs, committed, charge):
    """Pick a unit input maximising disagreement between `fn` and the rival set.

    Ties prefer the interior (small |v|), then larger v.  Returns v or None.
    """
    rivals = rival_programs(obs, committed)
    if not rivals:
        return None
    seen = {x[0] for x, _ in obs if len(x) == 1}
    best_v, best_key = None, None
    for v in UNIT_VALUES:
        if v in seen:
            continue
        y = D.safe(fn, [v])
        charge(len(rivals))          # one evaluation per rival
        d = sum(1 for r in rivals if D.safe(r, [v]) != y)
        # Prefer the most discriminating probe; on ties prefer the *interior* witness
        # (small |v|), not the support boundary.  An aligned tail is caught by the
        # boundary, an interior disagreement by the interior; interior ties are the safer
        # default and are what the SCHEMA-1 fixed list missed.
        key = (d, -abs(v), -v)
        if best_key is None or key > best_key:
            best_key, best_v = key, v
    return best_v


def evaluate(task, policy="SCHEMA", seed=0, validation="FIXED", max_probes=10,
             valid_probes=2, gate_probe=None):
    """SCHEMA-1 controller with a selectable validation policy.

    policy: BASE | SCHEMA | SCHEMA_COUNT | SCHEMA_GUARD | ENUM_GRID | ABSTAIN
    validation: FIXED | EXTREMAL | DISCRIM | NO_INVENTION
    """
    base = V.evaluate(task, policy="BASE", seed=seed)
    if policy == "BASE":
        return {"identified": base["identified"], "correct": base["correct"],
                "abstained": base["abstained"], "false_commit": base["false_commit"],
                "committed": base["committed"], "status": "base", "probes": 0,
                "labels": base["labels"], "ops": base["ops"], "schema_ops": 0,
                "base_ops": base["ops"], "base_committed": base["committed"],
                "param": None, "schema": None, "validation": None, "validation_probes": []}

    ops = base["ops"]
    obs = list(task["visible"])
    committed_name = base["committed"] if base["identified"] else None
    committed = dict(D.BASE + D.INV).get(committed_name) if committed_name else None
    falsified = False
    probes = 0
    schema_ops = 0
    val_used = []

    def charge(n, is_schema=True):
        nonlocal ops, schema_ops
        ops += n
        if is_schema:
            schema_ops += n

    schemes = {"SCHEMA": ("count", "guard"), "SCHEMA_COUNT": ("count",),
               "SCHEMA_GUARD": ("guard",), "ENUM_GRID": ("count", "guard"),
               "ABSTAIN": ("count", "guard")}[policy]

    if gate_probe is not None:
        x0 = list(gate_probe)
    elif committed is not None:
        x0 = list(V.ext_bank(V.declared_domain())[committed_name])
    else:
        x0 = [2 * i for i in range(1, 33)]
    y0 = task["fn"](x0)
    obs.append((x0, y0))
    probes += 1
    charge(2, False)
    if committed is not None and D.safe(committed, x0) != y0:
        falsified = True

    chosen = None
    for schema in schemes:
        iv_fn = count_interval if schema == "count" else guard_interval
        mk = _count_fn if schema == "count" else _guard_fn
        while probes < max_probes:
            charge(max(len(obs), 1))
            iv = iv_fn(obs)
            if iv is None:
                break
            if policy == "ENUM_GRID":
                charge(13)
                cands = [p for p in range(0, 13)
                         if all(D.safe(mk(p), x) == y for x, y in obs)]
                if not cands:
                    break
                charge(13 * len(SUPPORT))
                if all(same_behaviour(mk(cands[0]), mk(p)) for p in cands):
                    chosen = (schema, cands[0], mk(cands[0]))
                    break
            else:
                amb = _ambiguous(iv)
                if len(amb) <= 1 or (not amb and iv[0] > SUP_HI):
                    chosen = (schema, amb[0] if amb else iv[0], mk(amb[0] if amb else iv[0]))
                    break
            m = _probe_value(schema, iv)
            if m is None or m == 0:
                break
            xu = [m]
            yu = task["fn"](xu)
            charge(2, False)
            obs.append((xu, yu))
            probes += 1
            if committed is not None and not falsified and D.safe(committed, xu) != yu:
                falsified = True
        if chosen is not None:
            break

    if chosen is not None and policy == "ABSTAIN":
        return _res(base, None, None, task, ops, schema_ops, probes, "abstain",
                    validation=validation)
    if chosen is not None and validation == "NO_INVENTION":
        return _res(base, None, None, task, ops, schema_ops, probes, "abstain",
                    validation=validation)

    if chosen is not None:
        name, pv, fn = chosen
        ok = True
        if validation in ("FIXED", "EXTREMAL"):
            seq = VALID_FIXED if validation == "FIXED" else VALID_EXTREMAL
            v = 0
            for xv in seq:
                if v >= valid_probes or probes >= max_probes:
                    break
                xu = [xv]
                if any(xu == x for x, _ in obs):
                    continue
                yu = task["fn"](xu)
                charge(2, False)
                obs.append((xu, yu))
                probes += 1
                v += 1
                val_used.append(xv)
                if D.safe(fn, xu) != yu:
                    ok = False
                    break
                if committed is not None and not falsified and D.safe(committed, xu) != yu:
                    falsified = True
        elif validation == "DISCRIM":
            for _ in range(valid_probes):
                if probes >= max_probes:
                    break
                v = choose_discriminating(fn, obs, committed, lambda n: charge(n, False))
                if v is None or any([v] == x for x, _ in obs):
                    break
                xu = [v]
                yu = task["fn"](xu)
                charge(2, False)
                obs.append((xu, yu))
                probes += 1
                val_used.append(v)
                if D.safe(fn, xu) != yu:
                    ok = False
                    break
                if committed is not None and not falsified and D.safe(committed, xu) != yu:
                    falsified = True
        else:
            raise ValueError(validation)
        if not ok:
            chosen = None

    if chosen is not None:
        name, pv, fn = chosen
        if committed is not None and not falsified:
            charge(len(SUPPORT), False)
            if same_behaviour(committed, fn):
                return _res(base, committed_name, None, task, ops, schema_ops, probes,
                            "commit_base", validation=validation, val_used=val_used)
        return _res(base, f"{name}:{pv}", fn, task, ops, schema_ops, probes,
                    "commit_schema", param=pv, schema=name, validation=validation,
                    val_used=val_used)
    if committed is not None and not falsified:
        return _res(base, committed_name, None, task, ops, schema_ops, probes, "commit_base",
                    validation=validation, val_used=val_used)
    return _res(base, None, None, task, ops, schema_ops, probes, "abstain",
                validation=validation, val_used=val_used)


def _res(base, name, fn, task, ops, schema_ops, probes, status, param=None, schema=None,
         validation=None, val_used=None):
    if fn is None:
        identified = bool(status == "commit_base" and base["identified"])
        correct = bool(identified and base["correct"])
        committed = base["committed"] if identified else None
    else:
        identified = True
        correct = all(D.safe(fn, x) == y for x, y in task["hidden"])
        committed = name
    return {"identified": identified, "correct": bool(correct),
            "abstained": not identified, "false_commit": bool(identified and not correct),
            "committed": committed, "status": status, "probes": probes,
            "labels": base["labels"] + probes, "ops": ops, "schema_ops": schema_ops,
            "base_ops": base["ops"], "base_committed": base["committed"],
            "param": param, "schema": schema, "validation": validation,
            "validation_probes": list(val_used or [])}
