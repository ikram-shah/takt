/* takt_chain.h — SHA-256 (FIPS 180-4) and the trace chain's link rule (see takt_trace.h for the record format).
 * Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0 */
#ifndef TAKT_CHAIN_H
#define TAKT_CHAIN_H
#include <stddef.h>
#include <stdint.h>

void takt_sha256(const void *data, size_t len, uint8_t out[32]);
void takt_sha256_hex(const void *data, size_t len, char hex[65]);
void takt_hex32(const uint8_t d[32], char hex[65]);
/* link = SHA-256(rec) when the record's last field is "prev":"<hex of prev>"; otherwise out = 32 x 0xff and 1 is
 * returned (the record does not continue the chain from prev). The first record chains from 32 zero bytes. */
int  takt_chain_link(const uint8_t prev[32], const uint8_t *rec, size_t len, uint8_t out[32]);
#endif
