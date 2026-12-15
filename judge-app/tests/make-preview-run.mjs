// Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
// PREVIEW ONLY: builds a sample run from the test double so the replay tab can be
// checked in the cloud. It is labelled as not recorded on QNX and is never deployed.
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { createHash } from "node:crypto";
import { loadCore } from "../public/js/core.js";
const core = await loadCore(readFileSync("build/testcore.wasm"));
const vec = JSON.parse(readFileSync("public/vectors/scenarios.json", "utf8"));
core.reset(vec.config);
const steps = [...vec.scenarios.find(s=>s.id==="missed-then-ok").steps,
  ...vec.scenarios.find(s=>s.id==="ai-release").steps.map(s=>({...s,t:s.t+3000}))];
let prev = Buffer.alloc(32); const genesis = prev.toString("hex"); const entries = [];
steps.forEach((s, i) => {
  const got = core.call(s);
  const rec = Buffer.from(JSON.stringify({seq:i+1,t_ms:s.t,call:s.call,action:s.action??null,reply:got.reply,reason:got.reason}));
  const h = createHash("sha256").update(Buffer.concat([prev, rec])).digest();
  entries.push({seq:i+1,t_ms:s.t,event:s.call+(s.action?` action ${s.action}`:"")+(s.role?` by ${s.role}`:""),
    decision:["COMMIT","RECOVER","HOLD","REFUSED","RELEASED"].includes(got.reply)?got.reply:null,reason:got.reason,
    record_hex:rec.toString("hex"),hash:h.toString("hex")});
  prev = h;
});
mkdirSync("build/preview-runs",{recursive:true});
writeFileSync("build/preview-runs/preview.json", JSON.stringify({source:"PREVIEW: a sample made by the test double in the cloud. Not recorded on QNX. The real run replaces it.",link:"sha256",genesis,entries},null,1));
writeFileSync("build/preview-runs/index.json", JSON.stringify({default:"preview.json"}));
console.log("entries", entries.length);
