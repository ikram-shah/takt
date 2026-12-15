# insertion_sim_v3.py — plateau v3 SIMULATION settings: per-cell threshold re-set from good runs at the cell's own noise level.
# Uses the frozen v1 generator and v2 settings unchanged (adds splits at runtime). Frozen before any v3 training. SIMULATION, not physics.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import insertion_sim_v2 as v2
V3 = dict(
    sealed_test3=dict(n=10000, seed=9011, modes=["half_seated", "misaligned", "dropped", "popped", "jammed", "slip"], noise=["high"], fail_frac=0.20),
    calib_high=dict(n=1000, seed=9012, modes=["half_seated"], noise=["high"], fail_frac=0.0),        # good cycles only, the cell's own noise
    N_primary=200, N_also=[50, 1000],
)
for k in ("sealed_test3", "calib_high"): v2.SETTINGS[k] = V3[k]
def generate(split): return v2.generate(split)
