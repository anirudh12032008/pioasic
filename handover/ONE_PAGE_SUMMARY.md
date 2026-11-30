# pioasic — one-page summary

**What it is.** A small chip design that can be reprogrammed to speak different wire protocols (UART, SPI, I2C, USB and others) after it is manufactured. Built as an entry for the Jane Street protocol emulator ASIC competition, for Tiny Tapeout on the IHP 130 nm CMOS5L process. Repository: https://github.com/anirudh12032008/pioasic

**How it works.** Small engines share a 64-instruction memory. A host (the demo board's RP2350) loads short programs over SPI. Each instruction takes an exact number of clock ticks, so a program is a waveform. There are no protocol-specific circuits: each engine has a timer-with-wait, a run counter, a CRC register and a small ALU, and protocols are built from those.

**Status: about 65 % (draft, updated at the end of the session).**
- Working in simulation: eight protocol programs (UART TX/RX, SPI modes 0-3, I2C with stretching, WS2812, PS/2, JTAG, low-speed USB receive), assembler, cycle-accurate model, RTL that matches the model clock for clock over about 67 million clocks, four formal proofs, 201/201 coverage goals, mutation testing (every behaviour-changing injected bug caught).
- Not yet done: a chip layout (GDS) that passes Tiny Tapeout precheck. Four engines do not route in the available area; 2- and 3-engine versions are being hardened.
- Nothing has run on real hardware.

**Start it in four steps** (macOS or Linux, Python 3.11+, Verilator, Yosys, Icarus Verilog):
1. `git clone https://github.com/anirudh12032008/pioasic && cd pioasic`
2. `make .venv` (creates the Python environment)
3. `make test` (assembler, model, programs, devices, host library)
4. `make replay` (the hardware description against the model)

**Top things left** (details in REMAINING_WORK.md):
1. A passing GDS, precheck and gate-level test on `main`
2. Your own review entries in `docs/ai-usage.md`, and the final submission (form not yet published by Jane Street; deadline 18 January 2027)
3. USB program constants for the lower clock; 100,000-program random campaign; USB transmit
