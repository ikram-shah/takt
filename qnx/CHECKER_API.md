# Checker API

The CHECK step of the supervisor can be swapped out. After each segment the client sends a **feature window**.
takt-mgr runs the loaded **checker** on it to get a **score**, turns the score into a **verdict** with two
thresholds, and applies the verdict to the state machine: COMMIT, RECOVER (adaptive rollback) or HOLD_SAFE.
Nothing else in the supervisor depends on which checker is loaded. The checker model from the Colab notebook
drops in as a plugin; neither takt-mgr nor the protocol changes.

```
client ──CHECK(job, seg, holds_mask, window)──▶ takt-mgr ──window──▶ checker.score() ──▶ score ∈ [0,1]
                                                     │                                       │
                                                     ◀──── verdict = thresholds(score) ◀─────┘
                                                     └─▶ takt_result(verdict, holds_mask) → COMMIT | RECOVER | HOLD_SAFE
```

## Feature window

`takt_window_t` (`include/takt_checker.h`):

| field | meaning |
|---|---|
| `n_frames` | number of time steps in the window, oldest first |
| `n_features` | values per time step |
| `x` | `n_frames * n_features` floats, row-major: `x[f * n_features + j]` is feature `j` at frame `f` |

- Limit: `n_frames * n_features <= TAKT_CHECK_MAX_VALUES` (2,048 floats = 8 KiB, raised from 1,024 on 2026-12-06 so R9's 128 × 16 window fits; tested at the cap and one value over it). Larger or empty windows are
  rejected with `EINVAL` before the checker runs.
- Feature order is a contract between the client that builds the window and the checker; takt-mgr doesn't look
  inside. The built-in checker assumes **feature 0 = the segment's goal flag** (1.0 = goal holds), which matches
  the Day 1 goal signals (grasp contact, lift height, insertion depth) computed per step in `takt/sim`.

## Checker interface

A checker is a `takt_checker_t`:

```c
typedef struct {
    uint32_t abi;            /* TAKT_CHECKER_ABI (1) */
    const char *name;        /* shown in `cat /dev/takt` and the slog2 log */
    int  (*init)(void **ctx, const char *config);                                /* optional */
    float (*score)(void *ctx, uint32_t segment, const takt_window_t *w);       /* required */
} takt_checker_t;
```

- `score` returns the confidence that `segment` worked, in [0, 1]. **NaN or out-of-range values count as 0.0**,
  which is FAILED, so a broken model fails safe and moves the cell to HOLD_SAFE.
- `segment` is the segment index (0 = first), so one model can serve every segment or switch heads per segment.
- `score` runs inside takt-mgr's single-threaded message loop and must not block. While it runs, heartbeats and
  watchdog pulses queue up.
- `init` runs once at start-up, **before takt-mgr drops its procmgr abilities**, so it can open model files and
  allocate memory then. `config` is the `-C` string given to takt-mgr.

## Score → verdict

| score | verdict | supervisor action |
|---|---|---|
| `>= worked` (default 0.80) | WORKED | COMMIT (DONE after the last segment) |
| `>= recoverable` (default 0.20) | RECOVERABLE | RECOVER to the earliest segment whose goal no longer holds (from `holds_mask`), if a retry is left; else HOLD_SAFE |
| below, NaN, out of range | FAILED | HOLD_SAFE, line stop |

Set the thresholds with `takt-mgr -W <worked> -R <recoverable>`.

## Plugins

A plugin is a shared object exporting one symbol:

```c
const takt_checker_t *takt_checker_entry(void);
```

Load it with `takt-mgr -c /path/to/libmy_checker.so [-C "config string"]`. takt-mgr refuses to start if
`dlopen` fails, the symbol is missing, or the ABI number doesn't match.

Template: `checkers/example_checker.c`, built as `build/<arch>/libtakt_example_checker.so`:

```c
#include "takt_checker.h"
static float score(void *ctx, uint32_t segment, const takt_window_t *w) { /* model here */ }
static const takt_checker_t desc = {TAKT_CHECKER_ABI, "my_model", 0, score};
const takt_checker_t *takt_checker_entry(void) { return &desc; }
```

Build: `qcc -Vgcc_ntoaarch64le -shared -fPIC -Iinclude -o libmy_checker.so my_checker.c`, or add a rule to
the Makefile.

### Dropping in the Colab checker model

**Real-data result:** on sealed real recordings (Toyota HSR handovers) the checker caught 40 of 65 failed steps and
flagged 1 of 24 good ones; see [`CLAIMS.md`](../CLAIMS.md) R1.
That model is gradient-boosted trees in Python and **has not yet been ported to a C plugin**, so no `-W`/`-R` pair is
recorded for it. The steps below are the plan for porting it. On QNX, the tested checkers are the built-in one and the
example plugin.

1. Export the trained model's weights to a plain array or file (no Python on the target).
2. Write `score()` as the model's forward pass in C over `w->x`. For a small MLP or 1-D conv this is a few
   loops; load weights in `init()` from the `-C` path.
3. Keep feature order and normalisation identical to training. Write them down here once they're fixed.
4. Test the plugin with `test_checker <plugin.so>`, which shows the loader accepts it, then run
   `guest.sh plugin` on the guest.

## Calling it

- devctl: `TAKT_DCMD_CHECK` with a `takt_check_hdr_t` followed by the floats. The reply is `takt_reply_t`,
  with `verdict` and `score_milli` (score × 1000) filled in. See `tests/takt_client.h:tk_check`.
- TCP (takt-bridge, port 7070): `CHECK <job> <seg> <holds_mask> <n_frames> <n_features> <v0> <v1> ...`
- A client can still send `RESULT` with its own verdict and skip the checker, e.g. to compare checkers off-line.

## Learned checker: `goal02_gbm` (`checkers/takt_gbm_checker.c`)
Gradient-boosted trees trained on REASSEMBLE (real robot, Goal 02). Results, parity test and caveats are in
`experiments/goal02_result.md`.
- **Feature order (fixed):** n_frames × 16 per frame: `0-2` force x,y,z [N], `3-5` torque x,y,z [Nm], `6` gripper
  width (sum of both fingers) [m], `7` |joint velocity| [rad/s], `8-14` joint efforts 1–7 [Nm], `15` elapsed time
  since segment start [s]. Frames are the segment resampled to a fixed grid: 128 frames for model R9 (2,048
  floats, exactly the cap) or 64 for R14 (1,024 floats). Raw values, no normalisation.
- **Config:** `-C "model=<path to .tkgb>;verbs=<verb of segment 0>,<verb of segment 1>,..."`, with verbs from
  pick|insert|remove|place (anything else counts as other).
- **Score:** 1 − P(fail). Bad window or NaN gives 0 (FAILED). With R9, `-W 0.188` matches the trained cut.
- **Build:** `qcc -Vgcc_ntoaarch64le -shared -fPIC -Iinclude -o libtakt_gbm_checker.so checkers/takt_gbm_checker.c -lm`.
  Model files are not in git (no weights in the repo).

## Built-in checker: `goal_fraction`
The score is the fraction of the last `min(n_frames, 10)` frames whose feature 0 is >= 0.5. It's a stand-in
baseline so the pipeline works end to end. It isn't the learned checker.
