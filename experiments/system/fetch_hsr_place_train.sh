#!/bin/bash
# fetch_hsr_place_train.sh — train split (3.39 GB, 48 successful trials) of Thoduka et al. 2021 (Zenodo 10.5281/zenodo.4578539, CC BY 4.0).
# User approved going over the 5 GB limit for this dataset only (2026-12-08). Waits for the test download to finish first. Resumable.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
set -u; D=runs/system/raw/hsr_place
while pgrep -f fetch_hsr_place.sh >/dev/null; do sleep 30; done
f=place_action_train.tar.gz
for k in 1 2 3 4 5 6; do curl -sSL -A "research-client" -C - -o "$D/$f" "https://zenodo.org/api/records/4578539/files/$f/content" && break; sleep $((30*k)); done
shasum -a 256 "$D/$f" >> "$D/SHA256SUMS"; echo "fetched $f $(du -h "$D/$f" | cut -f1)"; echo DONE
