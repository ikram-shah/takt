#!/bin/bash
# fetch_hsr_place.sh — Thoduka, Gall, Plöger (2021) "A robot dataset of successful and failed placement executions"
# (Zenodo 10.5281/zenodo.4578539, CC BY 4.0, confirmed on the record 2026-12-08). Fetches ONLY test (4.38 GB) + validation (0.37 GB)
# = 4.75 GB (< 5 GB cap; train 3.39 GB needs approval). Resumable; writes sha256 next to the files. Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -u; D=runs/system/raw/hsr_place; mkdir -p "$D"
for f in place_action_validation.tar.gz place_action_test.tar.gz; do
  for k in 1 2 3 4 5 6; do curl -sSL -A "research-client" -C - -o "$D/$f" "https://zenodo.org/api/records/4578539/files/$f/content" && break; sleep $((30*k)); done
  shasum -a 256 "$D/$f" >> "$D/SHA256SUMS"; echo "fetched $f $(du -h "$D/$f" | cut -f1)"
done
echo DONE
