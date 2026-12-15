/* takt_sink.c — a "frozen disk" for tests: a resource manager whose files open fine, read as empty, and whose
 * write() NEVER returns (the reply is withheld), exactly like a client blocked on a deadlocked filesystem driver
 * (the stall study: experiments/evidence/stall_study/). Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
 * usage: takt-sink [path]   (default /dev/takt-sink)
 */
#include <errno.h>
#include <stdio.h>
#include <string.h>
#include <sys/iofunc.h>
#include <sys/dispatch.h>

static resmgr_connect_funcs_t cf;
static resmgr_io_funcs_t io;
static iofunc_attr_t attr;
static unsigned long writes_held;

static int sink_write(resmgr_context_t *ctp, io_write_t *msg, RESMGR_OCB_T *ocb) {
    int st = iofunc_write_verify(ctp, msg, ocb, NULL);
    if (st != EOK) return st;
    writes_held++;
    return _RESMGR_NOREPLY;   /* the writer stays REPLY-blocked for good */
}

int main(int argc, char **argv) {
    const char *path = argc > 1 ? argv[1] : "/dev/takt-sink";
    dispatch_t *dpp = dispatch_create();
    if (!dpp) { perror("dispatch_create"); return 1; }
    iofunc_func_init(_RESMGR_CONNECT_NFUNCS, &cf, _RESMGR_IO_NFUNCS, &io);
    io.write = sink_write;
    iofunc_attr_init(&attr, S_IFREG | 0666, NULL, NULL);
    resmgr_attr_t ra;
    memset(&ra, 0, sizeof ra);
    ra.nparts_max = 1;
    ra.msg_max_size = 2048;
    if (resmgr_attach(dpp, &ra, path, _FTYPE_ANY, 0, &cf, &io, &attr) == -1) { perror("resmgr_attach"); return 1; }
    dispatch_context_t *ctp = dispatch_context_alloc(dpp);
    for (;;) {
        if (dispatch_block(ctp) == NULL) { if (errno == EINTR) continue; perror("dispatch_block"); return 1; }
        dispatch_handler(ctp);
    }
}
