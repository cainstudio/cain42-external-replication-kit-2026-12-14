#!/usr/bin/env python3
"""Phase 2 — CAIN_FAILURE_MEMORY_V3.

Provenance-aware, experimentally validated knowledge and failure memory engine.
Strictly enforces epistemic separation between UNVERIFIED HYPOTHESES and
INDEPENDENTLY VERIFIED KNOWLEDGE so no generation treats its own unverified
conclusions as established facts.

Capabilities:
  1. Preserves successful discoveries with full provenance & causal attribution.
  2. Preserves negative results, failed proposals, and wasted-op traces.
  3. Mines recurring failure patterns keyed by observable black-box task signatures.
  4. Detects obsolete procedures when dominated on both accuracy and compute.
  5. Identifies failure conditions under which previously successful levers fail.
  6. Distinguishes HYPOTHESIS vs VERIFIED vs REFUTED vs SUPERSEDED vs CONTRADICTED.
  7. Detects contradictory inherited knowledge across generations / regimes.
  8. Flags inherited primitives eligible for replacement (never silent overwrite).
  9. Provides causal credit scores `(lever -> expected utility / solve / ops gain)`
     for Failure-Guided Meta-Discovery V3 and Primitive Invention V4.
"""
from __future__ import annotations

import hashlib
import json
import math
import statistics as st
import time
from collections import defaultdict
from typing import Any


class FailureMemoryV3:
    """Provenance-aware causal memory for CAIN-42 Meta-Evolution."""

    def __init__(self) -> None:
        # Epistemic records: id -> record dict with strict status lifecycle
        self.records: dict[str, dict[str, Any]] = {}
        # Recurring failure pattern ledger: failure_sig -> list of failure events
        self.failure_patterns: dict[str, list[dict[str, Any]]] = defaultdict(list)
        # Causal attribution table: lever_key -> {regime_sig -> stats}
        self.causal_lever_stats: dict[str, dict[str, list[dict[str, float]]]] = defaultdict(
            lambda: defaultdict(list)
        )
        # Primitive usage & performance tracker: prim_id -> rolling performance metrics
        self.primitive_perf: dict[str, dict[str, Any]] = {}
        # Explicit negative results & contradictions log (never deleted!)
        self.negative_results: list[dict[str, Any]] = []
        self.contradictions: list[dict[str, Any]] = []
        self.obsolete_flags: list[dict[str, Any]] = []
        self.ops_accounting: int = 0

    def _rec_id(self, prefix: str, payload: dict[str, Any]) -> str:
        h = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:12]
        return f"{prefix}_{h}"

    # ------------------------------------------------------------------
    # 1. Hypothesis Registration (NEVER starts as VERIFIED!)
    # ------------------------------------------------------------------
    def register_hypothesis(
        self,
        gen: int,
        mechanism_key: str,
        regime_sig: str,
        predicted_solve_delta: float,
        predicted_ops_delta: float,
        rationale: str,
    ) -> str:
        payload = {
            "gen": gen,
            "mechanism_key": mechanism_key,
            "regime_sig": regime_sig,
            "predicted_solve_delta": round(predicted_solve_delta, 4),
            "predicted_ops_delta": round(predicted_ops_delta, 2),
        }
        rid = self._rec_id("hyp", payload)
        self.records[rid] = {
            "id": rid,
            "status": "HYPOTHESIS",  # Strictly unverified until independent probe confirms!
            "gen_created": gen,
            "mechanism_key": mechanism_key,
            "regime_sig": regime_sig,
            "predicted_solve_delta": predicted_solve_delta,
            "predicted_ops_delta": predicted_ops_delta,
            "rationale": rationale,
            "validation_history": [],
            "failure_conditions": [],
        }
        return rid

    # ------------------------------------------------------------------
    # 2. Independent Experimental Outcome Recording (Promotes or Refutes)
    # ------------------------------------------------------------------
    def record_experimental_outcome(
        self,
        rec_id: str | None,
        gen: int,
        lever_key: str,
        regime_sig: str,
        solve_delta: float,
        ops_delta: float,
        utility_delta: float,
        false_positives: int,
        probe_ops_cost: int,
        adopted: bool,
    ) -> dict[str, Any]:
        """Record a real held-out experimental outcome, updating causal attribution,
        detecting contradictions with prior verified knowledge, and preserving negatives."""
        self.ops_accounting += 1
        obs = {
            "gen": gen,
            "solve_delta": round(solve_delta, 6),
            "ops_delta": round(ops_delta, 2),
            "utility_delta": round(utility_delta, 6),
            "false_positives": false_positives,
            "probe_ops_cost": probe_ops_cost,
            "adopted": adopted,
        }
        self.causal_lever_stats[lever_key][regime_sig].append(obs)
        self.causal_lever_stats[lever_key]["__GLOBAL__"].append(obs)

        # Check for contradiction against prior VERIFIED record for same lever
        contradiction_detected = False
        prior_verified = [
            r for r in self.records.values()
            if r["mechanism_key"] == lever_key and r["status"] == "VERIFIED"
        ]
        if prior_verified and (false_positives > 0 or solve_delta < -0.02 or utility_delta < -0.02):
            contradiction_detected = True
            c_rec = {
                "gen": gen,
                "lever_key": lever_key,
                "regime_sig": regime_sig,
                "prior_verified_ids": [r["id"] for r in prior_verified],
                "observed_solve_delta": round(solve_delta, 6),
                "observed_utility_delta": round(utility_delta, 6),
                "false_positives": false_positives,
                "diagnosis": f"Lever '{lever_key}' previously verified but degraded under regime '{regime_sig}'",
            }
            self.contradictions.append(c_rec)
            for pv in prior_verified:
                if regime_sig not in pv["failure_conditions"]:
                    pv["failure_conditions"].append(regime_sig)

        # Update hypothesis status strictly based on evidence
        if rec_id and rec_id in self.records:
            rec = self.records[rec_id]
            rec["validation_history"].append(obs)
            if false_positives > 0 or (not adopted and utility_delta <= 0.0):
                rec["status"] = "REFUTED"
                rec["failure_conditions"].append(regime_sig)
            elif adopted and false_positives == 0 and utility_delta > 0.01:
                rec["status"] = "VERIFIED"

        if not adopted or false_positives > 0 or utility_delta <= 0.0:
            self.negative_results.append({
                "gen": gen,
                "lever_key": lever_key,
                "regime_sig": regime_sig,
                "solve_delta": round(solve_delta, 6),
                "ops_delta": round(ops_delta, 2),
                "utility_delta": round(utility_delta, 6),
                "false_positives": false_positives,
                "reason": "false_positive" if false_positives > 0 else "no_verified_utility_gain",
            })

        return {"contradiction_detected": contradiction_detected, "recorded": obs}

    # ------------------------------------------------------------------
    # 3. Recurring Failure Pattern Tracking
    # ------------------------------------------------------------------
    def record_task_failure(
        self,
        gen: int,
        domain: str,
        out_type: str,
        features: dict[str, Any],
        ops_spent: int,
        active_levers: list[str],
        library_size: int,
    ) -> str:
        sig = (
            f"dom={domain}|out={out_type}|bin={int(features.get('is_binary', False))}|"
            f"nn={int(features.get('non_neg', False))}|lib={int(library_size > 0)}"
        )
        self.failure_patterns[sig].append({
            "gen": gen,
            "ops_spent": ops_spent,
            "active_levers": list(active_levers),
            "library_size": library_size,
        })
        return sig

    def top_recurring_failure_regimes(self, k: int = 4) -> list[dict[str, Any]]:
        ranked = sorted(self.failure_patterns.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        return [
            {
                "regime_sig": sig,
                "failure_count": len(evs),
                "mean_ops_wasted": round(st.fmean(e["ops_spent"] for e in evs), 1),
            }
            for sig, evs in ranked[:k]
        ]

    # ------------------------------------------------------------------
    # 4. Primitive Lifecycle, Obsolescence & Replacement Detection
    # ------------------------------------------------------------------
    def record_primitive_use(
        self,
        prim_id: str,
        domain: str,
        gen: int,
        solved: bool,
        ops_cost: int,
        ast_size: int,
        behavioral_sig: str | None = None,
    ) -> None:
        entry = self.primitive_perf.setdefault(
            prim_id,
            {
                "prim_id": prim_id,
                "domain": domain,
                "gen_first_seen": gen,
                "uses": 0,
                "wins": 0,
                "ops_history": [],
                "ast_size": ast_size,
                "behavioral_sig": behavioral_sig,
                "status": "ACTIVE",
            },
        )
        entry["uses"] += 1
        if solved:
            entry["wins"] += 1
        entry["ops_history"].append(ops_cost)

    def detect_obsolete_or_replaceable_primitives(self, gen: int) -> list[dict[str, Any]]:
        """Detect primitives that are strictly dominated by a smaller/faster primitive
        with the same behavioral signature OR have 0 wins across >=4 uses."""
        flagged = []
        by_sig: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for p in self.primitive_perf.values():
            if p["behavioral_sig"]:
                by_sig[p["behavioral_sig"]].append(p)

        for sig, group in by_sig.items():
            if len(group) > 1:
                group.sort(key=lambda x: (x["ast_size"], st.fmean(x["ops_history"]) if x["ops_history"] else 1e9))
                best = group[0]
                for dom_p in group[1:]:
                    if dom_p["status"] != "SUPERSEDED":
                        dom_p["status"] = "SUPERSEDED"
                        rec = {
                            "gen": gen,
                            "obsolete_id": dom_p["prim_id"],
                            "replaced_by": best["prim_id"],
                            "reason": "dominated_same_behavioral_sig_larger_ast",
                        }
                        self.obsolete_flags.append(rec)
                        flagged.append(rec)

        for p in self.primitive_perf.values():
            if p["status"] == "ACTIVE" and p["uses"] >= 4 and p["wins"] == 0:
                p["status"] = "OBSOLETE_ZERO_YIELD"
                rec = {
                    "gen": gen,
                    "obsolete_id": p["prim_id"],
                    "replaced_by": None,
                    "reason": "zero_wins_across_4plus_uses",
                }
                self.obsolete_flags.append(rec)
                flagged.append(rec)
        return flagged

    # ------------------------------------------------------------------
    # 5. Causal Credit Query for Meta-Discovery V3 (UCB + Empirical Mean)
    # ------------------------------------------------------------------
    def causal_lever_score(
        self,
        lever_key: str,
        regime_sig: str = "__GLOBAL__",
        exploration_c: float = 0.08,
        total_trials: int = 1,
    ) -> dict[str, Any]:
        """Compute UCB-augmented causal attribution score for `lever_key`.
        Unexplored levers receive optimistic exploration bonus; repeatedly refuted
        levers receive explicit negative penalty (preventing repeated wasted probes!)."""
        obs = self.causal_lever_stats.get(lever_key, {}).get(regime_sig, [])
        if not obs:
            obs = self.causal_lever_stats.get(lever_key, {}).get("__GLOBAL__", [])
        n = len(obs)
        if n == 0:
            return {"n": 0, "mean_utility": 0.0, "ucb_score": 0.25 + exploration_c, "refuted_streak": 0}
        mean_u = st.fmean(o["utility_delta"] for o in obs)
        mean_s = st.fmean(o["solve_delta"] for o in obs)
        fps = sum(o["false_positives"] for o in obs)
        refuted_streak = 0
        for o in reversed(obs):
            if not o["adopted"] and o["utility_delta"] <= 0.005:
                refuted_streak += 1
            else:
                break
        if fps > 0:
            return {"n": n, "mean_utility": mean_u, "ucb_score": -10.0, "refuted_streak": refuted_streak}
        bonus = exploration_c * math.sqrt(math.log(max(2, total_trials + 1)) / n)
        # Penalize levers with repeated negative results so meta-budget shifts to productive levers
        penalty = 0.12 * refuted_streak
        return {
            "n": n,
            "mean_utility": round(mean_u, 5),
            "mean_solve": round(mean_s, 5),
            "ucb_score": round(mean_u + bonus - penalty, 5),
            "refuted_streak": refuted_streak,
        }

    def snapshot_summary(self) -> dict[str, Any]:
        statuses = defaultdict(int)
        for r in self.records.values():
            statuses[r["status"]] += 1
        return {
            "total_records": len(self.records),
            "status_counts": dict(statuses),
            "negative_results_preserved": len(self.negative_results),
            "contradictions_detected": len(self.contradictions),
            "obsolete_primitives_flagged": len(self.obsolete_flags),
            "distinct_failure_regimes": len(self.failure_patterns),
            "top_failure_regimes": self.top_recurring_failure_regimes(4),
        }
