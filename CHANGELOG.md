# Changelog

All dates are 2026. The project was built in one long working session from 28 November to 30 November.

## Final session (30 November)

- `rtl-freeze` tagged. CAN receive (53 instructions) and USB low-speed transmit (50) written afterwards as programs only.
- 100,000 random programs on GitHub Actions: 2.09 billion clocks, no mismatch.
- One- and two-engine builds routed with zero violations and passed DRC and LVS. `main` now builds one engine, with setup timing enforced at the typical and fast corners.
- Demo script uses the demo board's GPIO map from Tiny Tapeout's SDK.

- Engine count is a single setting in `spec/isa.toml`; RTL, model, bench and tests follow it. Verified at 4, 3 and 2 engines.
- Operating clock set to 36 MHz, constrained at 40 MHz. The USB receiver derives its timer constants from one `BIT` value and runs at 24 clocks per bit. UART, WS2812 and host-library dividers updated.
- Trace tool clears stale traces before writing (stale files had caused two false mismatches).
- Hardening experiments on GitHub Actions: six runs recorded in `results/README.md`. Four engines do not route in 8x4 tiles.
- Handover documents, launch kit, README rewrite, changelog, pinned requirements.

## Phase 5: hardening (29 to 30 November)

- First run failed in placement: the flow's synthesis used I/O pad cells as buffers. Fixed by excluding pad cells and using a short ABC script.
- 60 MHz does not close (-10.8 ns before repair). 40 MHz does.
- Routing congestion found: Metal3 is the only horizontal routing layer and four engines fill it to 92-97 %.

## Phase 4: verification (29 November)

- cocotb lockstep: RTL against the model at every clock, pads and all engine registers.
- Compiled Verilator replay harness, about a thousand times faster than cocotb.
- Random program generator; 3,200 programs (about 67 million clocks) with no mismatch.
- Independent device stand-ins: UART monitor, SPI flash, I2C sensor, WS2812 strip, JTAG TAP.
- Functional coverage: 201 goals, all hit.
- Formal proofs with SymbiYosys: FIFO, decoder, engine safety, host halt and reset in 68 clocks.
- Mutation testing: 120 mutants; every behaviour-changing mutant caught after one gap was closed.

## Phase 3: RTL (29 November)

- Fixed UART transmitter as a Tiny Tapeout flow proof.
- SystemVerilog engine, FIFO, host SPI target and top level, lint-clean with Verilator `-Wall`.

## Phase 2: golden model and toolchain (29 November)

- `spec/isa.toml` as the single source for encodings; generator for the SystemVerilog package, decoder and ISA reference.
- Assembler with labels, expressions and per-program sections; disassembler; cycle-accurate model with the host interface.
- Property tests: exhaustive assembler round trip, random programs never break the model.

## Phase 1: architecture (28 to 29 November)

- Compared PIO-style engines, a PRU-style CPU and an eFPGA with measured areas; chose engines.
- Hand-wrote eight protocol programs before freezing the instruction set.

## Phase 0: rules (28 November)

- Every competition constraint checked against its source in `docs/rules.md`.
