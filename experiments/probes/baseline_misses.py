# baseline_misses.py — reproduce goal06 r2 on dev (5% job false alarms) and list the dev failures it misses.
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
import json, time
from probe_lib import *
t0 = time.time()
flags, fused = r2_dev(0.05)
caught, fa = chain_caught(flags)
miss = [i for i, c in caught.items() if not c]
first = {i: (SEGI[i] == SEGI[dev[CHAIN == CHAIN[i]]].min()) for i in caught}
out = {"caught": int(sum(caught.values())), "n_fail": len(caught), "good_chains_flagged": int(fa.sum()), "n_good_chains": len(fa),
       "place_caught": int(sum(caught[i] for i in caught if VERB[i] == "place")), "n_place": int(sum(VERB[i] == "place" for i in caught)),
       "misses": [dict(id=M.id[i], file=M.file[i], verb=VERB[i], object=OBJ[i], first_in_chain=bool(first[i]), score=float(fused[i])) for i in miss],
       "secs": round(time.time() - t0)}
json.dump(out, open("runs/probes/baseline_misses.json", "w"), indent=1)
np.save("runs/probes/r2_dev_fused.npy", fused); np.save("runs/probes/r2_dev_flags5.npy", flags)
print(json.dumps({k: v for k, v in out.items() if k != "misses"}))
from collections import Counter
print("misses by verb:", Counter(m["verb"] for m in out["misses"]), "first-in-chain:", sum(m["first_in_chain"] for m in out["misses"]))
