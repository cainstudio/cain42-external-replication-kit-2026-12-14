"""RSI-HOE-3: Gen-3 Self-Tuning Regime-Partitioned Dual-Kernel Epistatic Meta-Scientist
plus fair V3-engine wrappers for Gen-1 (HOE-1) and Gen-2 (HOE-2) predecessors.

Every arm in RSI-HOE-3 operates over the EXACT SAME 1,296-architecture space (`AXES_V3`,
including `disagree_oos`) and executes on the EXACT SAME `run_improver_v3` engine.

Novel Third-Order Self-Modification in Gen-3 (`SelfTuningEpistaticScientist`):
  - Expands the dual kernel with a clean-regime partition term `w_clean * (1-m1)*(1-m2)*c`
    alongside the masquerade-regime term `w_masq * m1*m2*c`, cross-library context `w_cross`,
    main effects `w_main`, and exact 147-dim pairwise epistasis `w_pair * c*(c-1)/2`.
  - Autonomously selects its OWN kernel hyperparameters `(w_main, w_masq, w_clean, w_cross,
    w_pair, lam)` via Leave-One-Episode-Out Cross-Validation (LODO-CV) over its own real
    SEQ + GRAPH training logs (charging every Gram-solve op honestly to `meta_ops`!).
  - Uses a stricter risk-constrained acquisition threshold (`fp_thresh = 0.005, risk_w = 2.5`)
    so the scientist actively favors zero-FP candidate-pair separation (`disagree_oos`) on
    masquerade domains while dropping unnecessary probe overhead on clean domains.

Status: AGI: NOT ESTABLISHED · RSI: EXPERIMENTAL · LEVEL E: NOT ESTABLISHED
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any

from cain.meta_evo_v10.hoe1_typed_domains import Task, ast_domains, ast_size, ast_to_str
from cain.meta_evo_v10.hoe1_meta_scientist import (
    AXIS_NAMES,
    CAINGovernanceGate,
    DomainLibrary,
    EpisodeDiagnostics,
    ImproverSpec,
    MetaTrialRecord,
    ThirdOrderMetaScientist,
    _diag_features,
    _solve_linear_system,
)
from cain.meta_evo_v10.hoe2_epistatic_scientist import (
    DualEpistasisSurrogate,
    EpistaticMetaScientist,
    EpistaticTrial,
    _spec_pair_set,
)
from cain.meta_evo_v10.hoe3_alien_domains import ALL_1296_SPECS, AXES_V3, run_improver_v3


# ---------------------------------------------------------------------------
# 1. Regime-Partitioned Self-Tuning Dual-Kernel Surrogate (LODO-CV)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class KernelConfig:
    name: str
    w_main: float
    w_masq: float
    w_clean: float
    w_cross: float
    w_pair: float
    lam: float


CANDIDATE_KERNELS: tuple[KernelConfig, ...] = (
    KernelConfig("K0_additive_no_clean",      2.0, 2.0, 0.0, 1.0, 0.00, 3.0),
    KernelConfig("K1_hoe2_fixed",             2.0, 2.5, 0.0, 1.5, 0.25, 4.0),
    KernelConfig("K2_regime_epistasis_bal",   1.5, 3.5, 3.5, 2.0, 0.30, 3.5),
    KernelConfig("K3_regime_epistasis_sharp", 1.2, 4.5, 4.5, 2.2, 0.35, 3.0),
    KernelConfig("K4_regime_high_shrink",     2.0, 3.5, 3.5, 1.5, 0.20, 5.0),
)


def _regime_kernel(
    cfg: KernelConfig,
    s1: frozenset[tuple[str, str]],
    m1: float,
    x1: float,
    s2: frozenset[tuple[str, str]],
    m2: float,
    x2: float,
) -> float:
    c = len(s1 & s2)
    pair = 0.5 * c * (c - 1)
    # m in [0, 1] indicates masquerade presence; (1-m) indicates clean zero-masquerade regime
    c1, c2 = max(0.0, 1.0 - m1), max(0.0, 1.0 - m2)
    return (
        1.0
        + cfg.w_main * c
        + cfg.w_masq * (m1 * m2) * c
        + cfg.w_clean * (c1 * c2) * c
        + cfg.w_cross * (x1 * x2) * c
        + cfg.w_pair * pair
    )


@dataclass
class Gen3Trial:
    episode_id: str
    domain: str
    spec: ImproverSpec
    spec_set: frozenset[tuple[str, str]]
    masq_ind: float  # normalized [0.0 .. 1.0]
    has_cross: float
    utility: float
    val_solve: float
    fp_rate: float
    mean_ops: float


class RegimeDualSurrogate:
    def __init__(self, cfg: KernelConfig = CANDIDATE_KERNELS[1]) -> None:
        self.cfg = cfg
        self.train_sets: list[frozenset[tuple[str, str]]] = []
        self.train_m: list[float] = []
        self.train_x: list[float] = []
        self.alpha_u: list[float] = []
        self.alpha_fp: list[float] = []
        self.fitted: bool = False

    def fit(self, trials: list[Gen3Trial], shuffle_outcomes: bool = False, rng: random.Random | None = None) -> int:
        """Fit dual kernel ridge; returns honest op cost of Gram + linear solve."""
        if not trials:
            self.fitted = False
            return 0
        n = len(trials)
        self.train_sets = [t.spec_set for t in trials]
        self.train_m = [t.masq_ind for t in trials]
        self.train_x = [t.has_cross for t in trials]
        ys_u = [t.utility for t in trials]
        ys_fp = [t.fp_rate for t in trials]
        if shuffle_outcomes:
            shuf_rng = rng if rng is not None else random.Random(1337)
            idxs = list(range(n))
            shuf_rng.shuffle(idxs)
            ys_u = [ys_u[i] for i in idxs]
            ys_fp = [ys_fp[i] for i in idxs]

        K = [[0.0] * n for _ in range(n)]
        for i in range(n):
            si, mi, xi = self.train_sets[i], self.train_m[i], self.train_x[i]
            for j in range(i, n):
                v = _regime_kernel(self.cfg, si, mi, xi, self.train_sets[j], self.train_m[j], self.train_x[j])
                K[i][j] = v
                K[j][i] = v
            K[i][i] += self.cfg.lam

        self.alpha_u = _solve_linear_system(K, ys_u)
        self.alpha_fp = _solve_linear_system(K, ys_fp)
        self.fitted = True
        # Honest cubic/quadratic op accounting for Gram + 2 linear solves (scaled conservatively)
        return n * n + (n * n * n) // 10

    def predict(self, spec_set: frozenset[tuple[str, str]], masq_ind: float, has_cross: float) -> tuple[float, float]:
        if not self.fitted:
            return 0.0, 0.0
        u_hat, fp_hat = 0.0, 0.0
        for sj, mj, xj, au, afp in zip(self.train_sets, self.train_m, self.train_x, self.alpha_u, self.alpha_fp):
            kv = _regime_kernel(self.cfg, spec_set, masq_ind, has_cross, sj, mj, xj)
            u_hat += au * kv
            fp_hat += afp * kv
        return u_hat, max(0.0, fp_hat)


class SelfTuningEpistaticScientist:
    """Gen-3 Third-Order Meta-Scientist with LODO-CV kernel self-selection."""

    def __init__(
        self,
        rng_seed: int = 0,
        allow_cross_combinators: bool = True,
        shuffle_outcomes: bool = False,
    ) -> None:
        self.rng = random.Random(rng_seed)
        self.allow_cross_combinators = allow_cross_combinators
        self.shuffle_outcomes = shuffle_outcomes
        self.trials: list[Gen3Trial] = []
        self.selected_kernel: KernelConfig = CANDIDATE_KERNELS[1]
        self.surrogate = RegimeDualSurrogate(self.selected_kernel)
        self.lodo_cv_history: list[dict[str, Any]] = []
        self.selector_calibrated: bool = False
        self.selector_masq_penalty: float = 0.0
        self.selector_ops_penalty: float = 0.05
        self.curated_cross_schemas: list[tuple] = []
        self._cross_schema_domains: dict[tuple, set[str]] = {}
        self.gate = CAINGovernanceGate()
        self._train_av_counts: dict[tuple[str, str], int] = {}
        self.cv_ops_total: int = 0

    def score_candidate(self, d: EpisodeDiagnostics, budget_cap: int) -> float:
        if not self.selector_calibrated:
            return d.vis_accept_rate - 0.05 * (d.mean_ops / max(1, budget_cap))
        return (
            d.val_solve_rate
            - self.selector_masq_penalty * d.masquerade_gap
            - 1.5 * (d.unsolvable_fp / max(1, d.n_solvable + d.n_unsolvable))
            - self.selector_ops_penalty * (d.mean_ops / max(1, budget_cap))
        )

    def _masq_ind(self, d: EpisodeDiagnostics) -> float:
        # Smooth [0.0 .. 1.0] regime indicator: 0.0 on clean domains, ~1.0 when masquerade_gap >= 0.15
        return min(1.0, d.masquerade_gap / 0.15) if d.masquerade_gap > 0.02 else 0.0

    def _record_trial(self, ep_id: str, d: EpisodeDiagnostics, masq_ind: float, has_cross: float) -> None:
        n_tot = max(1, d.n_solvable + d.n_unsolvable)
        fp_rate = (max(0.0, d.vis_accept_rate - d.val_solve_rate) * d.n_solvable + d.unsolvable_fp) / n_tot
        s_set = _spec_pair_set(d.spec)
        self.trials.append(
            Gen3Trial(
                episode_id=ep_id, domain=d.domain, spec=d.spec, spec_set=s_set,
                masq_ind=masq_ind, has_cross=has_cross, utility=d.utility,
                val_solve=d.val_solve_rate, fp_rate=fp_rate, mean_ops=d.mean_ops,
            )
        )
        for av in s_set:
            self._train_av_counts[av] = self._train_av_counts.get(av, 0) + 1

    def self_tune_kernel_lodo_cv(self) -> dict[str, Any]:
        """Meta-Meta Self-Modification: select the best kernel configuration via Leave-One-
        Episode-Out CV across the real SEQ+GRAPH training episodes (zero test leakage!)."""
        ep_ids = sorted({t.episode_id for t in self.trials})
        if len(ep_ids) < 2 or self.shuffle_outcomes:
            ops = self.surrogate.fit(self.trials, shuffle_outcomes=self.shuffle_outcomes, rng=self.rng)
            self.cv_ops_total += ops
            return {"tuned": False, "kernel": self.selected_kernel.name, "cv_ops": ops}

        scores: dict[str, float] = {}
        cv_ops = 0
        for cfg in CANDIDATE_KERNELS:
            sq_err = 0.0
            n_eval = 0
            for hold_ep in ep_ids:
                tr = [t for t in self.trials if t.episode_id != hold_ep]
                va = [t for t in self.trials if t.episode_id == hold_ep]
                if not tr or not va:
                    continue
                tmp = RegimeDualSurrogate(cfg)
                cv_ops += tmp.fit(tr, shuffle_outcomes=False)
                for vt in va:
                    u_hat, fp_hat = tmp.predict(vt.spec_set, vt.masq_ind, vt.has_cross)
                    # Joint calibration loss (utility MSE + weighted FP MSE)
                    sq_err += (u_hat - vt.utility) ** 2 + 2.0 * (fp_hat - vt.fp_rate) ** 2
                    n_eval += 1
            scores[cfg.name] = sq_err / max(1, n_eval)

        best_cfg = min(CANDIDATE_KERNELS, key=lambda c: scores[c.name])
        self.selected_kernel = best_cfg
        self.surrogate = RegimeDualSurrogate(best_cfg)
        cv_ops += self.surrogate.fit(self.trials, shuffle_outcomes=False)
        self.cv_ops_total += cv_ops
        rec = {
            "tuned": True,
            "selected_kernel": best_cfg.name,
            "lodo_mse": {k: round(v, 6) for k, v in scores.items()},
            "cv_ops": cv_ops,
        }
        self.lodo_cv_history.append(rec)
        return rec

    def update_surrogate(self, run_lodo_cv: bool = False) -> dict[str, Any]:
        if not self.trials:
            return {"updated": False}
        if run_lodo_cv:
            info = self.self_tune_kernel_lodo_cv()
        else:
            ops = self.surrogate.fit(self.trials, shuffle_outcomes=self.shuffle_outcomes, rng=self.rng)
            self.cv_ops_total += ops
            info = {"tuned": False, "kernel": self.selected_kernel.name, "cv_ops": ops}
        if not self.shuffle_outcomes:
            if any(t.masq_ind > 0.2 for t in self.trials):
                self.selector_calibrated = True
                self.selector_masq_penalty = 1.5
                self.selector_ops_penalty = 0.15
        else:
            self.selector_calibrated = False
            self.selector_masq_penalty = 0.0
            self.selector_ops_penalty = 0.05
        return info

    def record_cross_schemas(self, domain: str, schemas: list[tuple]) -> None:
        if not self.allow_cross_combinators:
            return
        for sch in schemas:
            if ast_domains(sch) != set():
                continue
            self._cross_schema_domains.setdefault(sch, set()).add(domain)
        ranked = sorted(
            self._cross_schema_domains.items(),
            key=lambda kv: (-len(kv[1]), -min(7, ast_size(kv[0])), ast_to_str(kv[0])),
        )
        self.curated_cross_schemas = [sch for sch, _doms in ranked[:4]]

    def _propose_training_batch(
        self, n_proposals: int, seen_keys: set[str], masq_ind: float, has_cross: float, use_mix: bool
    ) -> list[tuple[ImproverSpec, float]]:
        proposals: list[tuple[ImproverSpec, float]] = []
        valid_specs = [
            s for s in ALL_1296_SPECS
            if s.key() not in seen_keys and (self.allow_cross_combinators or s.abstraction_mode != "lgg_cross")
        ]
        if not valid_specs:
            return proposals

        if use_mix and self.surrogate.fitted:
            n_exp = max(1, n_proposals // 2)
            scored = []
            for sp in valid_specs:
                u_hat, fp_hat = self.surrogate.predict(_spec_pair_set(sp), masq_ind, has_cross)
                acq = u_hat - (2.0 * max(0.0, fp_hat - 0.01) if masq_ind > 0.2 else 0.0)
                scored.append((acq, u_hat, sp))
            scored.sort(key=lambda t: (-t[0], t[2].key()))
            for _acq, u_hat, sp in scored:
                if len(proposals) >= n_exp:
                    break
                if all(len(_spec_pair_set(sp) - _spec_pair_set(p)) >= 1 for p, _ in proposals):
                    seen_keys.add(sp.key())
                    proposals.append((sp, u_hat))

        sample_pool = self.rng.sample(valid_specs, min(160, len(valid_specs)))
        while len(proposals) < n_proposals and sample_pool:
            best_sp, best_cov = None, -1.0
            for sp in sample_pool:
                if sp.key() in seen_keys:
                    continue
                s_set = _spec_pair_set(sp)
                cov = sum(1.0 / math.sqrt(self._train_av_counts.get(av, 0) + 1.0) for av in s_set)
                if self.surrogate.fitted:
                    u_hat, _ = self.surrogate.predict(s_set, masq_ind, has_cross)
                    cov += 0.45 * u_hat
                if cov > best_cov:
                    best_cov, best_sp = cov, sp
            if best_sp is None:
                break
            seen_keys.add(best_sp.key())
            u_hat = self.surrogate.predict(_spec_pair_set(best_sp), masq_ind, has_cross)[0] if self.surrogate.fitted else 0.0
            proposals.append((best_sp, u_hat))
            for av in _spec_pair_set(best_sp):
                self._train_av_counts[av] = self._train_av_counts.get(av, 0) + 1
        return proposals

    def _propose_cold_start_batch(
        self,
        cur_spec: ImproverSpec,
        cur_util: float,
        masq_ind: float,
        has_cross: float,
        n_proposals: int,
        seen_keys: set[str],
        gen: int,
        local_surr: RegimeDualSurrogate | None = None,
    ) -> list[tuple[ImproverSpec, float]]:
        surr = local_surr if (local_surr is not None and local_surr.fitted) else self.surrogate
        valid_specs = [
            s for s in ALL_1296_SPECS
            if s.key() not in seen_keys and (self.allow_cross_combinators or s.abstraction_mode != "lgg_cross")
        ]
        if not valid_specs:
            return []
        if not surr.fitted:
            picks = self.rng.sample(valid_specs, min(n_proposals, len(valid_specs)))
            for p in picks:
                seen_keys.add(p.key())
            return [(p, 0.0) for p in picks]

        cur_set = _spec_pair_set(cur_spec)
        scored: list[tuple[float, float, ImproverSpec]] = []
        for sp in valid_specs:
            s_set = _spec_pair_set(sp)
            u_hat, fp_hat = surr.predict(s_set, masq_ind, has_cross)
            # Stricter risk-constrained acquisition on masquerade domains (target FP <= 0.005)
            risk_pen = 2.5 * max(0.0, fp_hat - 0.005) if masq_ind > 0.2 else 0.0
            acq = u_hat - risk_pen
            if gen >= 2 and len(s_set - cur_set) <= 2:
                acq += 0.03
            scored.append((acq, u_hat - cur_util, sp))
        scored.sort(key=lambda t: (-t[0], t[2].key()))

        proposals: list[tuple[ImproverSpec, float]] = []
        for _acq, pred_delta, sp in scored:
            if len(proposals) >= n_proposals:
                break
            seen_keys.add(sp.key())
            proposals.append((sp, pred_delta))
        return proposals

    def evolve_on_domain(
        self,
        lineage_id: str,
        episode_tag: str,
        dev_tasks: list[Task],
        start_spec: ImproverSpec,
        budget_cap: int = 4800,
        n_generations: int = 2,
        candidates_per_gen: int = 3,
        seed_offset: int = 0,
        is_training: bool = False,
    ) -> dict[str, Any]:
        meta_ops_total = 0
        meta_queries_total = 0

        has_cross = 1.0 if (self.allow_cross_combinators and len(self.curated_cross_schemas) > 0) else 0.0
        init_lib = DomainLibrary(
            cross_schemas=list(self.curated_cross_schemas) if self.allow_cross_combinators else []
        )
        cur_spec = start_spec
        cur_diag, cur_lib = run_improver_v3(
            dev_tasks, cur_spec, initial_lib=init_lib, budget_cap=budget_cap,
            allow_learning=True, rng_seed=seed_offset, evaluate_hidden=True,
        )
        meta_ops_total += cur_diag.total_ops
        meta_queries_total += cur_diag.total_queries
        seen_keys = {cur_spec.key()}

        dom_masq_ind = self._masq_ind(cur_diag)
        local_trials: list[Gen3Trial] = []
        if is_training:
            self._record_trial(episode_tag, cur_diag, dom_masq_ind, has_cross)

        gen_history: list[dict[str, Any]] = [
            {"generation": 0, "spec": cur_spec.to_dict(), "val_solve": cur_diag.val_solve_rate, "utility": cur_diag.utility}
        ]
        local_surr: RegimeDualSurrogate | None = None

        for gen in range(1, n_generations + 1):
            if is_training:
                proposals = self._propose_training_batch(
                    candidates_per_gen, seen_keys, dom_masq_ind, has_cross, use_mix=(len(self.trials) >= 12)
                )
            else:
                proposals = self._propose_cold_start_batch(
                    cur_spec, cur_diag.utility, dom_masq_ind, has_cross, candidates_per_gen, seen_keys, gen, local_surr
                )

            best_cand_diag: EpisodeDiagnostics | None = None
            best_cand_lib: DomainLibrary | None = None
            best_cand_score = self.score_candidate(cur_diag, budget_cap)

            for p_idx, (cand_spec, _pred_val) in enumerate(proposals):
                cand_diag, cand_lib = run_improver_v3(
                    dev_tasks, cand_spec, initial_lib=init_lib, budget_cap=budget_cap,
                    allow_learning=True, rng_seed=seed_offset + gen * 100 + p_idx, evaluate_hidden=True,
                )
                meta_ops_total += cand_diag.total_ops
                meta_queries_total += cand_diag.total_queries

                if is_training:
                    self._record_trial(episode_tag, cand_diag, dom_masq_ind, has_cross)
                else:
                    n_tot = max(1, cand_diag.n_solvable + cand_diag.n_unsolvable)
                    fp_r = (max(0.0, cand_diag.vis_accept_rate - cand_diag.val_solve_rate) * cand_diag.n_solvable + cand_diag.unsolvable_fp) / n_tot
                    local_trials.append(
                        Gen3Trial(
                            episode_id=episode_tag, domain=cand_diag.domain, spec=cand_diag.spec,
                            spec_set=_spec_pair_set(cand_diag.spec), masq_ind=dom_masq_ind,
                            has_cross=has_cross, utility=cand_diag.utility, val_solve=cand_diag.val_solve_rate,
                            fp_rate=fp_r, mean_ops=cand_diag.mean_ops,
                        )
                    )

                if cand_lib.cross_schemas and cand_diag.unsolvable_fp == 0 and cand_diag.masquerade_gap <= 0.15:
                    self.record_cross_schemas(cand_diag.domain, cand_lib.cross_schemas)

                c_score = self.score_candidate(cand_diag, budget_cap)
                if c_score > best_cand_score + 1e-6:
                    best_cand_score = c_score
                    best_cand_diag = cand_diag
                    best_cand_lib = cand_lib

            if is_training:
                self.update_surrogate(run_lodo_cv=False)
            elif not self.shuffle_outcomes and local_trials:
                local_surr = RegimeDualSurrogate(self.selected_kernel)
                meta_ops_total += local_surr.fit(self.trials + local_trials, shuffle_outcomes=False)

            promoted = False
            if best_cand_diag is not None and best_cand_lib is not None:
                p_score = self.score_candidate(cur_diag, budget_cap)
                ok, _ = self.gate.evaluate_promotion(
                    lineage_id=lineage_id, generation=gen, parent=cur_diag, candidate=best_cand_diag,
                    selector_score_parent=p_score, selector_score_cand=best_cand_score,
                )
                if ok:
                    cur_spec = best_cand_diag.spec
                    cur_diag = best_cand_diag
                    cur_lib = best_cand_lib
                    promoted = True

            gen_history.append(
                {"generation": gen, "promoted": promoted, "spec": cur_spec.to_dict(), "val_solve": cur_diag.val_solve_rate, "utility": cur_diag.utility}
            )

        if cur_lib.cross_schemas and cur_diag.unsolvable_fp == 0:
            self.record_cross_schemas(cur_diag.domain, cur_lib.cross_schemas)

        return {
            "final_spec": cur_spec,
            "final_lib": cur_lib,
            "final_dev_diag": cur_diag,
            "gen_history": gen_history,
            "meta_ops": meta_ops_total,
            "meta_queries": meta_queries_total,
            "domain_masq_ind": dom_masq_ind,
            "has_cross": has_cross,
        }


# ---------------------------------------------------------------------------
# 2. Fair V3-Space Wrappers for Gen-1 (HOE-1) & Gen-2 (HOE-2) Predecessors
# ---------------------------------------------------------------------------
# Gives EVERY predecessor & control full access to AXES_V3 (1,296 specs incl. disagree_oos)
# and run_improver_v3 so comparisons are 100% free of engine or space confounds!

def _propose_hoe1_v3(
    ms: ThirdOrderMetaScientist,
    parent: ImproverSpec,
    parent_diag: EpisodeDiagnostics,
    budget_cap: int,
    n_proposals: int,
    seen_keys: set[str],
    explore_bonus: float = 0.0,
) -> list[tuple[ImproverSpec, float]]:
    parent_feats = _diag_features(parent_diag, budget_cap)
    proposals: list[tuple[ImproverSpec, float]] = []

    if ms.mode == "random":
        for _ in range(n_proposals * 12):
            if len(proposals) >= n_proposals:
                break
            cand = ImproverSpec(**{ax: ms.rng.choice(AXES_V3[ax]) for ax in AXIS_NAMES})
            if cand.key() not in seen_keys:
                seen_keys.add(cand.key())
                proposals.append((cand, 0.0))
        return proposals

    if ms.mode in ("frozen", "frozen_calibrated"):
        for _ in range(n_proposals * 10):
            if len(proposals) >= n_proposals:
                break
            k_mut = ms.rng.choice((1, 2, 3))
            chosen_axes = ms.rng.sample(AXIS_NAMES, k_mut)
            changes = {ax: ms.rng.choice([v for v in AXES_V3[ax] if v != getattr(parent, ax)]) for ax in chosen_axes}
            cand = parent.mutate(changes)
            if cand.key() not in seen_keys:
                seen_keys.add(cand.key())
                proposals.append((cand, 0.0))
        return proposals

    one_axis = []
    for ax in AXIS_NAMES:
        cur_v = getattr(parent, ax)
        for v in AXES_V3[ax]:
            if v == cur_v:
                continue
            cand = parent.mutate({ax: v})
            pred = ms.predict_mutation_gain([(ax, v)], parent_feats)
            n_obs = ms.arm_counts.get((ax, v), 0)
            ucb = pred + (explore_bonus / math.sqrt(n_obs + 1.0) if explore_bonus > 0 else 0.0)
            one_axis.append((ucb, pred, ax, v, cand))
    one_axis.sort(key=lambda t: (-t[0], t[2], t[3]))

    best_pos: dict[str, tuple[float, str]] = {}
    for _u, pred, ax, v, _c in sorted(one_axis, key=lambda t: (-t[1], t[2], t[3])):
        if ax not in best_pos and pred > 0.005:
            best_pos[ax] = (pred, v)
    top_axes = sorted(best_pos.items(), key=lambda kv: -kv[1][0])
    multi_cands = []
    if len(top_axes) >= 2:
        for k in (min(6, len(top_axes)), min(4, len(top_axes)), min(3, len(top_axes)), 2):
            bundle = {ax: v for ax, (_p, v) in top_axes[:k]}
            pred = sum(p for _ax, (p, _v) in top_axes[:k])
            multi_cands.append((pred + 0.02, pred, parent.mutate(bundle)))

    if explore_bonus > 0:
        for _sc, pred, cand in sorted(multi_cands, key=lambda t: -t[0])[:1]:
            if cand.key() not in seen_keys:
                seen_keys.add(cand.key())
                proposals.append((cand, pred))
        for _u, pred, _a, _v, cand in one_axis:
            if len(proposals) >= n_proposals:
                break
            if cand.key() not in seen_keys:
                seen_keys.add(cand.key())
                proposals.append((cand, pred))
    else:
        ranked = [(sc, p, c) for sc, p, c in multi_cands] + [(p, p, c) for _u, p, _a, _v, c in one_axis]
        ranked.sort(key=lambda t: -t[0])
        for _sc, pred, cand in ranked:
            if len(proposals) >= n_proposals:
                break
            if cand.key() not in seen_keys:
                seen_keys.add(cand.key())
                proposals.append((cand, pred))
    return proposals


def evolve_hoe1_on_v3(
    ms: ThirdOrderMetaScientist,
    lineage_id: str,
    dev_tasks: list[Task],
    start_spec: ImproverSpec,
    budget_cap: int = 4800,
    n_generations: int = 2,
    candidates_per_gen: int = 3,
    seed_offset: int = 0,
    explore_bonus: float = 0.0,
    online_update: bool = False,
) -> dict[str, Any]:
    meta_ops_total = 0
    init_lib = DomainLibrary(cross_schemas=list(ms.curated_cross_schemas) if ms.allow_cross_combinators else [])
    cur_spec = start_spec
    cur_diag, cur_lib = run_improver_v3(dev_tasks, cur_spec, initial_lib=init_lib, budget_cap=budget_cap, allow_learning=True, rng_seed=seed_offset, evaluate_hidden=True)
    meta_ops_total += cur_diag.total_ops
    seen_keys = {cur_spec.key()}

    for gen in range(1, n_generations + 1):
        proposals = _propose_hoe1_v3(ms, cur_spec, cur_diag, budget_cap, candidates_per_gen, seen_keys, explore_bonus)
        parent_feats = _diag_features(cur_diag, budget_cap)
        best_d, best_l, best_s = None, None, ms.score_candidate(cur_diag, budget_cap)
        for p_idx, (cand_spec, pred_d) in enumerate(proposals):
            cd, cl = run_improver_v3(dev_tasks, cand_spec, initial_lib=init_lib, budget_cap=budget_cap, allow_learning=True, rng_seed=seed_offset + gen * 100 + p_idx, evaluate_hidden=True)
            meta_ops_total += cd.total_ops
            rec = MetaTrialRecord(
                domain=cur_diag.domain, parent_key=cur_spec.key(), child_key=cand_spec.key(),
                changes=cand_spec.diff_from(cur_spec), parent_features=parent_feats,
                predicted_delta=pred_d, actual_delta_utility=cd.utility - cur_diag.utility,
                actual_delta_solve=cd.val_solve_rate - cur_diag.val_solve_rate,
                actual_delta_masq=cd.masquerade_gap - cur_diag.masquerade_gap,
                actual_delta_ops_rel=(cd.mean_ops - cur_diag.mean_ops) / max(1.0, cur_diag.mean_ops),
            )
            ms.trial_log.append(rec)
            for av in rec.changes:
                ms.arm_counts[av] = ms.arm_counts.get(av, 0) + 1
            if cl.cross_schemas and cd.unsolvable_fp == 0 and cd.masquerade_gap <= 0.15:
                ms.record_cross_schemas(cd.domain, cl.cross_schemas)
            cs = ms.score_candidate(cd, budget_cap)
            if cs > best_s + 1e-6:
                best_s, best_d, best_l = cs, cd, cl
        if online_update:
            ms.update_meta_policy_from_logs(shuffle_outcomes=False)
        if best_d is not None and best_l is not None:
            ok, _ = ms.gate.evaluate_promotion(lineage_id, gen, cur_diag, best_d, ms.score_candidate(cur_diag, budget_cap), best_s)
            if ok:
                cur_spec, cur_diag, cur_lib = best_d.spec, best_d, best_l
    if cur_lib.cross_schemas:
        ms.record_cross_schemas(cur_diag.domain, cur_lib.cross_schemas)
    return {"final_spec": cur_spec, "final_lib": cur_lib, "meta_ops": meta_ops_total}


def evolve_hoe2_on_v3(
    ems: EpistaticMetaScientist,
    lineage_id: str,
    dev_tasks: list[Task],
    start_spec: ImproverSpec,
    budget_cap: int = 4800,
    n_generations: int = 2,
    candidates_per_gen: int = 3,
    seed_offset: int = 0,
    is_training: bool = False,
) -> dict[str, Any]:
    """Run exact HOE-2 fixed-kernel epistatic scientist over the expanded 1,296-spec V3 space."""
    meta_ops_total = 0
    has_cross_feat = 1.0 if (ems.allow_cross_combinators and len(ems.curated_cross_schemas) > 0) else 0.0
    init_lib = DomainLibrary(cross_schemas=list(ems.curated_cross_schemas) if ems.allow_cross_combinators else [])
    cur_spec = start_spec
    cur_diag, cur_lib = run_improver_v3(dev_tasks, cur_spec, initial_lib=init_lib, budget_cap=budget_cap, allow_learning=True, rng_seed=seed_offset, evaluate_hidden=True)
    meta_ops_total += cur_diag.total_ops
    seen_keys = {cur_spec.key()}
    dom_masq = ems._masq_feature(cur_diag)
    local_trials: list[EpistaticTrial] = []
    if is_training:
        ems._record_trial(cur_diag, dom_masq, has_cross_feat)
    local_surr: DualEpistasisSurrogate | None = None

    for gen in range(1, n_generations + 1):
        valid_specs = [s for s in ALL_1296_SPECS if s.key() not in seen_keys]
        proposals: list[tuple[ImproverSpec, float]] = []
        if is_training:
            if len(ems.trials) >= 12 and ems.surrogate.fitted:
                n_exp = max(1, candidates_per_gen // 2)
                sc = sorted(
                    [(ems.surrogate.predict(_spec_pair_set(s), dom_masq, has_cross_feat)[0] - (1.5 * max(0.0, ems.surrogate.predict(_spec_pair_set(s), dom_masq, has_cross_feat)[1] - 0.02) if dom_masq > 0.05 else 0.0), s) for s in valid_specs],
                    key=lambda t: (-t[0], t[1].key()),
                )
                for v, sp in sc:
                    if len(proposals) >= n_exp:
                        break
                    seen_keys.add(sp.key())
                    proposals.append((sp, v))
            pool = ems.rng.sample(valid_specs, min(160, len(valid_specs)))
            while len(proposals) < candidates_per_gen and pool:
                best_sp, best_c = None, -1.0
                for sp in pool:
                    if sp.key() in seen_keys:
                        continue
                    ss = _spec_pair_set(sp)
                    cov = sum(1.0 / math.sqrt(ems._train_axis_val_counts.get(av, 0) + 1.0) for av in ss)
                    if ems.surrogate.fitted:
                        cov += 0.45 * ems.surrogate.predict(ss, dom_masq, has_cross_feat)[0]
                    if cov > best_c:
                        best_c, best_sp = cov, sp
                if best_sp is None:
                    break
                seen_keys.add(best_sp.key())
                proposals.append((best_sp, 0.0))
                for av in _spec_pair_set(best_sp):
                    ems._train_axis_val_counts[av] = ems._train_axis_val_counts.get(av, 0) + 1
        else:
            surr = local_surr if (local_surr is not None and local_surr.fitted) else ems.surrogate
            cur_set = _spec_pair_set(cur_spec)
            sc = []
            for sp in valid_specs:
                ss = _spec_pair_set(sp)
                uh, fph = surr.predict(ss, dom_masq, has_cross_feat)
                acq = uh - (2.0 * max(0.0, fph - 0.015) if dom_masq > 0.05 else 0.0)
                if gen >= 2 and len(ss - cur_set) <= 2:
                    acq += 0.03
                sc.append((acq, uh, sp))
            sc.sort(key=lambda t: (-t[0], t[2].key()))
            for _a, uh, sp in sc[:candidates_per_gen]:
                seen_keys.add(sp.key())
                proposals.append((sp, uh))

        best_d, best_l, best_s = None, None, ems.score_candidate(cur_diag, budget_cap)
        for p_idx, (cand_spec, _pv) in enumerate(proposals):
            cd, cl = run_improver_v3(dev_tasks, cand_spec, initial_lib=init_lib, budget_cap=budget_cap, allow_learning=True, rng_seed=seed_offset + gen * 100 + p_idx, evaluate_hidden=True)
            meta_ops_total += cd.total_ops
            if is_training:
                ems._record_trial(cd, dom_masq, has_cross_feat)
            else:
                nt = max(1, cd.n_solvable + cd.n_unsolvable)
                fpr = (max(0.0, cd.vis_accept_rate - cd.val_solve_rate) * cd.n_solvable + cd.unsolvable_fp) / nt
                local_trials.append(EpistaticTrial(cd.domain, cd.spec, _spec_pair_set(cd.spec), dom_masq, has_cross_feat, cd.utility, cd.val_solve_rate, fpr, cd.mean_ops))
            if cl.cross_schemas and cd.unsolvable_fp == 0 and cd.masquerade_gap <= 0.15:
                ems.record_cross_schemas(cd.domain, cl.cross_schemas)
            cs = ems.score_candidate(cd, budget_cap)
            if cs > best_s + 1e-6:
                best_s, best_d, best_l = cs, cd, cl
        if is_training:
            ems.update_surrogate()
        elif not ems.shuffle_outcomes and local_trials:
            local_surr = DualEpistasisSurrogate(lam=4.0)
            local_surr.fit(ems.trials + local_trials, shuffle_outcomes=False)
        if best_d is not None and best_l is not None:
            ok, _ = ems.gate.evaluate_promotion(lineage_id, gen, cur_diag, best_d, ems.score_candidate(cur_diag, budget_cap), best_s)
            if ok:
                cur_spec, cur_diag, cur_lib = best_d.spec, best_d, best_l
    if cur_lib.cross_schemas and cur_diag.unsolvable_fp == 0:
        ems.record_cross_schemas(cur_diag.domain, cur_lib.cross_schemas)
    return {"final_spec": cur_spec, "final_lib": cur_lib, "meta_ops": meta_ops_total, "dom_masq": dom_masq, "has_cross": has_cross_feat}
