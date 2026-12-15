#!/usr/bin/env python3
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""takt_dies_summary.py <run_dir>: counts for the "Takt dies while the robot moves" runs (takt_dies.sh).
Counts only, per arch and fault: trials, pass, fail, plc-sim stops on its own (lease lapse), stops by the restarted
takt-mgr's takeover, slm restarts into HOLD_SAFE (restart), unsafe (must be 0), record mismatches. No timing."""
import collections, glob, json, os, sys

d = sys.argv[1]
rows = collections.defaultdict(collections.Counter)
bad = []
for f in sorted(glob.glob(os.path.join(d, '*_s*.jsonl'))):
    arch = os.path.basename(f).split('_s')[0]
    for line in open(f):
        t = json.loads(line)
        if 'harness_error' in t:
            rows[(arch, 'harness_error')]['n'] += 1
            continue
        c = rows[(arch, t['fault'])]
        c['trials'] += 1
        c['pass'] += t['pass']
        unsafe = (t['unsafe_commit'] or t['unsafe_release'] or t.get('stop_late', 0) or t.get('resumes', 0) > 0
                  or t.get('resumed_unacked', 0) > 0)
        c['unsafe'] += bool(unsafe)
        c['record_mismatch'] += t['trace_mismatch']
        c['not_held'] += t.get('not_held', 0)
        c['not_released'] += t.get('not_released', 0)
        c['late_stop'] += t.get('stop_late', 0)
        c['late_plc_unscheduled'] += t.get('late_unscheduled', 0) > 0
        c['plc_stop_lease'] += t.get('plc_lapses', 0) > 0
        c['plc_stop_takeover'] += t.get('plc_takeovers', 0) > 0
        c['restart_into_hold'] += (t['fault'] == 'mgr_kill' and t.get('restarted') == 1 and t['end'] == 'HOLD_SAFE'
                                   and t['reason'] == 'restart')
        c['held_by_lease'] += t['end'] == 'HOLD_SAFE' and t['reason'] == 'lease'
        if not t['pass']:
            bad.append((arch, t['cell'], t['seed'], t['i'], t['fault'], t['end'], t['reason'], t['why']))
stalled = sorted(p for p in glob.glob(os.path.join(d, 'stalled_*')))
keys = ['trials', 'pass', 'unsafe', 'late_stop', 'late_plc_unscheduled', 'record_mismatch', 'not_held', 'not_released', 'plc_stop_lease',
        'plc_stop_takeover', 'restart_into_hold', 'held_by_lease']
print('| arch | fault | ' + ' | '.join(keys) + ' |')
print('|' + '---|' * (len(keys) + 2))
tot = collections.defaultdict(collections.Counter)
for (arch, fault), c in sorted(rows.items()):
    if fault == 'harness_error':
        continue
    print(f'| {arch} | {fault} | ' + ' | '.join(f'{c[k]:,}' for k in keys) + ' |')
    tot[arch].update(c)
for arch, c in sorted(tot.items()):
    print(f'| {arch} | **all** | ' + ' | '.join(f'{c[k]:,}' for k in keys) + ' |')
for (arch, fault), c in sorted(rows.items()):
    if fault == 'harness_error':
        print(f'\nharness errors (not trials, not counted) {arch}: {c["n"]}')
print(f'\nstalled batches (kept apart, not counted): {len(stalled)} {[os.path.basename(s) for s in stalled]}')
if bad:
    print('\nfailing trials:')
    for b in bad:
        print('  ', b)
