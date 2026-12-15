# takt QNX core. Build inside the qnx-build container after sourcing ~/qnx800/qnxsdp-env.sh:
#   make                 # aarch64le (default target architecture)
#   make ARCH=x86_64     # x86_64 guest
ARCH    ?= aarch64le
QCC     := qcc -Vgcc_nto$(ARCH)
CFLAGS  := -std=gnu11 -O2 -g -Wall -Wextra -Werror -Iinclude -Isrc
OUT     := build/$(ARCH)

BINS := $(OUT)/takt-mgr $(OUT)/takt-ctl $(OUT)/plc-sim $(OUT)/takt-bridge $(OUT)/takt-demo \
        $(OUT)/test_core $(OUT)/test_checker $(OUT)/test_integration $(OUT)/libtakt_example_checker.so \
        $(OUT)/takt-faults $(OUT)/takt-attack $(OUT)/takt-sink $(OUT)/test_trace $(OUT)/takt-trace-verify $(OUT)/libtakt_gbm_checker.so \
        $(OUT)/libtakt_score_checker.so $(OUT)/libtakt_hsr_logreg_checker.so $(OUT)/checker-proc

all: $(BINS)

$(OUT):
	mkdir -p $@

$(OUT)/takt-mgr: src/takt_mgr.c src/takt_core.c src/takt_format.c src/takt_checker.c src/takt_checker_load.c src/takt_trace.c src/takt_chain.c src/*.h include/*.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ src/takt_mgr.c src/takt_core.c src/takt_format.c src/takt_checker.c src/takt_checker_load.c src/takt_trace.c src/takt_chain.c -lslog2 -lsecpol -lm

$(OUT)/takt-ctl: src/takt_ctl.c include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ src/takt_ctl.c

$(OUT)/plc-sim: src/plc_sim.c include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ src/plc_sim.c -lsecpol

$(OUT)/takt-bridge: src/takt_bridge.c include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ src/takt_bridge.c -lsocket

$(OUT)/takt-demo: tests/takt_demo.c tests/takt_client.h include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -Itests -o $@ tests/takt_demo.c

$(OUT)/test_core: tests/test_core.c src/takt_core.c src/takt_format.c src/takt_core.h include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ tests/test_core.c src/takt_core.c src/takt_format.c

$(OUT)/test_checker: tests/test_checker.c src/takt_checker.c src/takt_checker_load.c include/takt_checker.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ tests/test_checker.c src/takt_checker.c src/takt_checker_load.c

$(OUT)/test_integration: tests/test_integration.c tests/takt_client.h tests/takt_attacks.h src/takt_trace.c src/takt_chain.c include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -Itests -o $@ tests/test_integration.c src/takt_trace.c src/takt_chain.c -lsocket -lsecpol -lm

$(OUT)/takt-faults: tests/takt_faults.c tests/takt_attacks.h src/takt_trace.c src/takt_chain.c src/takt_trace.h include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -Itests -o $@ tests/takt_faults.c src/takt_trace.c src/takt_chain.c -lsocket -lm -lsecpol

$(OUT)/takt-sink: tests/takt_sink.c | $(OUT)
	$(QCC) $(CFLAGS) -o $@ tests/takt_sink.c

$(OUT)/takt-attack: tests/takt_attack.c tests/takt_attacks.h include/takt_proto.h | $(OUT)
	$(QCC) $(CFLAGS) -Itests -o $@ tests/takt_attack.c -lsecpol

$(OUT)/test_trace: tests/test_trace.c src/takt_trace.c src/takt_chain.c src/takt_trace.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ tests/test_trace.c src/takt_trace.c src/takt_chain.c

$(OUT)/takt-trace-verify: src/takt_trace_verify.c src/takt_trace.c src/takt_chain.c src/takt_trace.h | $(OUT)
	$(QCC) $(CFLAGS) -o $@ src/takt_trace_verify.c src/takt_trace.c src/takt_chain.c

$(OUT)/libtakt_gbm_checker.so: checkers/takt_gbm_checker.c include/takt_checker.h | $(OUT)
	$(QCC) $(CFLAGS) -shared -fPIC -o $@ checkers/takt_gbm_checker.c -lm

$(OUT)/libtakt_score_checker.so: checkers/score_checker.c include/takt_checker.h | $(OUT)
	$(QCC) $(CFLAGS) -shared -fPIC -o $@ checkers/score_checker.c

$(OUT)/libtakt_example_checker.so: checkers/example_checker.c include/takt_checker.h | $(OUT)
	$(QCC) $(CFLAGS) -shared -fPIC -o $@ checkers/example_checker.c

clean:
	rm -rf build

.PHONY: all clean

$(OUT)/libtakt_hsr_logreg_checker.so: checkers/hsr_logreg_checker.c include/takt_checker.h | $(OUT)
	$(QCC) $(CFLAGS) -shared -fPIC -o $@ checkers/hsr_logreg_checker.c -lm

$(OUT)/checker-proc: ../tools/checker_proc.c src/takt_checker.c src/takt_checker_load.c tests/takt_client.h include/takt_checker.h | $(OUT)
	$(QCC) $(CFLAGS) -Itests -o $@ ../tools/checker_proc.c src/takt_checker.c src/takt_checker_load.c -lsecpol -lm
