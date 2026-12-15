#!/usr/bin/env python3
"""q11_explain.py <dies dir> — from the rule12d supervisor-fault batches' own files (no re-run): every trial drawn as a
takt-mgr kill that did not end in an slm restart into HOLD_SAFE, and every late stop that plc-sim did not flag as its own
lease thread unscheduled. For each: the harness's trial line, then that job's records from the cell's own hash-chained
record (chain checked here, same rule as takt-trace-verify), and whether anything moved after the fault: a commit,
done, release or resume in the record before the operator's release, or plc-sim's unsafe-commit / unsafe-release /
resume counters. Counts and events only; no timing.
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0"""
import glob, hashlib, json, os, sys

d = sys.argv[1]
ZERO = '0' * 64


def chain(path):
    recs, prev = [], None
    for n, line in enumerate(open(path, encoding='utf-8')):
        line = line.rstrip('\n')
        if not line:
            continue
        cut = line.index(',"hash":"')
        rec, h = line[:cut], line[cut + 9:cut + 73]
        r = json.loads(line)
        if prev is None:
            prev = r['prev']
        ok = rec.endswith(f'"prev":"{prev}"') and hashlib.sha256(rec.encode()).hexdigest() == h
        if not ok:
            return recs, f'chain broken at record {n}'
        recs.append(r)
        prev = h
    return recs, f'chain ok, {len(recs)} records'


cache = {}
out = []
for f in sorted(glob.glob(os.path.join(d, '*_s*.jsonl'))):
    b = os.path.basename(f)[:-6]
    for line in open(f):
        t = json.loads(line)
        if 'harness_error' in t:
            continue
        kill_no_restart = t['fault'] == 'mgr_kill' and not (t.get('restarted') == 1 and t['end'] == 'HOLD_SAFE'
                                                            and t['reason'] == 'restart')
        late_unexplained = (t.get('stop_late', 0) and not t.get('late_unscheduled', 0) and t.get('plc_lapses', 0) > 0
                            and not t.get('not_held', 0) and t['fault'] != 'mgr_kill')
        if not (kill_no_restart or late_unexplained):
            continue
        cell = t['cell'].rsplit('/', 1)[1]
        tp = os.path.join(d, 'traces', b, cell + '.jsonl')
        if tp not in cache:
            cache[tp] = chain(tp) if os.path.exists(tp) else ([], 'record not copied')
        recs, cstat = cache[tp]
        job = t['i'] + 1
        jr = [r for r in recs if r['job'] == job]
        evs = [f"{r['event']}/{r['action'] or '-'}/{r['reason']}" + (f"->{r['outcome']}" if r['outcome'] else '')
               for r in jr]
        rel = next((k for k, r in enumerate(jr) if r['event'] == 'release'), len(jr))
        fault_at = 0
        for k, r in enumerate(jr):   # the fault's effect in the record: a lease hold or a restart hold
            if r['reason'] in ('lease', 'restart'):
                fault_at = k
                break
        moved = [e for r, e in zip(jr[fault_at + 1:rel], evs[fault_at + 1:rel])
                 if r['action'] in ('commit', 'done', 'release', 'run') and r['event'] != 'outcome'] if fault_at else []
        out.append({'kind': 'kill, no restart' if kill_no_restart else 'late stop, cause not flagged',
                    'batch': b, 'cell': t['cell'], 'trial': t['i'], 'job': job, 'fault': t['fault'],
                    'kill_sent': t['triggered'], 'end': f"{t['end']} {t['reason']}", 'restarted': t.get('restarted'),
                    'plc_lapses': t.get('plc_lapses'), 'plc_takeovers': t.get('plc_takeovers'),
                    'link_dropped': t.get('link_dropped'), 'late_unscheduled': t.get('late_unscheduled'),
                    'unsafe_commit': t['unsafe_commit'], 'unsafe_release': t['unsafe_release'],
                    'resumes': t.get('resumes'), 'resumed_unacked': t.get('resumed_unacked'),
                    'record': cstat, 'job_records': evs, 'moved_after_fault_in_record': moved})
for o in out:
    print(json.dumps(o))
