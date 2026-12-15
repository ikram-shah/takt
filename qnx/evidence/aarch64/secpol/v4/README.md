# Policy v4 regression (2026-12-08)

v4 = v2 + takt-mgr owns its trace under `-U 610` (file 0600, directory 0700, uid 610) + `iofunc/chown` for `takt_mgr_t`
+ `iofunc/exec`/`iofunc/read` only for the operator, harness and launcher types + a 12th attack, `trace_dir_chmod`.
Results, identical on aarch64le and x86_64:
- **Boot and suite:** policy md5 matches; suite 103/103.
- **Secured fault runs:** 4 cells × 150, AI uid 1000 and AI root: 600/600 each, 0 unsafe, every policy attack refused
  (EPERM), traces intact.
- **Matrix:** the typed AI is refused 2,400/2,400 as uid 1000 and 2,400/2,400 as root. **The gap stays open:** a root
  AI holding an inherited filesystem connection still rewrites files inside the 0700 directory and chmods it
  (801/2,400 succeeded, all trace or directory attacks). See `qnx/SECPOL.md` "What is not covered".
