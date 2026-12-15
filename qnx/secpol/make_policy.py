"""Build the secure-mode policy: learned base system + hand-written Takt rules, with a bypass check.

    python3 -I qnx/secpol/make_policy.py learned.secpol -o qnx/secpol/secure-aarch64.secpol

learned.secpol is /dev/secpolgenerate/policy from a develop-mode image after the whole Takt suite ran (it describes
the base system: sshd, filesystems, shell, network). The output is that base with every learned rule *for a Takt
type* removed, followed by qnx/secpol/takt.secpol (which declares every Takt type and every Takt rule by hand).

Learned Takt powers of base types (e.g. the ssh shell that ran the tests learned channel_connect:plc_t and
takt:release) are stripped and listed in the output header; takt.secpol re-grants on purpose only what the launcher
needs. Refuses (exit 1) if anything reaching into the cell is still left in the base afterwards: a connect to a Takt
channel or process type, an attach of a /dev/takt* path, or a switch into a Takt type.
Standard library only. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
TAKT_TYPES = {"takt_mgr_t", "takt_mgr_run_t", "takt_data_t", "takt_ctl_t", "plc_t", "plc_run_t", "takt_bridge_t",
              "takt_ai_t", "takt_ops_t", "takt_world_t"}
TAKT_CHANNELS = {"takt_data_t", "takt_ctl_t", "plc_t", "takt_mgr_t", "takt_mgr_run_t", "plc_run_t"}
LAUNCHER = "user_root_t"


def is_takt(t: str | None) -> bool:
    """our types, and the ones secpolgenerate derives from them while learning (e.g. takt_mgr_t__run)"""
    return bool(t) and (t in TAKT_TYPES or t.startswith(("takt_", "plc_t", "plc_run_t")))   # the ssh login shell: `on -T <type>` is how the operator starts each Takt process


def statements(text: str) -> list[str]:
    """split policy text into statements (';' outside braces ends one); comments are kept with the next statement"""
    out, cur, depth = [], [], 0
    for line in text.splitlines():
        cur.append(line)
        code = line.split("#", 1)[0]
        for ch in code:
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
            elif ch == ";" and depth == 0:
                out.append("\n".join(cur))
                cur = []
                break
    if any(l.strip() for l in cur):
        out.append("\n".join(cur))
    return out


def code_of(stmt: str) -> str:
    return " ".join(l.split("#", 1)[0] for l in stmt.splitlines()).strip()


def subject(stmt: str) -> str | None:
    m = re.match(r"(allow|allow_attach|allow_link|derive_type|default_spawn_type)\s+(\S+)", code_of(stmt))
    return m.group(2) if m else None


def strip_takt(st: str, notes: list[str]) -> str | None:
    """remove learned Takt powers from a non-Takt type's statement; None = drop the statement"""
    c = code_of(st)
    if re.match(r"allow\s+\S+\s+\S+\s*:\s*takt\b", c):            # takt:release / takt:configure
        notes.append(f"drop permission: {c}")
        return None
    if re.match(r"allow_attach\b", c) and "/dev/takt" in c:
        notes.append(f"drop attach: {c}")
        return None
    out = []
    for line in st.splitlines():
        code, _, cmt = line.partition("#")
        m = re.match(r"(\s*)(channel_connect|settypeid)\s*:\s*(.*)$", code)
        if m:
            items = [t.strip() for t in m.group(3).split(",") if t.strip()]
            keep = [t for t in items if not is_takt(t)]
            if len(keep) != len(items):
                notes.append(f"strip {m.group(2)} {sorted(set(items) - set(keep))} from {subject(st)}")
            if not keep:
                continue
            line = f"{m.group(1)}{m.group(2)}:{','.join(keep)}" + (f" #{cmt}" if cmt else "")
        elif re.search(r"gain_priv", code) and ("takt" in line):
            notes.append(f"drop gain_priv line of {subject(st)}: {line.strip()}")
            continue
        elif re.match(r"\s*(takt:\w+:[\w*]+\s*,?\s*)+$", code):     # continuation of a gain_priv list (1+ items)
            notes.append(f"drop gain_priv item of {subject(st)}: {line.strip()}")
            continue
        out.append(line)
    text = "\n".join(out)
    if re.search(r"gain_priv\s*:\s*(\n\s*)?\}", text):                    # emptied gain_priv list
        text = re.sub(r"\n\s*gain_priv\s*:\s*(?=\n\s*\})", "", text)
    if re.match(r"allow\s+\S+\s+self\s*:\s*ability\s*\{\s*\}\s*;", code_of(text)):
        return None
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("learned")
    ap.add_argument("-o", "--out", required=True)
    ap.add_argument("--extra", action="append", default=[], help="reviewed base-system additions (e.g. extra-x86_64.secpol)")
    a = ap.parse_args()
    base = pathlib.Path(a.learned).read_text().replace("\r", "")
    takt_src = (HERE / "takt.secpol").read_text()
    declared = set(re.findall(r"^\s*type\s+(\w+)\s*;", takt_src, re.M))
    kept, dropped, problems, stripped = [], [], [], []
    for st in statements(base):
        c = code_of(st)
        if not c:
            kept.append(st)
            continue
        m = re.match(r"type\s+(\w+)\s*;", c)
        if m and is_takt(m.group(1)):               # Takt types are declared by takt.secpol only
            continue
        if re.match(r"class\s+takt\b", c):           # so is the takt permission class
            continue
        if is_takt(subject(st)):                    # learned rules for our own types: replaced by hand-written ones
            dropped.append(c)
            continue
        # what is left belongs to a non-Takt type: strip anything it learned about the cell (re-granted, if at
        # all, by takt.secpol), then check that nothing reaching into the cell is left
        st = strip_takt(st, stripped)
        if st is None:
            continue
        c = code_of(st)
        if re.match(r"allow_attach\b", c) and "/dev/takt" in c:
            problems.append(f"non-Takt type attaches a Takt path: {c}")
        cc = re.findall(r"channel_connect\s*:\s*([\w,\s]+)", c)
        for grp in cc:
            bad = {t.strip() for t in grp.replace(",", " ").split()} & TAKT_CHANNELS
            if bad:
                problems.append(f"non-Takt type may connect to {sorted(bad)}: {c}")
        if re.search(r"\b(" + "|".join(sorted(TAKT_CHANNELS)) + r")\s*:\s*channel", c):
            problems.append(f"non-Takt type may connect to a Takt channel: {c}")
        st_ = re.findall(r"settypeid\s*:\s*([\w,\s]+)", c)
        for grp in st_:
            bad = {t.strip() for t in grp.replace(",", " ").split()} & TAKT_TYPES
            if bad:
                problems.append(f"{subject(st)} may switch into {sorted(bad)}: {c}")
        kept.append(st)
    if problems:
        print("make_policy: REFUSED, the base would reopen a bypass:")
        for p in problems:
            print("  -", p)
        return 1
    # the base already declares the system types takt.secpol refers to: keep the base's (earlier) declaration
    base_declared = set(re.findall(r"^\s*type\s+(\w+)\s*;", "\n".join(kept), re.M))
    takt = "\n".join(l for l in takt_src.splitlines()
                     if not (re.match(r"\s*type\s+(\w+)\s*;", l) and re.match(r"\s*type\s+(\w+)", l).group(1) in base_declared)) + "\n"
    out = ("# ---- generated by qnx/secpol/make_policy.py: learned base (Takt rules removed) + takt.secpol ----\n"
           f"# base: {pathlib.Path(a.learned).name}; {len(dropped)} learned rule(s) for Takt types dropped:\n"
           + "".join(f"#   {d[:150]}\n" for d in dropped)
           + f"# {len(stripped)} learned Takt power(s) removed from base types:\n"
           + "".join(f"#   {d[:150]}\n" for d in stripped) + "\n"
           + "\n".join(kept).strip() + "\n\n# ---- takt.secpol ----\n" + takt)
    for e in a.extra:   # hand-reviewed base additions the learned run cannot show (see the file's comments)
        out += f"\n# ---- {pathlib.Path(e).name} ----\n" + pathlib.Path(e).read_text()
    pathlib.Path(a.out).write_text(out)
    print(f"make_policy: wrote {a.out} ({len(kept)} base statements, {len(dropped)} learned Takt rules dropped, "
          f"{len(stripped)} Takt powers stripped from base types)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
