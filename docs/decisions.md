# Design decisions

Each entry records what we chose, why, and the alternative we rejected. The newest entry is at the bottom.

## D0.1 — Target the IHP SG13CMOS5L flow pinned to the template's `main` branch (29 Nov 2026)

**Chosen:** `ttihp-verilog-template` `main` at `1b6c4c7`, `tt-gds-action@ttihp27a`, PDK `ihp-sg13cmos5l`. We pin these commits so that results stay reproducible.
**Rejected:** The `cmos5l` branch, and `ihp-sg13g2`. Jane Street says `main` now targets CMOS5L, so the `cmos5l` branch is no longer needed. SG13G2 is a different process from the March 2027 shuttle.

## D0.2 — Budget area against the real 8x4 boundary, not "1.0 mm²" (29 Nov 2026)

**Chosen:** 1724.16 × 710.64 µm (1.225 mm²) from the precheck tile table, less the core margins in `config.json`, measured once we have a first hardened run.
**Rejected:** The blog's figure of 32 × 202 × 155 µm (1.0 mm²). It leaves out the inter-tile space, so it understates the area by about 20 %. Using it would make the 25 % margin less conservative than it looks.

## D0.3 — Treat SRAM on CMOS5L as unproven until we harden it ourselves (29 Nov 2026)

**Chosen:** Keep flip-flop instruction memory as the baseline. SRAM is an option only if a trial harden in Phase 1 passes precheck.
**Rejected:** Planning around SRAM from the start. The contest permits it, but the CMOS5L macros are SG13G2 files reached through a symlink, Tiny Tapeout has not confirmed them, and no silicon exists.

## D0.4 — No FPGA demonstration; replace Phase 6 hardware with simulated devices (29 Nov 2026)

**Chosen:** No FPGA board is available. Phase 6 becomes a "virtual bench": the same RTL in Verilator, wired to independent behavioural models of a USB-serial adapter, an SPI flash, an I2C sensor and a WS2812 strip. Each model gets its own checker. Every such claim is labelled **simulation**, never FPGA or silicon. Pin constraints for an FPGA port are not written, because nothing would test them. The MicroPython host library is still written, but it can only be tested against the Python model of the host interface.
**Rejected:** Keeping the ECP5 demo and buying a board. That costs money and shipping time inside a 35-day RTL window, and the rules make a demo optional. If a board turns up before 3 January, the virtual bench's device models carry over unchanged.

## D1.1 — PIO-style engines, not a CPU or an eFPGA (29 Nov 2026)

**Chosen:** Four identical timed engines with a small ALU, a timer and a CRC register each.
**Rejected:** A tiny CPU, because without SRAM its program memory alone costs about 336,000 µm² for 256 instructions and it runs one protocol at a time. An eFPGA, because the budget holds only about 120 LUTs and it needs a place-and-route toolchain that I would have to write.

## D1.2 — Instruction memory is 64 × 16 in flip-flops, shared, with four read ports (29 Nov 2026)

**Chosen:** 64 words, measured at 127,500 µm².
**Rejected:** 128 words (255,700 µm², over budget). 32 words (too small for I2C plus UART). An SRAM macro (28,100 µm² for 256 × 16, but unproven on CMOS5L and single-port). This reopens only if an SRAM trial passes precheck before the instruction set freezes.

## D1.3 — Generic primitives instead of protocol blocks (29 Nov 2026)

**Chosen:** `waitt` (wait for a pin event or the timer), `set tgl`, a run counter and a per-engine CRC. The USB program uses these for clock recovery, NRZI and bit unstuffing.
**Rejected:** A dedicated edge detector with clock recovery, an NRZI codec and a shared CRC unit. Each would serve one or two protocols, and a shared unit needs ownership rules between engines that would have to be verified.

## D1.4 — Side-set is not optional per instruction (29 Nov 2026)

**Chosen:** A 4-bit field split by configuration into side-set bits and delay bits.
**Rejected:** PIO's optional side-set bit. It would shrink the delay range, and the only program that wanted it (UART TX) costs two more instructions without it.

## D1.5 — Programs never execute data; the host can inject one instruction (29 Nov 2026)

**Chosen:** No `out exec` or `mov exec`. The host interface has an "execute this instruction on engine N" command.
**Rejected:** PIO's `exec` destinations. With open-drain as a pin setting, I2C no longer needs them, and removing them means the set of instructions an engine can run is exactly what is in memory plus what the host sends, which is simpler to verify.

## D1.6 — Ethernet reduced to transmit only, and only if time remains (29 Nov 2026)

**Chosen:** USB low-speed receive is the main stretch goal. 10 Mbit Ethernet transmit is attempted only after 20 December.
**Rejected:** Ethernet receive. It needs clock recovery at 3 samples per half-bit and external magnetics, and with no hardware it could only be tested against our own model.

## D3.1 — Harden on GitHub Actions (29 Nov 2026)

**Chosen:** The Tiny Tapeout `gds` workflow on GitHub Actions, in a repo the owner creates and pushes to.
**Rejected:** A local Nix or Docker install of the flow. It is the fallback if a run passes the 6-hour limit, as the rules allow.

## D3.2 — The week-one flow proof uses the full 8x4 tile size (29 Nov 2026)

**Chosen:** The fixed UART transmitter is hardened at 8x4 with a 16.6 ns clock, so the first run already exercises the real floorplan, pin positions and clock target.
**Rejected:** A 1x1 proof. It would run faster but would prove nothing about the size we will submit.

## D3.3 — Asynchronous reset through a two-flop synchroniser (29 Nov 2026)

**Chosen:** `rst_n` asserts reset at once and releases it on a clock edge, two clocks later. Every flop uses the library's built-in asynchronous reset pin.
**Rejected:** Synchronous reset. The CMOS5L library has no flop without a reset pin, so a synchronous reset would add a gate in front of about 3,750 flops while the built-in pin went unused.

## D3.4 — A conservative SystemVerilog subset (29 Nov 2026)

**Chosen:** `logic`, `always_ff`, `always_comb`, functions, and package constants written with their full name (`pio_isa_pkg::NAME`). Checked on Verilator 5.054, Yosys 0.71 and Icarus 13.
**Rejected:** `import pio_isa_pkg::*`. Yosys 0.71 refused it in a module header, and the flow's Yosys version is not yet known to us. Package functions were dropped for the same reason: legality is a generated module, `pio_decode`, not a function.

## D3.5 — The instruction memory is read combinationally for now (29 Nov 2026)

**Chosen:** `mem[pc]` feeds the decoder in the same clock. This matches the model's definition exactly and needs no forwarding.
**Rejected for now:** The one-clock-ahead fetch register described in the architecture study. It shortens the critical path but must forward host writes. It goes in only if the first hardening run misses timing at 60 MHz.

## D3.6 — The instruction memory resets to an illegal instruction (29 Nov 2026)

**Chosen:** Every word resets to `0xF000`, so an engine that runs off the end of its program faults and stops.
**Rejected:** Leaving memory unreset. Flops do not power up at a known value, and since the library's flops all have a reset pin, resetting them costs nothing.

## D4.1 — Lockstep by replay (29 Nov 2026)

**Chosen:** Each scenario runs once on the model and records inputs, pads and internal registers per clock. The inputs are replayed into the RTL and everything is compared at every clock. The same test runs on the gate-level netlist, comparing pads only.
**Rejected:** Stepping model and simulator together inside cocotb. It would need every scenario rewritten as a coroutine. Replay is sound because the recorded inputs are only valid while the outputs match, and the outputs are asserted equal at every clock.

## D4.2 — Coverage is collected on the model, not in the simulator (29 Nov 2026)

**Chosen:** The Python model counts 201 coverage goals while any scenario runs. Because lockstep shows the RTL equal to the model at every clock of those scenarios, model coverage is RTL coverage for them.
**Rejected:** SystemVerilog covergroups. Neither Icarus nor Yosys supports them, and they would be a second definition of the same events.

## D4.3 — A compiled replay harness beside cocotb (29 Nov 2026)

**Chosen:** `test/replay.cpp` with Verilator compares pads and a CRC of all engine registers at about a million clocks per second. cocotb stays as the test that the gate-level flow runs.
**Rejected:** cocotb alone. At about 1,500 clocks per second, 100,000 random programs and a mutation campaign were out of reach.

## D4.4 — Gate-level runs skip the random programs and alignment sweeps (29 Nov 2026)

**Chosen:** Under `GATES=yes` the test runs every example program and device scenario, comparing pads at every clock.
**Rejected:** The full suite at gate level. It would take many hours per run on Icarus, and random programs find RTL-versus-model differences, which gate level is not there to find. This will be revisited once the first gate-level run has been timed.

## D6.1 — The host library's constants and programs are generated (29 Nov 2026)

**Chosen:** `host/pioasic_tables.py` is generated from the spec and the assembled example programs, and `make test` fails if it is stale.
**Rejected:** Typing command codes and register layouts into the MicroPython file. MicroPython cannot read TOML, but a hand copy would be exactly the kind of drift the single spec file exists to prevent.

## D5.1 — Synthesis strategy AREA 0, with the I/O pad cells excluded (29 Nov 2026)

**Chosen:** `SYNTH_STRATEGY: "AREA 0"` and the fifteen `sg13cmos5l_IOPad*` cells in `EXTRA_EXCLUDED_CELLS`.
**Why:** The first hardening run failed in placement at 81 % utilisation. The flow puts the I/O pad library beside the standard cells for synthesis, and its default ABC script used 22 pad cells (14,400 um2 each) as buffers and added 34,000 ordinary buffers: 1,207,000 um2 in all. Reproduced locally: the same script with only standard cells gives 516,000, and AREA 0 gives 503,000 with one buffer.
**Rejected:** Cutting to 3 engines first. The area was a synthesis artefact, not the design, so cutting would have thrown away capability to hide a tool problem.

## D5.2 — The clock target is 40 MHz, not 60 MHz (30 Nov 2026)

**Chosen:** 40 MHz. At 60 MHz the worst path was 10.8 ns late after clock-tree synthesis and two hours of repair left 287 failing endpoints. At 40 MHz the flow closes with a small repair.
**Rejected:** Keeping 60 MHz with a fetch register (decision D3.5). It may come back, but only after the design routes; routing is the harder problem. The rules set no clock target.
**Cost:** 10 Mbit Ethernet is out. Low-speed USB needs an exact multiple of 1.5 MHz, so the board clock should be 36 or 42 MHz and the timer constants in the USB program change with it.

## D5.3 — Four engines do not route in 8x4 tiles (30 Nov 2026)

**Found:** Only Metal2, Metal3 and Metal4 carry signals, and Metal3 is the only horizontal layer. Four engines need about 5.4 m of wire and fill Metal3 to 92-97 %; detailed routing never got below 56,000 violations. Three engines reach 66 %, two reach 46 %.
**What this corrects:** The Phase 1 budget counted cell area (41 % utilisation, comfortably inside the margin) and assumed wiring would follow. On this process, wiring is the limit, not cells.
**Open:** two engines route (9 violations left and falling when the time cap hit). Three engines are not yet shown to route. The choice waits for runs on faster runners.

## D5.4 — One engine, and setup timing signed off at the typical and fast corners (30 Nov 2026)

**Found:** Two engines and one engine both route with zero violations and pass DRC and LVS. Both missed setup timing only at the slow corner (1.08 V, 125 C) at the 40 MHz constraint; the typical and fast corners pass, with no hold violations.
**Chosen:** One engine on `main`, because a one-engine run takes about 1.6 hours against 4 for two engines, and the owner's access ended the same day. Setup is enforced at the typical and fast corners (`SETUP_VIOLATION_CORNERS`), so the chip is rated at 36 MHz at nominal voltage and room temperature, not at 1.08 V and 125 C. A run on branch `t-allcorners` enforces every corner at 25 MHz to give a fully signed-off rating.
**Rejected:** Two engines on `main` (would not finish in time). Hiding the slow-corner miss (the rating is stated wherever the clock is).
**Cost:** One engine runs one protocol at a time. Every program still works; a second engine only adds concurrency. The host interface keeps four slots, so software is unchanged.

