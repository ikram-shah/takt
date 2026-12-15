"""host-side client for takt-bridge (TCP 7070 -> /dev/takt on the QNX guest). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0

Usage from the sim:
    with TaktBridge(job_id=1, n_segments=3) as tb:        # BEGIN seg 0 + background heartbeats
        r = tb.check(seg=0, holds_mask=0, window=frames)  # frames: list of per-step feature lists
        if r["state"] == "RECOVER": ...                   # roll back to r["next"], pose r["pose"]
        tb.begin(seg=r["next"], pose_id=...)
If this process stalls or dies, heartbeats stop and takt-mgr's watchdog moves the cell to HOLD_SAFE.

Self-test against a running guest:  python3 bridge_client.py --selftest
"""
from __future__ import annotations

import argparse
import socket
import sys
import threading


class BridgeError(RuntimeError):
    pass


def _parse(line: str) -> dict:
    if not line.startswith("OK"):
        raise BridgeError(line)
    out = {}
    for tok in line[2:].split():
        if "=" in tok:
            k, v = tok.split("=", 1)
            out[k] = int(v, 0) if v.lstrip("-").isdigit() or v.startswith("0x") else v
    return out


class TaktBridge:
    def __init__(self, job_id: int, n_segments: int, host: str = "127.0.0.1", port: int = 7070,
                 budget_ms: int = 120000, hb_timeout_ms: int = 1000, hb_period_s: float = 0.2,
                 first_pose: int = 0, deadline_ms: int | None = None, attempts: int = 2, recovery: int = 1,
                 post_checker: int = 3, escalation: int = 1, pre_mask: int = 0):
        self.job, self.n = job_id, n_segments
        self.deadline_ms = deadline_ms if deadline_ms is not None else budget_ms   # per segment; required by takt-mgr
        # the rest of the action contract (takt_proto.h): retry budget, recovery 1 adaptive, judged by the client, hold safe
        self.contract = f"{attempts} {recovery} {post_checker} {escalation} {pre_mask}"
        self.budget_ms, self.hb_timeout_ms, self.hb_period_s = budget_ms, hb_timeout_ms, hb_period_s
        self.first_pose = first_pose
        self._sock = socket.create_connection((host, port), timeout=5)
        self._rf = self._sock.makefile("r")
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._hb: threading.Thread | None = None

    def _ask(self, req: str) -> str:
        with self._lock:
            self._sock.sendall((req + "\n").encode())
            line = self._rf.readline().strip()
        if not line:
            raise BridgeError("connection closed")
        return line

    def call(self, req: str) -> dict:
        return _parse(self._ask(req))

    def begin(self, seg: int, pose_id: int = 0) -> dict:
        return self.call(f"BEGIN {self.job} {seg} {self.n} {self.budget_ms} {self.hb_timeout_ms} {pose_id} {self.deadline_ms} {self.contract}")

    def result(self, seg: int, verdict: str, holds_mask: int) -> dict:
        return self.call(f"RESULT {self.job} {seg} {verdict} {holds_mask}")

    def check(self, seg: int, holds_mask: int, window: list[list[float]]) -> dict:
        nf = len(window[0])
        vals = " ".join(f"{v:.6g}" for row in window for v in row)
        return self.call(f"CHECK {self.job} {seg} {holds_mask} {len(window)} {nf} {vals}")

    def state(self) -> str:
        return self._ask("STATE")

    def release(self) -> dict:
        return self.call(f"RELEASE {self.job}")

    def _beat(self):
        while not self._stop.wait(self.hb_period_s):
            try:
                self._ask(f"HB {self.job}")
            except (OSError, BridgeError):
                return

    def start_heartbeats(self):
        self._stop.clear()
        self._hb = threading.Thread(target=self._beat, daemon=True)
        self._hb.start()

    def stop_heartbeats(self):
        self._stop.set()
        if self._hb:
            self._hb.join()

    def __enter__(self):
        self.begin(0, self.first_pose)
        self.start_heartbeats()
        return self

    def __exit__(self, *exc):
        self.stop_heartbeats()
        self._sock.close()


def _selftest(host: str, port: int, release_cmd: str | None = None) -> int:
    """release_cmd: on an image with the Takt security policy, RELEASE through the bridge must be refused (the bridge
    holds no takt:release) and the operator releases instead: release_cmd is run with {job} filled in"""
    import subprocess
    import time
    fails = 0

    def expect(name, cond, detail=""):
        nonlocal fails
        print(("PASS " if cond else "FAIL ") + name + ("" if cond else f": {detail}"))
        fails += 0 if cond else 1

    good = [[1.0, 0.0]] * 10
    half = [[0.0, 0.0]] * 9 + [[1.0, 0.0]] * 1   # 12 Dec rule: a failure (0.1) is retried (0.5 would hold: unsure)
    with TaktBridge(job_id=950, n_segments=3, host=host, port=port, hb_timeout_ms=600, first_pose=50) as tb:
        r = tb.check(0, 0, good)
        expect("py_check_commit", r["state"] == "COMMIT" and r["score_milli"] == 1000, r)
        tb.begin(1, 51)
        r = tb.check(1, 0b1, good)
        expect("py_check_commit_2", r["state"] == "COMMIT", r)
        tb.begin(2, 52)
        time.sleep(1.5)   # longer than hb_timeout_ms; background heartbeats must keep it alive
        expect("py_heartbeats_keep_alive", tb.state().startswith("OK state=RUN"), tb.state())
        r = tb.check(2, 0b10, half)
        expect("py_adaptive_rollback", r["state"] == "RECOVER" and r["next"] == 0 and r["pose"] == 50, r)
        for s in range(3):
            tb.begin(s)
            r = tb.check(s, (1 << s) - 1, good)
        expect("py_rerun_done", r["state"] == "DONE", r)
        if release_cmd is None:
            expect("py_release", tb.release()["state"] == "IDLE")
        else:
            try:
                tb.release()
                expect("py_release_refused_by_policy", False, "accepted")
            except BridgeError as e:
                ok = "EPERM" in str(e) and subprocess.run(release_cmd.format(job=950), shell=True).returncode == 0
                expect("py_release_refused_by_policy", ok and tb.state().startswith("OK state=IDLE"), str(e))
    # client stalls (no heartbeats): watchdog must take over
    tb = TaktBridge(job_id=951, n_segments=2, host=host, port=port, hb_timeout_ms=500)
    tb.begin(0)
    time.sleep(1.5)
    st = tb.state()
    expect("py_stall_watchdog_hold_safe", "state=HOLD_SAFE reason=watchdog" in st, st)
    try:
        tb.begin(1)
        expect("py_begin_refused_in_hold_safe", False, "accepted")
    except BridgeError as e:
        expect("py_begin_refused_in_hold_safe", "EBUSY" in str(e), str(e))
    if release_cmd is None:
        expect("py_operator_release", tb.release()["state"] == "IDLE")
    else:
        ok = subprocess.run(release_cmd.format(job=951), shell=True).returncode == 0
        expect("py_operator_release", ok and tb.state().startswith("OK state=IDLE"), tb.state())
    tb._sock.close()
    print(f"bridge_client selftest: {9 - fails} passed, {fails} failed")
    return fails


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=7070)
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--release-cmd", help="policy image: shell command that releases job {job} as the operator")
    a = ap.parse_args()
    sys.exit(_selftest(a.host, a.port, a.release_cmd) if a.selftest else 0)
