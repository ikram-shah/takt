/* wasm/include/string.h — the three functions the wasm build needs (defined in wasm/libc_min.c).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#ifndef TAKT_WASM_STRING_H
#define TAKT_WASM_STRING_H
#include <stddef.h>
void  *memcpy(void *dst, const void *src, size_t n);
void  *memset(void *dst, int c, size_t n);
int    memcmp(const void *a, const void *b, size_t n);
size_t strlen(const char *s);
#endif
