#!/usr/bin/env python3
"""wasm/link.py <in.o> <out.wasm> [--dump] — turn ONE clang wasm32 relocatable object into a module.

Why: Apple clang compiles to wasm32 but ships no wasm-ld, and installing one needs the owner's yes. The browser core is
a single translation unit (wasm/unity.c), so linking it only means resolving that object's own relocations:
  - memory: defined here (not imported); data segments placed at DATA_BASE + their offset in the object;
    a 64 KiB stack above the data; __stack_pointer becomes a defined mutable global (index 0) at the stack top.
  - relocations (tool-conventions Linking.md): FUNCTION_INDEX_LEB, TYPE_INDEX_LEB, GLOBAL_INDEX_LEB, MEMORY_ADDR_LEB,
    MEMORY_ADDR_SLEB, MEMORY_ADDR_I32, TABLE_INDEX_SLEB, TABLE_INDEX_I32, TABLE_NUMBER_LEB are patched in place (padded
    LEBs keep their 5 bytes). Anything else (TLS, 64-bit, PIC) is refused, so a source change that needs a real linker fails loudly.
  - exports: every defined function symbol that is not hidden or local (the takt_wasm_* functions marked EXPORT),
    plus "memory".
  - function pointers: env.__indirect_function_table becomes a defined table 0; every function a TABLE_INDEX_*
    relocation names gets a slot from 1 up (slot 0 stays null) and an element segment; TABLE_NUMBER_LEB -> table 0.
  - imports: only env.__linear_memory, env.__stack_pointer and env.__indirect_function_table are allowed; any other
    import (an undefined function) is refused.
Custom sections (linking, reloc.*, producers, target_features) are dropped. Python standard library only.
Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
import struct
import sys

DATA_BASE = 1024
STACK_SIZE = 64 * 1024
PAGE = 65536


def uleb(b, i):
    r = s = 0
    while True:
        x = b[i]; i += 1
        r |= (x & 0x7F) << s; s += 7
        if not x & 0x80:
            return r, i


def sleb(b, i):
    r = s = 0
    while True:
        x = b[i]; i += 1
        r |= (x & 0x7F) << s; s += 7
        if not x & 0x80:
            if x & 0x40:
                r -= 1 << s
            return r, i


def enc_uleb(v):
    out = bytearray()
    while True:
        x = v & 0x7F; v >>= 7
        out.append(x | (0x80 if v else 0))
        if not v:
            return bytes(out)


def enc_sleb(v):
    out = bytearray()
    while True:
        x = v & 0x7F; v >>= 7
        done = (v == 0 and not x & 0x40) or (v == -1 and x & 0x40)
        out.append(x | (0 if done else 0x80))
        if done:
            return bytes(out)


def pad_uleb(v):   # 5 bytes, as the object reserves
    assert 0 <= v < 1 << 32, v
    return bytes([(v >> (7 * k) & 0x7F) | (0x80 if k < 4 else 0) for k in range(5)])


def pad_sleb(v):
    assert -(1 << 31) <= v < 1 << 31, v
    u = v & ((1 << 35) - 1)
    return bytes([(u >> (7 * k) & 0x7F) | (0x80 if k < 4 else 0) for k in range(5)])


def name(b, i):
    n, i = uleb(b, i)
    return b[i:i + n].decode(), i + n


def section(sid, payload):
    return bytes([sid]) + enc_uleb(len(payload)) + payload


def die(msg):
    sys.exit('link.py: ' + msg)


def main():
    src, out = sys.argv[1], sys.argv[2]
    dump = '--dump' in sys.argv
    b = open(src, 'rb').read()
    if b[:8] != b'\0asm\1\0\0\0':
        die('not a wasm object')
    secs = []   # (id, name or None, payload bytearray)
    i = 8
    while i < len(b):
        sid = b[i]; i += 1
        n, i = uleb(b, i)
        p = bytearray(b[i:i + n]); i += n
        nm = None
        if sid == 0:
            nm, j = name(p, 0)
            p = p[j:]
        secs.append([sid, nm, p])
    idx = {s[0]: k for k, s in enumerate(secs) if s[0] != 0}
    custom = {s[1]: s[2] for s in secs if s[0] == 0}

    # imports: only memory + stack pointer
    n_func_imports = n_global_imports = 0
    if 2 in idx:
        p = secs[idx[2]][2]; cnt, j = uleb(p, 0)
        for _ in range(cnt):
            mod, j = name(p, j); fld, j = name(p, j); kind = p[j]; j += 1
            if kind == 2:   # memory
                flags, j = uleb(p, j); _, j = uleb(p, j)
                if flags & 1: _, j = uleb(p, j)
                if (mod, fld) != ('env', '__linear_memory'): die(f'unexpected memory import {mod}.{fld}')
            elif kind == 1:   # table
                j += 1; flags, j = uleb(p, j); _, j = uleb(p, j)
                if flags & 1: _, j = uleb(p, j)
                if (mod, fld) != ('env', '__indirect_function_table'): die(f'unexpected table import {mod}.{fld}')
            elif kind == 3:   # global
                j += 2
                if (mod, fld) != ('env', '__stack_pointer'): die(f'unexpected global import {mod}.{fld}')
                n_global_imports += 1
            else:
                die(f'unexpected import {mod}.{fld} (kind {kind}): an undefined symbol needs a real linker')
    if n_global_imports != 1: die('expected exactly one global import (__stack_pointer)')
    if 6 in idx: die('object defines globals: not supported')
    if 4 in idx: die('object defines its own table: not supported')   # its elem section (9) is rebuilt from the relocations

    # linking: segment info + symbol table
    lk = custom.get('linking')
    if lk is None: die('no linking section (not a relocatable object?)')
    ver, j = uleb(lk, 0)
    if ver != 2: die(f'linking version {ver}')
    syms, seg_names = [], []
    while j < len(lk):
        st = lk[j]; j += 1
        ln, j = uleb(lk, j); end = j + ln
        if st == 8:
            cnt, j = uleb(lk, j)
            for _ in range(cnt):
                kind = lk[j]; j += 1
                flags, j = uleb(lk, j)
                s = {'kind': kind, 'flags': flags, 'name': None}
                undefined = flags & 0x10
                if kind in (0, 2, 4, 5):
                    s['index'], j = uleb(lk, j)
                    if not undefined or flags & 0x40:
                        s['name'], j = name(lk, j)
                elif kind == 1:
                    s['name'], j = name(lk, j)
                    if not undefined:
                        s['seg'], j = uleb(lk, j); s['off'], j = uleb(lk, j); s['size'], j = uleb(lk, j)
                elif kind == 3:
                    s['index'], j = uleb(lk, j)
                else:
                    die(f'symbol kind {kind}')
                syms.append(s)
        elif st == 5:
            cnt, j = uleb(lk, j)
            for _ in range(cnt):
                nm, j = name(lk, j); _, j = uleb(lk, j); _, j = uleb(lk, j)
                seg_names.append(nm)
        j = end

    # data segments: object offsets
    segs = []
    if 11 in idx:
        p = secs[idx[11]][2]; cnt, j = uleb(p, 0)
        for _ in range(cnt):
            flags, j = uleb(p, j)
            if flags != 0: die(f'data segment flags {flags}')
            if p[j] != 0x41: die('data segment offset is not i32.const')
            off, j = sleb(p, j + 1)
            if p[j] != 0x0B: die('data segment offset expr')
            j += 1
            sz, j = uleb(p, j)
            segs.append({'off': off, 'start': j, 'size': sz})
            j += sz
    data_end = DATA_BASE + max((s['off'] + s['size'] for s in segs), default=0)
    stack_top = (data_end + 15) // 16 * 16 + STACK_SIZE
    pages = (stack_top + PAGE - 1) // PAGE

    def addr(s):
        if s['kind'] != 1 or 'seg' not in s: die(f'relocation against undefined data symbol {s["name"]}')
        return DATA_BASE + segs[s['seg']]['off'] + s['off']

    slots = {}   # function index -> table slot

    def slot(s):
        if s['kind'] != 0 or s['flags'] & 0x10: die(f'pointer to undefined function {s["name"]}')
        return slots.setdefault(s['index'], len(slots) + 1)

    # relocations
    for rname, rp in custom.items():
        if not rname or not rname.startswith('reloc.'): continue
        target, j = uleb(rp, 0)
        cnt, j = uleb(rp, j)
        tp = secs[target][2]
        for _ in range(cnt):
            ty = rp[j]; j += 1
            off, j = uleb(rp, j); ix, j = uleb(rp, j)
            add = 0
            if ty in (3, 4, 5, 8, 9, 11, 14, 15, 16, 17, 21):
                add, j = sleb(rp, j)
            if ty == 6:      # TYPE_INDEX_LEB: index is the type index
                tp[off:off + 5] = pad_uleb(ix)
                continue
            s = syms[ix]
            if ty == 0:      # FUNCTION_INDEX_LEB
                if s['kind'] != 0 or s['flags'] & 0x10: die(f'call to undefined function {s["name"]}')
                tp[off:off + 5] = pad_uleb(s['index'])
            elif ty == 7:    # GLOBAL_INDEX_LEB
                if s['kind'] != 2: die('global reloc on a non-global symbol')
                tp[off:off + 5] = pad_uleb(s['index'])
            elif ty == 3:    # MEMORY_ADDR_LEB
                tp[off:off + 5] = pad_uleb(addr(s) + add)
            elif ty == 4:    # MEMORY_ADDR_SLEB
                tp[off:off + 5] = pad_sleb(addr(s) + add)
            elif ty == 5:    # MEMORY_ADDR_I32
                tp[off:off + 4] = struct.pack('<I', addr(s) + add)
            elif ty == 1:    # TABLE_INDEX_SLEB
                tp[off:off + 5] = pad_sleb(slot(s))
            elif ty == 2:    # TABLE_INDEX_I32
                tp[off:off + 4] = struct.pack('<I', slot(s))
            elif ty == 20:   # TABLE_NUMBER_LEB
                if s['kind'] != 5: die('table reloc on a non-table symbol')
                tp[off:off + 5] = pad_uleb(0)
            else:
                die(f'relocation type {ty} not supported (needs a real linker)')

    # exports
    exports = [(s['name'], s['index']) for s in syms
               if s['kind'] == 0 and not s['flags'] & (0x10 | 0x04 | 0x02) and s['name']]
    if dump:
        print('segments', [(n, s['off'], s['size']) for n, s in zip(seg_names, segs)])
        print('data_end', data_end, 'stack_top', stack_top, 'pages', pages)
        print('exports', exports)
        print('table slots', slots)
        for s in syms: print(s)

    o = bytearray(b'\0asm\1\0\0\0')
    for sid in (1, 3):
        if sid in idx: o += section(sid, bytes(secs[idx[sid]][2]))
    nt = len(slots) + 1
    o += section(4, enc_uleb(1) + b'\x70\x01' + enc_uleb(nt) + enc_uleb(nt))
    o += section(5, enc_uleb(1) + b'\x00' + enc_uleb(pages))
    o += section(6, enc_uleb(1) + b'\x7f\x01\x41' + enc_sleb(stack_top) + b'\x0b')
    ex = bytearray(enc_uleb(len(exports) + 1))
    ex += enc_uleb(6) + b'memory' + b'\x02' + enc_uleb(0)
    for nm, fi in exports:
        e = nm.encode(); ex += enc_uleb(len(e)) + e + b'\x00' + enc_uleb(fi)
    o += section(7, bytes(ex))
    if slots:
        fns = [f for f, _ in sorted(slots.items(), key=lambda kv: kv[1])]
        o += section(9, enc_uleb(1) + b'\x00\x41' + enc_sleb(1) + b'\x0b' + enc_uleb(len(fns))
                     + b''.join(enc_uleb(f) for f in fns))
    if 12 in idx: o += section(12, bytes(secs[idx[12]][2]))
    if 10 in idx: o += section(10, bytes(secs[idx[10]][2]))
    if 11 in idx:
        p = secs[idx[11]][2]
        d = bytearray(enc_uleb(len(segs)))
        for s in segs:
            d += b'\x00\x41' + enc_sleb(DATA_BASE + s['off']) + b'\x0b' + enc_uleb(s['size'])
            d += p[s['start']:s['start'] + s['size']]
        o += section(11, bytes(d))
    open(out, 'wb').write(o)


if __name__ == '__main__':
    main()
