# Evidence

Runs on 2026-12-06, QNX 8.0 in QEMU (TCG) on the M1 Mac. **aarch64le is the target**; x86_64 was the stand-in
while the aarch64 packages were missing. Pass/fail only; the guest timestamps in the logs are wall-clock labels,
not measurements.

| file (in `aarch64/` and `x86_64/`) | what it shows |
|---|---|
| `qemu_boot_serial.log` | QNX serial console from boot: startup, devb, networking, sshd, "Startup complete" |
| `test_run.log` | full `scripts/run_on_vm.sh <arch>` transcript: unit, integration, host → guest bridge, host Python client, demo, slog2, plugin, priority negative control. 79 PASS, 0 FAIL on each arch (the control's expected inner failure is prefixed `control>`) |
| `state_trace.txt` | `takt-demo`: **N** three segments committed → DONE. **A** RUN → CHECK → COMMIT ×2, then CHECK → RECOVER (adaptive rollback to grasp, pose 100) → re-run → COMMIT → DONE. **B** heartbeats stop → watchdog → HOLD_SAFE, line stopped, fixture stays clamped, BEGIN refused, operator RELEASE. Includes `cat /dev/takt` and `cat /dev/takt/plc` |
| `slog2_excerpt.txt` | `slog2info -b takt` for the same run: every transition, checker scores, PLC actions, abilities-dropped probe |
| `integration_repeat5.log` | test_integration repeated 5× on fresh services: 13/13 each time |
| `aarch64/replay/demo_stdout.txt`, `aarch64/replay/demo_slog2.txt` | the recording behind the first replay page: `takt-demo` client output and the **complete** slog2 buffer of a fresh takt-mgr (start-up through scenarios N, A, B) |
| `aarch64/hello_smoke.txt` | smoke step 6: our `hello` (qcc -Vgcc_ntoaarch64le) run on the aarch64 guest over ssh |
