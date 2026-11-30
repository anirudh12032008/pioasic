# Every number in the docs comes from a target in this file.
PDK_REV := 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008
PDK_URL := https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$(PDK_REV)/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell
LIB     := pdk/sg13cmos5l_stdcell_typ_1p20V_25C.lib

.PHONY: pdk area gen test asm lint rtl-area lockstep random formal replay coverage mutation campaign
PY := .venv/bin/python
pdk: $(LIB)
$(LIB):
	mkdir -p pdk && curl -sfL -o $@ $(PDK_URL)/lib/$(notdir $@)

# Pre-layout cell area of the Phase 1 probes (Yosys + ABC, about 30 minutes). Writes study/area.txt.
area: $(LIB)
	./study/area.sh | tee study/area.txt

.venv:
	python3 -m venv .venv && .venv/bin/pip -q install -r requirements.txt

# Regenerate src/pio_isa_pkg.sv and docs/isa.md from spec/isa.toml.
gen: .venv
	$(PY) tools/gen.py

# Assemble and list every example program.
asm: .venv
	cd tools && ../$(PY) -m pioasic.asm ../docs/programs/*.pasm

# Model-level tests: generated files are current, every program runs on the model, property tests.
test: .venv
	$(PY) tools/gen.py --check
	$(PY) -m pytest tests -q

TOP  := tt_um_anirudh12032008_pioasic
SRCS := $(addprefix src/,$(shell cat src/files.txt))

# Verilator at its strictest. The one global waiver: unused constants in the generated package.
lint:
	verilator --lint-only -Wall -Wno-UNUSEDPARAM $(SRCS) --top-module $(TOP)

# Pre-layout cell area of the real RTL (about 3 minutes).
rtl-area: $(LIB)
	yosys -q -p "read_verilog -sv $(SRCS); synth -top $(TOP) -flatten; dfflibmap -liberty $(LIB); abc -liberty $(LIB); opt_clean; tee -o results/rtl_area.txt stat -liberty $(LIB)"
	@grep -E "Chip area| cells$$|dfrbp|dlh|dll" results/rtl_area.txt

# RTL against the model, clock by clock: every program scenario plus 10 random seeds (about 8 minutes).
lockstep: .venv
	cd test && PATH=$(CURDIR)/.venv/bin:$$PATH $(MAKE) -s

# The same comparison, compiled with Verilator: about 1000 times faster, RTL only.
# make replay            directed scenarios + random seeds 0..49
# make replay FIRST=1000 N=5000    more random seeds
FIRST ?= 0
N     ?= 50
BUILD := build
$(BUILD)/replay/Vvtop: $(SRCS) test/vtop.sv test/replay.cpp
	mkdir -p $(BUILD)/replay && verilator --cc --exe --build -O2 -Wno-fatal -Wno-UNUSEDPARAM --top-module vtop -Mdir $(BUILD)/replay \
	  -LDFLAGS -lz $(abspath $(SRCS) test/vtop.sv test/replay.cpp) >/dev/null

replay: .venv $(BUILD)/replay/Vvtop
	$(PY) tools/mktraces.py $(BUILD)/traces/directed directed
	$(BUILD)/replay/Vvtop $(BUILD)/traces/directed/*.bin | tail -1
	$(PY) tools/mktraces.py $(BUILD)/traces/random random $(FIRST) $(N)
	$(BUILD)/replay/Vvtop $(BUILD)/traces/random/random.*.bin | tail -1

# Functional coverage on the model: directed scenarios plus random seeds 0..N-1.
coverage: .venv
	$(PY) tools/cov.py 150

# Formal proofs with SymbiYosys (needs sby and bitwuzla): FIFO, decoder, engine safety, host halt/reset.
formal:
	@for n in fifo decode engine host; do sby -f -d /tmp/sby_$$n formal/$$n.sby | grep -E "DONE|failed assertion" ; done

# Mutation testing: inject MUTANTS small bugs into the RTL and record which technique catches each
# (about 20 s per mutant). Needs `make replay` first. Writes results/mutation.md.
MUTANTS ?= 150
mutation: .venv
	$(PY) tools/mutate.py $(MUTANTS) 1

# Random campaign, 100 seeds at a time: make campaign FIRST=1000 N=5000. Appends to results/random.log.
campaign: .venv $(BUILD)/replay/Vvtop
	$(PY) tools/campaign.py $(FIRST) $(N)
