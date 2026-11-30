# pioasic — one-page summary

**What it is.** A small chip design that can be reprogrammed to speak different wire protocols after it is manufactured. Built as an entry for the Jane Street protocol emulator ASIC competition, for Tiny Tapeout on the IHP 130 nm CMOS5L process. Repository: https://github.com/anirudh12032008/pioasic

**How it works.** Programmable engines share a 64-instruction memory. A host (the demo board's RP2350) loads short programs over SPI. Each instruction takes an exact number of clock ticks, so a program is a waveform. There are no protocol-specific circuits: each engine has a timer-with-wait, a run counter, a CRC register and a small ALU, and protocols are built from those.

**Status: about 85 % complete** (30 November 2026, end of the last working session).

- **Working in simulation:** ten protocol programs: UART TX and RX, SPI modes 0-3, I2C with clock stretching, WS2812, PS/2, JTAG, low-speed USB receive and transmit, CAN receive. CAN receive and USB transmit were written **after the hardware was frozen** (git tag `rtl-freeze`), with no hardware change.
- **Verified:** the hardware matches its reference model at every clock over 100,000 random programs on GitHub Actions plus directed tests (about 2.16 billion clocks, no mismatch); four formal proofs; 201/201 coverage goals; mutation testing catches every behaviour-changing injected bug.
- **Chip layout:** one- and two-engine versions route with zero violations and pass DRC and LVS. Four engines do not fit the wiring. The final one-engine build was still hardening on GitHub when the session ended (run 46412247027). It is rated at 36 MHz at the typical and fast corners; the slow corner (1.08 V, 125 °C) is not met at that speed. A 25 MHz all-corner build (branch `t-allcorners`, run 46412252064) was also running.
- **Not done:** nothing has run on real hardware.

**Start it in four steps** (macOS or Linux; Python 3.11+, Verilator, Yosys, Icarus Verilog):
1. `git clone https://github.com/anirudh12032008/pioasic && cd pioasic`
2. `make .venv`
3. `make test`
4. `make replay`

**Top things left** (exact steps in REMAINING_WORK.md):
1. Check that `gds` run 46412247027 on `main` finished with all jobs green (GDS, precheck, gate-level test).
2. Fill in your own review table in `docs/ai-usage.md`.
3. Submit when Jane Street publishes the form (deadline 18 January 2027).
