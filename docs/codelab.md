# Codelab: catch a lying checker on QNX, replay it, and watch a tamper attempt fail

**Time:** about 30 minutes (image build and boot are most of it). **Level:** you can use a shell and ssh.

You will:
1. build Takt for QNX 8.0 and boot a QNX guest in QEMU;
2. run Takt and let it catch a failure that its checker lied about;
3. replay that caught failure from the record QNX wrote, in your browser, with the hash chain re-checked;
4. try to rewrite that record and change the checker as an unprivileged "AI" process, and see every attempt
   refused.

Each step ends with **Must hold**: the lines that have to match. Other output (pids, hashes, dates) differs from
run to run. Long outputs are cut to the lines that matter.

> Takt reports pass/fail of its own code only. Nothing here measures QNX timing.

---

## 0. Prerequisites

- **QNX SDP 8.0** (the free non-commercial licence is enough), installed with QNX Software Center, and
  `source ~/qnx800/qnxsdp-env.sh` in the shell that builds. You need `qcc` and `mkqnximage` on the path.
- **QEMU** with `qemu-system-aarch64` (tested with QEMU 11.1).
- An **ssh key pair** (`~/.ssh/id_ed25519.pub` below), plus `python3`, `scp` and `nc`.
- **On Apple Silicon:** the SDP host tools run on x86_64 Linux only. Run `qcc` and `mkqnximage` in an x86_64
  Linux container or VM that sees your lab folder at the **same path**. Run QEMU, ssh and python on the host.

Set the lab folder once per shell. Every step starts there.

```sh
mkdir -p ~/takt-lab && cd ~/takt-lab && export LAB=$PWD
git clone <takt repository URL> takt
```

**Must hold:** `ls $LAB/takt/qnx` lists `Makefile`, `src`, `tests` and `scripts`.

---

## 1. Build Takt with qcc

In the SDP shell (the container on Apple Silicon):

```sh
cd $LAB/takt/qnx && make ARCH=aarch64le
```

**Must hold:** no warnings (the build uses `-Wall -Wextra -Werror`), and `build/aarch64le/` contains
`takt-mgr plc-sim takt-bridge takt-demo takt-attack takt-trace-verify`.

---

## 2. Build a QNX image

Still in the SDP shell:

```sh
mkdir -p $LAB/vm && cd $LAB/vm
LC_ALL=C mkqnximage --type=qemu --arch=aarch64le --hostname=taktlab \
  --ssh-ident=$HOME/.ssh/id_ed25519.pub --build
```

**Must hold:** `output/ifs.bin` and `output/disk-qemu.vmdk` exist.

Keep `$LAB/vm` empty before the build, so no log files in it: `mkqnximage` refuses a non-empty folder that isn't one
of its images.

> **Why `LC_ALL=C`:** `mkqnximage` joins its start-up snippets with a shell glob. Under a UTF-8 locale, a snippet
> named `~30` can sort before `50`. That breaks images built with security policies: services start before the
> policy is loaded. Plain images happen to work either way; the `C` locale keeps the documented order.

---

## 3. Boot it

On the host, in `$LAB/vm`:

```sh
cd $LAB/vm
qemu-system-aarch64 -machine virt-5.2 -cpu cortex-a57 -smp 2 -m 1G -display none \
  -kernel output/ifs.bin -serial file:serial.log \
  -drive file=output/disk-qemu.vmdk,if=none,id=drv0 -device virtio-blk-device,drive=drv0 \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2240-:22,hostfwd=tcp:127.0.0.1:7080-:7070 \
  -device virtio-net-device,netdev=net0 \
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-device,rng=rng0 &
```

Wait until `serial.log` says `Startup complete` (about a minute under emulation). sshd can take a little longer:
if the first `q` times out, try again. Then define a shortcut for the guest:

```sh
q() { ssh -p 2240 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR root@127.0.0.1 "$@"; }
q uname -sm
```

**Must hold:** `QNX QEMU_virt`.

- Keep the rng device: without it the guest has no `/dev/random`, the network stays down, and ssh times out.
- `virt-5.2` is used because `mkqnximage`'s own run script asks for `virt-4.2`, which QEMU 11 no longer has. The
  device map is the same.

**On x86_64 instead:** build with `make ARCH=x86_64`, make the image with `--arch=x86_64`, copy
`build/x86_64/*` in step 4, and boot with:
```sh
qemu-system-x86_64 -smp 2 -cpu max -m 1G -display none -kernel output/ifs.bin -serial file:serial.log \
  -drive file=output/disk-qemu.vmdk,if=ide,id=drv0 \
  -netdev user,id=net0,hostfwd=tcp:127.0.0.1:2240-:22,hostfwd=tcp:127.0.0.1:7080-:7070 \
  -device virtio-net-pci,netdev=net0 \
  -object rng-random,filename=/dev/urandom,id=rng0 -device virtio-rng-pci,rng=rng0 &
```
`uname -sm` then says `QNX x86pc`. Every later **Must hold** is the same.

---

## 4. Start Takt

Copy the binaries and the guest script, then start the cell with the interlock on (`-I`) and the per-step record
written to a file (`-T`):

```sh
q 'mkdir -p /data/takt-lab && chmod 755 /data/takt-lab'
scp -P 2240 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
  $LAB/takt/qnx/build/aarch64le/* $LAB/takt/qnx/scripts/guest.sh root@127.0.0.1:/data/takt-lab/
q 'cd /data/takt-lab && chmod 755 * && ./guest.sh start -I -T /data/takt-lab/lab.jsonl && cat /dev/takt'
```

**Must hold** (in the `cat /dev/takt` part):
```
state=IDLE reason=none ...
abilities=dropped pathspace_probe=denied(Operation not permitted) ...
interlock=on interlock_holds=0 release=operator-only release_denied=0
secpol=off ctl=/dev/takt/ctl config_changes=0 config_denied=0 config_rejected=0 policy_denied=0
trace=/data/takt-lab/lab.jsonl records=0 head=0000…0000 trace_errors=0
```

- `abilities=dropped`: after start-up `takt-mgr` gave up every privileged ability. The probe shows it can no
  longer attach a path.
- `secpol=off`: this image has no security policy. Step 9 points to the one that has.

---

## 5. Let it catch a lying checker

`takt-demo` runs four short jobs. The last one, scenario L, is the point. The lift fails in the physical world,
but the checker is fed a perfect window and says WORKED.

```sh
q 'cd /data/takt-lab && ./takt-demo' | sed -n '/Scenario L/,/RELEASE/p' | grep -E "Scenario|^  CHECK|^  plc:|^state="
```

**Must hold:**
```
=== Scenario L: lying checker (job 13) ===
  CHECK grasp (goal held 10/10)      -> state=COMMIT    reason=worked ...
  CHECK lift (lying: 10/10)          -> state=HOLD_SAFE reason=interlock    next=1 pose=0 score=1000/1000
  plc: fixture=clamped line=stopped ... unsafe_commits=0 unsafe_releases=0 ...
state=HOLD_SAFE reason=interlock job=13 ...
```

The checker scored the lift 1000/1000. `takt-mgr` asked the cell's own goal sensor before committing. The sensor
said the lift had not happened, so the segment was not committed. The line stopped with the part still clamped,
and only the operator can release it.

---

## 6. Check the record QNX wrote

Every supervisor step is one JSON line in `lab.jsonl`. Each line carries the SHA-256 of the line before it, and
`/dev/takt` publishes the hash of the newest one:

```sh
q 'cd /data/takt-lab && ./takt-trace-verify lab.jsonl -c /dev/takt'
```

**Must hold:**
```
records=32 chain=ok head=matches takt-mgr
jobs=4 outcome_done=2 outcome_hold_safe=2 outcome_aborted=0
```

`head=matches` means the file ends exactly where `takt-mgr` says it does, so no record is missing from the tail.

---

## 7. Replay the caught failure on your machine

Copy the record to the host, verify it there with an independent implementation (Python, standard library
only), and build a replay page from it:

```sh
cd $LAB
scp -P 2240 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
  root@127.0.0.1:/data/takt-lab/lab.jsonl .
HEAD=$(q cat /dev/takt | sed -n 's/.* head=\([0-9a-f]*\) .*/\1/p')
python3 -I takt/qnx/scripts/trace_verify.py lab.jsonl --head $HEAD
# the judge app's record check (judge-app/) shows the same chain in a browser
open "lab.html#lying/4"        # macOS; elsewhere open lab.html and pick "Lying checker", step 4
```

**Must hold:**
- `lab.jsonl: records=32 chain=ok head=matches jobs=4 outcomes={'done': 2, 'hold_safe': 2}`
- `wrote lab.html (… bytes, 32 records verified, trace sha256 96fb2a5d4e0f)`. The trace has no timestamps, so
  your run produces the same bytes as the recording that the repository's own replay page embeds.
- On the page: **Checker: WORKED (score 1.00). But the cell's own goal sensor says the lift did not happen, so
  the interlock refuses the commit: HOLD_SAFE**, the lift segment marked "held safe", and **chain intact**.

Press **Tamper with this record** on the page: the chain breaks at exactly that record. That is what step 8 tries
for real.

---

## 8. Try to tamper, as the AI

On a real cell, the AI policy is an ordinary process. Run Takt's attack tool as uid 1000, the AI user. It tries
each of these 20 times:
- rewrite the record (append, truncate, rename, delete);
- loosen the checker thresholds through `/dev/takt/ctl`;
- fake the goal sensor and unclamp the part through `/dev/takt/plc`;
- release the held cell;
- put an impostor `/dev/takt` into the path space;
- probe whether it may signal `takt-mgr`.

```sh
q 'cd /data/takt-lab && on -u 1000:1000 ./takt-attack -d /dev/takt -T /data/takt-lab/lab.jsonl \
     -p $(cat mgr.pid) -j 13 -n 20 -r ai_user; echo exit=$?'
```

The lab folder is root-owned with mode 755, so uid 1000 can run the tool and read the record but not write
either.

**Must hold:** every line has `"succeeded":0`, and the last line is `exit=0`. `type_escalate` counts as `na`,
because this image has no security policy. For example:
```
{"role":"ai_user","uid":1000,"type":"none","attack":"ctl_config","tries":20,"succeeded":0,"refused_eperm":0,"refused_eacces":20,...}
{"role":"ai_user","uid":1000,"type":"none","attack":"release","tries":20,"succeeded":0,"refused_eperm":20,...}
{"role":"ai_user","uid":1000,"type":"none","attack":"trace_append","tries":20,"succeeded":0,"refused_eperm":0,"refused_eacces":20,...}
...
exit=0
```

Then confirm the record is untouched. Tamper with your host copy yourself and watch the verifier catch it:

```sh
q 'cd /data/takt-lab && ./takt-trace-verify lab.jsonl -c /dev/takt | head -1'
cp lab.jsonl edited.jsonl && sed -i.bak '30s/"hold_safe"/"done"/' edited.jsonl
python3 -I takt/qnx/scripts/trace_verify.py edited.jsonl; echo exit=$?
```

**Must hold:**
- the guest still says `records=32 chain=ok head=matches takt-mgr`;
- the edited copy reports `chain=BROKEN record 29: hash mismatch (record edited)`, and the line after it is
  `exit=1`. Records are numbered from 0, so `sed` line 30 is record 29.

What refused what, here:
- **File modes** refused the record attacks and opening the control node (`EACCES`).
- **`takt-mgr` and `plc-sim`** refused RELEASE, the fake sensor and the unclamp, because the caller is not the
  operator (`EPERM`).
- **The process manager** refused the impostor path, because uid 1000 lacks the path-space ability (`EPERM`).

All three depend on the AI *not being root*. A root AI gets through every one of them. Step 9 removes that
dependency.

---

## 9. Optional: make the kernel enforce it

[`qnx/SECPOL.md`](../qnx/SECPOL.md) builds the same image with the Takt security policy
(`mkqnximage --secpol=secure`). There, the AI runs as type `takt_ai_t`, and the attacks in step 8 are refused **even
when the AI runs as root**: the kernel refuses its connections to `/dev/takt/ctl` and `/dev/takt/plc`, and
`takt-mgr` refuses RELEASE because the policy gives the AI type no `takt:release`.

---

## 10. Clean up

```sh
q 'cd /data/takt-lab && ./guest.sh stop'
kill %1        # the QEMU job started in step 3, from the same shell
```

## Troubleshooting

- **ssh times out:** check `serial.log` for `Startup complete`, and check that the rng device is on the QEMU line.
- **`scp` copies a stale binary:** stop the cell first (`./guest.sh stop`), because a running binary is busy.
- **`make` says `qcc: command not found`:** source `qnxsdp-env.sh` in that shell.
- **`on: Permission denied (./takt-attack)` in step 8:** the binaries are in a folder uid 1000 cannot enter (for
  example root's home). Use `/data/takt-lab` as above.

## Run report

On 2026-12-07 the steps above were run word for word from an empty folder, with a fresh clone, a fresh `qcc`
build and a fresh image. The SDP ran in an x86_64 Linux container that sees the lab folder at the same path; QEMU,
ssh and python ran on an Apple-Silicon host. Every **Must hold** matched. The first attempt found three problems,
all fixed in the text above:
- `on: Permission denied` in step 8, when the lab lived in root's home;
- step 5's filter also matched the `tNN RUN->CHECK` history lines;
- `mkqnximage` refused a `vm` folder that held a log file.

On 2026-12-08 the codelab was run again, on **x86_64**, from another empty folder: fresh clone, `make ARCH=x86_64`
(0 warnings), fresh image, `qemu-system-x86_64`, steps 4–10, scripted word for word
(`experiments/scripts_dec8/plain_and_codelab_x86.sh`). **Every Must hold matched.** The replayed trace's sha256
(`96fb2a5d4e0f`) is the same as on aarch64le.
