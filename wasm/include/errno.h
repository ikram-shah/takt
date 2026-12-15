/* wasm/include/errno.h — freestanding errno values for the wasm build of takt_core.c.
 * The numbers are QNX 8.0's (<errno.h> in the SDP), so the browser returns the same codes as takt-mgr on QNX.
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#ifndef TAKT_WASM_ERRNO_H
#define TAKT_WASM_ERRNO_H
#define EOK        0
#define EPERM      1
#define ENOENT     2
#define EAGAIN    11
#define EBUSY     16
#define EEXIST    17
#define EINVAL    22
#define EPROTO    71
#define ENOSYS    89
#define EALREADY 237
#endif
