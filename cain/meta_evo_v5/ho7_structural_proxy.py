"""HO-7 structural proxy: can a zero-adaptation feature rule reproduce the
expensive cold-start board's choice?

Cold-start selection costs ~406k ops (15.8x one confirmation run).  This script
tests a static rule over architecture features:

    prefer sequential_racing and agnostic_synergy;
    tie-break by lower cand_cap, then lower screen_k, then name.

Selection cost: 0 adaptation ops (feature lookup only).  The rule is induced
from the same 6-candidate development board, so it is a *proxy hypothesis*, not
yet an out-of-sample-validated selector.
"""
from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, "/root/cain-studio-platform")
from cain.meta_evo_v5.lodo_meta_evolver_v5 import V5_BASE_ARCHITECTURES

OUT = pathlib.Path("/root/cain-studio-platform/CAIN42_RSI_HO7_2026-12-12")
COLD_BOARD = {
    "L4_M1_EIG_STRATIFIED_SYNERGY": 0.9167,
    "L4_M2_CURRICULUM_RACING": 0.9167,
    "L4_M3_THOMPSON_DISTILL": 0.9167,
    "L2_Q0_GREEDY": 0.5625,
    "L3_Q1_COUPLED": 0.1667,
    "L4_V4_SPECIALIST_QSTAR": 0.0833,
}


def score(arch):
    # Structural prior: mechanisms that actually adapt (racing + synergy) first.
    return (
        1 if arch.get("sequential_racing") else 0,
        1 if arch.get("agnostic_synergy") else 0,
        -int(arch.get("cand_cap", 99)),
        -int(arch.get("screen_k", 99)),
    )


def main():
    ranked = sorted(V5_BASE_ARCHITECTURES.items(),
                    key=lambda kv: (score(kv[1]), kv[0]), reverse=True)
    selected = ranked[0][0]
    payload = {
        "schema": "cain42.rsi_ho7.structural_proxy.v1",
        "rule": "sequential_racing && agnostic_synergy; then lower cand_cap, lower screen_k, name",
        "selection_cost_ops": 0,
        "ranking": [{"name": n, "features": {"sequential_racing": a.get("sequential_racing"),
                                               "agnostic_synergy": a.get("agnostic_synergy"),
                                               "cand_cap": a.get("cand_cap"),
                                               "screen_k": a.get("screen_k")},
                      "coldstart_final": COLD_BOARD.get(n)} for n, a in ranked],
        "selected": selected,
        "coldstart_selected": "L4_M2_CURRICULUM_RACING",
        "matches_coldstart": selected == "L4_M2_CURRICULUM_RACING",
        "caveat": "Rule induced from the same 6-candidate development board; out-of-sample candidate validation is not yet done.",
    }
    (OUT / "HO7_STRUCTURAL_PROXY.json").write_text(json.dumps(payload, indent=1) + "\n")
    print(json.dumps(payload, indent=1))


if __name__ == "__main__":
    main()
