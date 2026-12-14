#!/usr/bin/env python3
"""Phase 3 — CAIN_AUTONOMOUS_PRIMITIVE_INVENTOR_V4.

Systematic capability-expansion and primitive-invention engine enforcing the
strict 5-Level Primitive Maturity Ladder:
  Level 1: GENERATED             — candidate AST synthesized
  Level 2: EXECUTES              — runs cleanly on arbitrary sizes & boundary stress
  Level 3: GENERALIZES           — passes val, adv, untouched test, and V0/Cl_2(V0)/lib novelty gate
  Level 4: IMPROVES_PERFORMANCE  — proven marginal solve gain OR >=15% ops reduction on held-out tasks
  Level 5: TRANSFERS_UNSEEN      — proven reuse/composition in an unseen domain/problem family

Only claims the exact maturity level empirically verified. Preserves every
rejected candidate and its exact rejection reason.
"""
from __future__ import annotations

import copy
import hashlib
import json
import pathlib
import random
import statistics as st
import sys
import time
from typing import Any

REPO = pathlib.Path("/root/cain-studio-platform")
sys.path.insert(0, str(REPO))

from cain.ksr81r import domains as D, engine as E, micro_ir as IR
from cain.hda2_rsi import primitive_inventor as PI_V1

MATURITY_LEVELS = (
    "L1_GENERATED",
    "L2_EXECUTES",
    "L3_GENERALIZES",
    "L4_IMPROVES_PERFORMANCE",
    "L5_TRANSFERS_UNSEEN",
)


class PrimitiveInventorV4:
    """Autonomous Primitive Inventor V4 with strict 5-level maturity gating,
    failure-guided candidate targeting, and permanent rejection ledger."""

    def __init__(self, strategy_weights: dict[str, float] | None = None) -> None:
        self.base_inventor = PI_V1.AutonomousPrimitiveInventor(strategy_weights=strategy_weights)
        self.registry: dict[str, dict[str, Any]] = {}  # behavioral_sig -> entry
        self.rejected_log: list[dict[str, Any]] = []

    def evaluate_maturity(
        self,
        prog: dict[str, Any],
        domain: str,
        out_type: str,
        origin_strategy: str,
        task: dict[str, Any],
        existing_sigs: set[str],
        discovery_ops: int,
        gen: int,
        baseline_solved_without: bool | None = None,
        baseline_ops_without: int | None = None,
        unseen_transfer_verified: bool = False,
    ) -> dict[str, Any]:
        """Step a candidate primitive strictly through Levels 1 -> 5, recording
        every failure or rejection cleanly."""
        ph = IR.program_hash(prog)
        psha = hashlib.sha256(IR.canonical_program_json(prog).encode()).hexdigest()

        # Level 1: GENERATED
        level = "L1_GENERATED"

        # Level 2: EXECUTES (boundary stress + standalone run)
        bcheck = PI_V1.boundary_stress_test(prog, domain)
        if not bcheck["all_passed"]:
            rej = {
                "gen": gen, "task_id": task.get("task_id"), "domain": domain,
                "program_hash": ph, "origin_strategy": origin_strategy,
                "highest_level": level, "rejected_at": "L2_EXECUTES",
                "reason": "boundary_stress_failure", "failures": bcheck["failures"],
            }
            self.rejected_log.append(rej)
            return {"admitted": False, "record": rej, "val_ops": 0}
        level = "L2_EXECUTES"

        # Level 3: GENERALIZES (val + adv + novelty gate + untouched test)
        val_res = PI_V1.validate_candidate_primitive(
            prog, domain, existing_sigs, task.get("val"), task.get("adv")
        )
        if not val_res["valid"]:
            rej = {
                "gen": gen, "task_id": task.get("task_id"), "domain": domain,
                "program_hash": ph, "origin_strategy": origin_strategy,
                "highest_level": level, "rejected_at": "L3_GENERALIZES",
                "reason": val_res["reason"],
            }
            self.rejected_log.append(rej)
            return {"admitted": False, "record": rej, "val_ops": val_res["val_ops"]}

        test_ok = True
        if task.get("test"):
            test_ok = E.evaluate_on_test({"program": prog}, task)
        if not test_ok:
            rej = {
                "gen": gen, "task_id": task.get("task_id"), "domain": domain,
                "program_hash": ph, "origin_strategy": origin_strategy,
                "highest_level": level, "rejected_at": "L3_GENERALIZES",
                "reason": "failed_untouched_test_split",
            }
            self.rejected_log.append(rej)
            return {"admitted": False, "record": rej, "val_ops": val_res["val_ops"], "false_positive": True}
        level = "L3_GENERALIZES"

        # Level 4: IMPROVES_PERFORMANCE (verified marginal contribution)
        marginal_gain = None
        if baseline_solved_without is not None:
            unlocked = not baseline_solved_without
            ops_cut = (
                baseline_ops_without is not None
                and baseline_ops_without > 0
                and discovery_ops <= baseline_ops_without * 0.85
            )
            marginal_gain = {"unlocked_unsolved_task": unlocked, "ops_cut_15pct": ops_cut}
            if unlocked or ops_cut:
                level = "L4_IMPROVES_PERFORMANCE"

        # Level 5: TRANSFERS_UNSEEN (only granted when verified on unseen domain/family!)
        if level == "L4_IMPROVES_PERFORMANCE" and unseen_transfer_verified:
            level = "L5_TRANSFERS_UNSEEN"

        entry = {
            "id": f"v4_{domain[:3]}_g{gen}_{ph[:8]}",
            "version": "4.0.0",
            "domain": domain,
            "out_type": out_type,
            "origin_strategy": origin_strategy,
            "discovered_on_task": task.get("task_id"),
            "gen_discovered": gen,
            "highest_verified_maturity": level,
            "program": prog,
            "program_hash": ph,
            "program_sha256": psha,
            "behavioral_sig": val_res["sig"],
            "ast_size": val_res["ast_size"],
            "discovery_ops": discovery_ops,
            "validation_ops": val_res["val_ops"],
            "boundary_check": bcheck,
            "marginal_contribution": marginal_gain,
            "unseen_transfer_verified": unseen_transfer_verified,
        }
        self.registry[val_res["sig"]] = entry
        return {"admitted": True, "record": entry, "val_ops": val_res["val_ops"], "false_positive": False}

    def invent_failure_guided(
        self,
        task: dict[str, Any],
        state: dict[str, Any],
        budget_ops: int,
        rng: random.Random,
        mutate_state: bool = True,
        gen: int = 0,
    ) -> dict[str, Any]:
        """Run V4 multi-strategy autonomous invention (Semantic Decomposition ->
        Promoted Multi-Stage Depth-3 -> Quotiented Sub-Goal Stage-1), preserving
        all admitted AND rejected candidates with full op accounting."""
        total_ops = 0
        new_subprims = []

        # 1. Semantic Decomposition for list tasks (discovers missing companion primitives like running_min / cc_min_val)
        if task["out_type"] == "list" and total_ops < budget_ops:
            r_sd = self.base_inventor.invent_via_semantic_decomposition(
                task, state, budget_ops - total_ops, rng, mutate_state=mutate_state, gen=gen
            )
            total_ops += r_sd["ops"]
            new_subprims.extend(r_sd.get("new_subprimitives", []))
            if r_sd["solved"]:
                return {**r_sd, "ops": total_ops, "new_subprimitives": new_subprims}

        # 2. Promoted Multi-Stage Composition for non-graph int tasks (discovers depth-3 building blocks like horner_97_vec)
        if task["domain"] != "graph" and task["out_type"] == "int" and total_ops < budget_ops:
            r_pm = self.base_inventor.invent_via_promoted_multistage(
                task, state, min(160, budget_ops - total_ops), rng, mutate_state=mutate_state, gen=gen
            )
            total_ops += r_pm["ops"]
            new_subprims.extend(r_pm.get("new_subprimitives", []))
            if r_pm["solved"]:
                return {**r_pm, "ops": total_ops, "new_subprimitives": new_subprims}

        # 3. Quotiented Sub-Goal Stage-1 List Primitive Invention
        if total_ops < budget_ops:
            r_sg = self.base_inventor.invent_via_subgoal_stage1(
                task, state, budget_ops - total_ops, rng, virt_k=10, mutate_state=mutate_state, gen=gen
            )
            total_ops += r_sg["ops"]
            new_subprims.extend(r_sg.get("new_subprimitives", []))
            if r_sg["solved"]:
                return {**r_sg, "ops": total_ops, "new_subprimitives": new_subprims}

        return {"solved": False, "ops": total_ops, "new_subprimitives": new_subprims}

    def summary(self) -> dict[str, Any]:
        by_level = {lv: 0 for lv in MATURITY_LEVELS}
        for e in self.registry.values():
            by_level[e["highest_verified_maturity"]] += 1
        rej_reasons: dict[str, int] = {}
        for r in self.rejected_log:
            k = r["reason"]
            rej_reasons[k] = rej_reasons.get(k, 0) + 1
        return {
            "total_admitted": len(self.registry),
            "by_maturity_level": by_level,
            "total_rejected": len(self.rejected_log),
            "rejection_reasons": rej_reasons,
        }
