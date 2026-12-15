# host.mk — build and test the portable part of Takt on the host (no QNX SDP needed).
# Copyright 2026 Ikram Shah. SPDX-License-Identifier: Apache-2.0
#
#   make -f host.mk test        strict warnings, then test_core + test_trace
#   make -f host.mk sanitize    the same tests and the trace fuzzer under AddressSanitizer + UndefinedBehaviorSanitizer
#   make -f host.mk fuzz        just the fuzzer (FUZZ_ITERS inputs, default 200000)
# The portable part: the state machine (takt_core.c) and the hash-chained trace (takt_trace.c). Everything that
# needs QNX (resource managers, the watchdog, secpol) is built with qcc by the main Makefile and tested on a guest.
HOSTCC  ?= cc
STRICT  := -std=c11 -D_POSIX_C_SOURCE=200809L -Wall -Wextra -Werror -Wconversion -Wshadow -Wstrict-prototypes \
           -Wmissing-prototypes -Wformat=2 -Wundef -Iinclude -Isrc
SAN     := -O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all
OUT     := build/host
FUZZ_ITERS ?= 200000

all: test

$(OUT):
	mkdir -p $@

$(OUT)/test_core: tests/test_core.c src/takt_core.c src/takt_format.c src/takt_core.h include/takt_proto.h | $(OUT)
	$(HOSTCC) $(STRICT) -O2 -o $@ tests/test_core.c src/takt_core.c src/takt_format.c
$(OUT)/test_trace: tests/test_trace.c src/takt_trace.c src/takt_chain.c src/takt_trace.h | $(OUT)
	$(HOSTCC) $(STRICT) -O2 -o $@ tests/test_trace.c src/takt_trace.c src/takt_chain.c
$(OUT)/san_test_core: tests/test_core.c src/takt_core.c src/takt_format.c | $(OUT)
	$(HOSTCC) $(STRICT) $(SAN) -o $@ tests/test_core.c src/takt_core.c src/takt_format.c
$(OUT)/san_test_trace: tests/test_trace.c src/takt_trace.c src/takt_chain.c | $(OUT)
	$(HOSTCC) $(STRICT) $(SAN) -o $@ tests/test_trace.c src/takt_trace.c src/takt_chain.c
$(OUT)/fuzz_trace: tests/fuzz_trace.c src/takt_trace.c src/takt_chain.c src/takt_trace.h | $(OUT)
	$(HOSTCC) $(STRICT) $(SAN) -o $@ tests/fuzz_trace.c src/takt_trace.c src/takt_chain.c

test: $(OUT)/test_core $(OUT)/test_trace
	$(OUT)/test_core
	mkdir -p $(OUT)/tmp && $(OUT)/test_trace $(OUT)/tmp

sanitize: $(OUT)/san_test_core $(OUT)/san_test_trace $(OUT)/fuzz_trace
	$(OUT)/san_test_core
	mkdir -p $(OUT)/tmp && rm -f $(OUT)/tmp/*.jsonl && $(OUT)/san_test_trace $(OUT)/tmp
	$(OUT)/fuzz_trace $(FUZZ_ITERS)

fuzz: $(OUT)/fuzz_trace
	$(OUT)/fuzz_trace $(FUZZ_ITERS)

clean:
	rm -rf $(OUT)

.PHONY: all test sanitize fuzz clean
