# Held-out sim failure types — contract (SIMULATION)

`experiments/system/sim/heldout_types.py` must define:

```python
MODES: list[str]                 # held-out failure type names (none may be: success, half_seated, misaligned, dropped, popped, jammed, slip)
SOURCES: dict[str, str]          # mode -> the published taxonomy / paper it comes from, and which category in it
def cycle(rng, mode, noise) -> tuple[np.ndarray, float, dict]:
    """rng: np.random.Generator; noise: 'low' | 'mid' | 'high'.
    Returns x: float32 array (128, 12) with channels insertion_sim.CH = Fx Fy Fz Tx Ty Tz grip x y z eff1 eff2,
            dur: seconds,
            state: dict(seat=float in [0,1] (1 = fully seated), present=bool (part still at the hole),
                        tilt_deg=float (part tilt after release), lateral_mm=float (offset of the part from the hole axis))"""
```

Rules:
- The generator is `experiments/plateau/sim/insertion_sim.py` (frozen; import it, never edit it). Its `cycle(rng, mode, noise)`
  returns `(x, dur)` for modes `success, half_seated, misaligned, dropped, jammed, slip`; use it as a base and modify the
  trace, or write the trace from scratch in the same units and timeline (see its header comment).
- Magnitudes must stay physically plausible for a small connector/peg insertion with a 6-axis wrist F/T sensor.
- Each mode must be a *distinct mechanism* from a published robot-failure taxonomy, not a renamed existing mode.
- Some modes should be subtle in the robot channels (that is realistic): the state dict carries the truth for the sensors.
- Deterministic given `rng`. No other files read at runtime.
