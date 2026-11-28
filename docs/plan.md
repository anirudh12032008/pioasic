# Plan for the remaining phases

Written at the end of Phase 2 (29 Nov 2026) so that work can continue from the repo alone.

## Where things stand

- Phases 0, 1 and 2 are done. `make test` passes (19 tests, about 4 minutes).
- `spec/isa.toml` is the only place encodings live. `tools/pioasic/model.py` is the reference for behaviour: the RTL must match it clock for clock.
- No RTL exists. `study/probe.v` is an area sketch only and must not be reused as the design.
- Nothing has been pushed anywhere, and nothing has been hardened.

## Standing instructions from the owner

- Do not stop for approval between phases; give the ten-line summary and three questions and carry on.
- Never push, submit, email or post. Hardening on GitHub Actions needs the owner to create the repo and say so.
- No FPGA board: Phase 6 is a simulated bench (decision D0.4).
- No AI attribution lines in commits.
- Every decision goes in `docs/decisions.md` with the rejected alternative. Every claim needs a make target.

## Behaviour the RTL must copy from the model

These are the points that are easy to get wrong. Read `model.py` beside each.

1. **Everything reads state from before the clock edge.** Host writes, engine execution, FIFO pushes and pops all use pre-edge values and commit together.
2. **Latency.** Inputs: two flops, then XOR with `inv`. Outputs: `out_r`/`dir_r`, then one more pad register. Open-drain: `oe = dir & ~(od & out)`.
3. **Pin write priority.** Engine 0 first, engine 3 last (highest wins). Inside one engine: the instruction's own write, then side-set on top.
4. **Tick and delay.** The divider ticks when `cnt <= 1`. On a tick: if `dly > 0` it counts down, otherwise one instruction is evaluated. The timer counts down on every tick unless that tick's instruction loaded it.
5. **Stalls change nothing**, with two exceptions: side-set is still applied, and an `out` on an empty OSR with autopull refills it and retries next tick.
6. **`wait change`** records the pin on its first tick and completes on a later tick when the pin differs. Any completed instruction clears the "waiting" state.
7. **Host exec** runs on the clock it arrives, ignores divider and delay, never advances the PC by itself, and is dropped with `exec_stall` set if it would stall. That clock's normal tick is skipped.
8. **Illegal instruction** sets `fault`; the engine stops until the host resets it.
9. **Instruction fetch** is defined as `mem[pc]` on the tick. A registered prefetch in RTL must forward host writes to the address being fetched.
10. **RX_POP** shows the head word and removes it only after 32 bits are read, so the FIFO needs to expose its second entry.
11. **CRC init** with `crc_ones`: ones from bit 31 down to the lowest set bit of `POLY`.

## Phase 3: RTL (target: done by 13 December)

1. Copy the template files (`info.yaml`, `src/config.json`, `test/`, workflows) at commit `1b6c4c7`. Set tiles 8x4, `CLOCK_PERIOD` 16.6, top `tt_um_<github user>_pioasic`.
2. Week-one proof: a fixed UART transmitter on `uo_out[4]`, hardened end to end. This needs the owner's decision on where hardening runs (GitHub Actions or local Nix/Docker).
3. Check what the flow's Yosys accepts before writing SystemVerilog in earnest: packages, `always_ff`, `logic`, enums. If packages fail, generate a `.svh` of `localparam`s from the same spec.
4. Modules, one per file: `pio_isa_pkg`, `pio_fifo`, `pio_imem`, `pio_decode`, `pio_engine`, `pio_pins`, `pio_host_spi`, `tt_um_*` top.
5. Lint with `verilator --lint-only -Wall`, no waivers without a comment.
6. Open question to settle with a harden: prefetch register or combinational read for the instruction memory.

## Phase 4: verification (target: done by 3 January, with RTL freeze)

1. cocotb lockstep: step RTL and model with the same inputs; compare pads every clock and FIFO contents through the host interface. Reuse `tests/test_programs.py` stimulus through a shared bench interface.
2. Independent checkers, one per protocol, written without importing `pioasic.model`.
3. Random program generator: start from `test_random_programs_never_crash_the_model`, bias toward legal words, add host traffic. Nightly target 100,000 programs; minimise failures with hypothesis shrinking and keep each as a directed test.
4. Functional coverage with goals, collected in the Python model so RTL and model runs share it.
5. SymbiYosys: FIFO, decoder (every word is legal or faults), host can halt and reset any engine within a bounded number of clocks.
6. Mutation testing on RTL: report kill rate per technique (directed, random lockstep, formal).
7. Gate-level simulation of every example program.

## Phases 5 to 7

- **Physical:** harden at 8x4; record every run in `results/`. Cut order if over 75 % utilisation: 3 engines, then 48 instructions.
- **Demonstration:** simulated bench with device models; MicroPython host library tested against the model's host interface; one new protocol after freeze (CAN is the candidate, using the run counter's "equal bits" mode).
- **Write-up:** README, `docs/ai-usage.md`, `docs/DEFENSE.md`.

## Known gaps

- USB transmit and 10 Mbit Ethernet transmit programs are not written.
- `jmp` conditions 9, 14 and 15 are unassigned (illegal).
- The SPI controller read path limit (about 5 MHz) is an estimate; measure it in lockstep with a delayed-sample program variant.
- SRAM on CMOS5L is still untested (decision D0.3).
