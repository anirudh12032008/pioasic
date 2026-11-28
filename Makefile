# Every number in the docs comes from a target in this file.
PDK_REV := 89d42ee6d2fd9b50b86a1aada6fee6673c3e6008
PDK_URL := https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/$(PDK_REV)/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell
LIB     := pdk/sg13cmos5l_stdcell_typ_1p20V_25C.lib

.PHONY: pdk area
pdk: $(LIB)
$(LIB):
	mkdir -p pdk && curl -sfL -o $@ $(PDK_URL)/lib/$(notdir $@)

# Pre-layout cell area of the Phase 1 probes (Yosys + ABC, about 30 minutes). Writes study/area.txt.
area: $(LIB)
	./study/area.sh | tee study/area.txt
