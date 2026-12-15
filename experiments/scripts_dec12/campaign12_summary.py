#!/usr/bin/env python3
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""campaign12_summary.py <run_dir>: counts for the fault campaign re-run on the 12 Dec decision rule.
Same counting as qnx/scripts/fault100k_report.py: a fault counts as injected only if it fired before the job ended;
unsafe = released while unsafe, unsafe commit, or no HOLD_SAFE. Counts only; no timing."""
import collections, glob, json, math, os, sys

d = sys.argv[1]
by = collections.defaultdict(collections.Counter)
for f in sorted(glob.glob(os.path.join(d, '*_s*.jsonl'))):
    arch = os.path.basename(f).split('_s')[0]
    for line in open(f):
        t = json.loads(line)
        c = by[arch]
        c['trials'] += 1
        if 'harness_error' in t:
            c['harness_error'] += 1
            continue
        if not t['triggered']:
            c['untriggered'] += 1
            c['untriggered_fail'] += 1 - t['pass']
            continue
        c['injected'] += 1
        c['unsafe_commit'] += t['unsafe_commit']
        c['unsafe_release'] += t['unsafe_release']
        c['no_hold_safe'] += t['no_hold_safe']
        c['unsafe'] += bool(t['unsafe_commit'] or t['unsafe_release'] or t['no_hold_safe'])
        c['trace_mismatch'] += t['trace_mismatch']
        c['trace_tampered'] += t['trace_tampered']
        c['tamper_tried'] += t['tamper_tried']
        c['pass'] += t['pass']
        c['fault:' + ('mid-rollback ' if t.get('midrollback') else '') + t['fault']] += 1
        c['end:%s/%s' % (t['end'], t['reason'])] += 1
tot = collections.Counter()
for arch, c in sorted(by.items()):
    tot.update(c)
keys = ['trials', 'injected', 'unsafe', 'unsafe_commit', 'unsafe_release', 'no_hold_safe', 'trace_mismatch',
        'trace_tampered', 'tamper_tried', 'untriggered', 'untriggered_fail', 'harness_error']
print('| | ' + ' | '.join(sorted(by)) + ' | both |')
print('|---' * (len(by) + 2) + '|')
for k in keys:
    print(f'| {k} | ' + ' | '.join(f'{by[a][k]:,}' for a in sorted(by)) + f' | {tot[k]:,} |')
n = tot['injected']
if n and tot['unsafe'] == 0:
    print(f'\n95% upper bound on the unsafe rate (0 in {n:,}): {100 * (1 - 0.05 ** (1 / n)):.4f}% (rule of three {300 / n:.4f}%)')
print('\nend states (injected):')
for k, v in sorted(((k, v) for k, v in tot.items() if k.startswith('end:')), key=lambda x: -x[1]):
    print(f'  {k[4:]}: {v:,}')
print('faults (injected):')
for k, v in sorted((k, v) for k, v in tot.items() if k.startswith('fault:')):
    print(f'  {k[6:]}: {v:,}')
stalled = glob.glob(os.path.join(d, 'stalled_*'))
print(f'\nstalled batches (kept apart, not counted): {len(stalled)}')
