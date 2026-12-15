/* takt_checker_load.c — load a checker plugin (dlopen); split from takt_checker.c so that file stays portable.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#include <dlfcn.h>
#include <stdio.h>
#include "takt_checker.h"

const takt_checker_t *takt_checker_load(const char *path, char *err, int errlen) {
    void *h = dlopen(path, RTLD_NOW | RTLD_LOCAL);
    if (!h) { snprintf(err, (size_t)errlen, "dlopen: %s", dlerror()); return NULL; }
    const takt_checker_t *(*entry)(void) = (const takt_checker_t *(*)(void))dlsym(h, "takt_checker_entry");
    if (!entry) { snprintf(err, (size_t)errlen, "no takt_checker_entry symbol"); dlclose(h); return NULL; }
    const takt_checker_t *c = entry();
    if (!c || c->abi != TAKT_CHECKER_ABI || !c->score || !c->name) {
        snprintf(err, (size_t)errlen, "bad checker descriptor (abi %u, want %u)", c ? c->abi : 0, TAKT_CHECKER_ABI);
        dlclose(h);
        return NULL;
    }
    return c;   /* handle intentionally kept open for the life of the process */
}
