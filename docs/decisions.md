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
