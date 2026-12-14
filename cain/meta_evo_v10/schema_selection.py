"""RSI-SCHEMA-2 — validation-guided schema elimination.

SCHEMA-1 selected the first schema consistent with the observations and spent two fixed
validation probes.  H4 failed: when the observations admit the wrong schema, fixed validation
can pass it and the critic commits a wrong program; the boundary moved from the program bank to
the schema library.

This module tests the next mechanism: *eliminate a schema when validation falsifies it, then try
the next declared schema*.  Validation is an elimination test, not a one-shot confirmation.

The controlled first probe is the declared unit input `[64]`.  On a guard truth with `M < 64`
it returns 0, and both declared schemas (`count_gt(c)` with `c >= 64`, `guard_sum(M)`) are
consistent with the observations.  The schema order is therefore decisive:

  COUNT_FIRST   the hard case: the wrong count schema is considered first
  GUARD_FIRST   the easy case: the true guard schema is considered first

Validation policies:

  FIXED       SCHEMA-1's `[-40,-5,5,40,80]`
  EXTREMAL    the pilot's `[64,-64,40,-40,5]`
  DISCRIM     unit inputs chosen to maximise disagreement between the candidate and the rival
              schemas/base program still consistent with the observations
  NO_INVENTION  abstain whenever a schema candidate exists

Arms:
  BASE            frozen CERT predecessor
  FIXED_SEQ       SCHEMA-1 behaviour: first candidate + fixed validation, no elimination
  FIXED_SELECT    fixed validation + elimination
  EXTREMAL_SELECT extremal validation + elimination
  DISCRIM_SELECT  discriminating validation + elimination
  NO_INV_SELECT   abstain on any schema candidate

Every inference check, unit probe, validation selection evaluation, oracle label and filter is
charged.  No cost is hidden behind a nominal probe count.
"""
from __future__ import annotations

from . import query_or_invent as D
from . import validity_gate as V
from . import schema_validation as SV

INF = SV.INF
SUPPORT = SV.SUPPORT
SUP_LO, SUP_HI = SV.SUP_LO, SV.SUP_HI


def _order(name):
    return ("count", "guard") if name == "COUNT_FIRST" else ("guard", "count")


def evaluate(task, validation="DISCRIM", order="COUNT_FIRST", seed=0, max_probes=8,
             valid_probes=2, gate_probe=None, eliminate=True):
    """Run the base controller, then schema inference/validation/elimination."""
    base = V.evaluate(task, policy="BASE", seed=seed)
    ops = base["ops"]
    obs = list(task["visible"])
    committed_name = base["committed"] if base["identified"] else None
    committed = dict(D.BASE + D.INV).get(committed_name) if committed_name else None
    falsified = False
    probes = 0
    schema_ops = 0
    val_used = []
    status = "abstain"
    chosen_final = None

    def charge(n, is_schema=True):
        nonlocal ops, schema_ops
        ops += n
        if is_schema:
            schema_ops += n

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

    def infer(schema):
        """Infer a behavioural parameter for `schema`; returns (name, pv, fn) or None."""
        nonlocal probes, falsified
        iv_fn = SV.count_interval if schema == "count" else SV.guard_interval
        mk = SV._count_fn if schema == "count" else SV._guard_fn
        while probes < max_probes:
            charge(max(len(obs), 1))
            iv = iv_fn(obs)
            if iv is None:
                return None
            amb = SV._ambiguous(iv)
            if len(amb) <= 1 or (not amb and iv[0] > SUP_HI):
                pv = amb[0] if amb else iv[0]
                return (schema, pv, mk(pv))
            m = SV._probe_value(schema, iv)
            if m is None or m == 0:
                return None
            xu = [m]
            yu = task["fn"](xu)
            charge(2, False)
            obs.append((xu, yu))
            probes += 1
            if committed is not None and not falsified and D.safe(committed, xu) != yu:
                falsified = True
        return None

    def validate(fn):
        """Return (passed, probes_used)."""
        nonlocal probes, falsified
        used = []
        if validation in ("FIXED", "EXTREMAL"):
            seq = SV.VALID_FIXED if validation == "FIXED" else SV.VALID_EXTREMAL
            v = 0
            for xv in seq:
                if v >= valid_probes or probes >= max_probes + valid_probes:
                    break
                xu = [xv]
                if any(xu == x for x, _ in obs):
                    continue
                yu = task["fn"](xu)
                charge(2, False)
                obs.append((xu, yu))
                probes += 1
                v += 1
                used.append(xv)
                if D.safe(fn, xu) != yu:
                    return False, used
                if committed is not None and not falsified and D.safe(committed, xu) != yu:
                    falsified = True
            return True, used
        if validation == "DISCRIM":
            for _ in range(valid_probes):
                if probes >= max_probes + valid_probes:
                    break
                v = SV.choose_discriminating(fn, obs, committed, lambda n: charge(n, False))
                if v is None or any([v] == x for x, _ in obs):
                    break
                xu = [v]
                yu = task["fn"](xu)
                charge(2, False)
                obs.append((xu, yu))
                probes += 1
                used.append(v)
                if D.safe(fn, xu) != yu:
                    return False, used
                if committed is not None and not falsified and D.safe(committed, xu) != yu:
                    falsified = True
            return True, used
        raise ValueError(validation)

    order_seq = _order(order)
    for schema in order_seq:
        chosen = infer(schema)
        if chosen is None:
            continue
        name, pv, fn = chosen
        if validation == "NO_INVENTION":
            return _res(base, None, None, task, ops, schema_ops, probes, "abstain",
                        validation=validation, val_used=val_used, order=order)
        ok, used = validate(fn)
        val_used.extend(used)
        if ok:
            chosen_final = (name, pv, fn)
            status = "commit_schema"
            break
        if not eliminate:
            break
    # fallback: base commit if it was never falsified
    if chosen_final is None and committed is not None and not falsified:
        return _res(base, committed_name, None, task, ops, schema_ops, probes, "commit_base",
                    validation=validation, val_used=val_used, order=order)
    if chosen_final is None:
        return _res(base, None, None, task, ops, schema_ops, probes, "abstain",
                    validation=validation, val_used=val_used, order=order)
    name, pv, fn = chosen_final
    if committed is not None and not falsified:
        charge(len(SUPPORT), False)
        if SV.same_behaviour(committed, fn):
            return _res(base, committed_name, None, task, ops, schema_ops, probes, "commit_base",
                        validation=validation, val_used=val_used, order=order)
    return _res(base, f"{name}:{pv}", fn, task, ops, schema_ops, probes, "commit_schema",
                param=pv, schema=name, validation=validation, val_used=val_used, order=order)


def _res(base, name, fn, task, ops, schema_ops, probes, status, param=None, schema=None,
         validation=None, val_used=None, order=None):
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
            "validation_probes": list(val_used or []), "order": order}
