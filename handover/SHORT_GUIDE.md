# pioasic — short guide

For the whole picture on one page, see [ONE_PAGE_SUMMARY.md](ONE_PAGE_SUMMARY.md). For every detail, see [FULL_GUIDE.md](FULL_GUIDE.md).

Contents: 1. What it is · 2. How it works · 3. Set up and run · 4. Key files · 5. How it was verified · 6. Hardening · 7. Status · 8. Known issues

---

## 1. What it is

pioasic is a chip design that can be reprogrammed to speak wire protocols after it is manufactured. It is an entry for the Jane Street protocol emulator ASIC competition, for Tiny Tapeout on the IHP 130 nm CMOS5L process, in 8x4 tiles (1.225 mm²).

The competition requires UART, SPI and I2C, treats low-speed USB and 10 Mbit Ethernet as stretch goals, and judges mainly on flexibility: can the chip be taught protocols it was not designed for? The rules and their sources are in `docs/rules.md`.

The deliverables the rules require are RTL, tests, a passing GDS and precheck from the Tiny Tapeout flow, architecture and instruction set documentation, a toolchain with example programs, and a verification write-up. All exist except the passing GDS and precheck. The deadline is 18 January 2027.

## 2. How it works

**Engines.** Up to four identical engines share one 64 × 16-bit instruction memory. Each runs its own program. Every instruction takes one tick plus an optional delay, so a program is an exact description of a waveform.

Each engine has: a 6-bit program counter with a loop range, scratch registers X and Y, input and output shift registers with auto push and pull, a 4-word FIFO in each direction, a 16.8 fractional clock divider, a 16-bit timer, a CRC register with a programmable polynomial, and a run counter.

**No protocol hardware.** Four general tools replace protocol blocks:

| Tool | Used for |
|---|---|
| `waitt`: wait for a pin, a flag or a pin change, or give up when the timer reaches zero | USB clock recovery and NRZI decoding; PS/2 watchdog; any timeout |
| Run counter | Bit stuffing (USB, HDLC, CAN) |
| CRC register | USB CRC16, CAN, Ethernet |
| ALU with parity | PS/2 and UART parity |

**Pins.** 16 protocol pins, P0 to P15. P0–P7 are the bidirectional `uio` pins, each optionally open-drain (for I2C) and inverted. P8–P15 read `ui_in` and drive `uo_out`. Host SPI uses `ui_in[0..2]` and `uo_out[0]`; `uo_out[1]` is an interrupt.

**Host.** The demo board's RP2350 loads programs and exchanges data over SPI (mode 0, at most 4.5 MHz at a 36 MHz chip clock). Commands: write memory, write configuration, push, pop, execute one instruction, read status, start/stop/reset engines, set and clear flags. All state is lost when the design is deselected, so the host reloads.

**Programs.** Ten are written and work in simulation. The last two were written after the hardware was frozen (git tag `rtl-freeze`), with no hardware change:

| Protocol | Instructions |
|---|---|
| UART transmit, 8N1 | 6 |
| UART receive, framing error | 9 |
| SPI controller, modes 0–3 | 2 + 3 |
| I2C controller, clock stretching | 19 |
| WS2812 | 4 |
| PS/2 receive, parity, watchdog | 15 |
| JTAG TAP driver | 6 |
| Low-speed USB receive | 28 |
| Low-speed USB transmit (after freeze) | 50 |
| CAN receive, CRC-15, stuff errors (after freeze) | 53 |

## 3. Set up and run

Needs macOS or Linux, Python 3.11+, Verilator 5, Yosys, and Icarus Verilog. SymbiYosys and Bitwuzla are only for `make formal`.

```bash
brew install verilator yosys icarus-verilog sby bitwuzla
```

```bash
git clone https://github.com/anirudh12032008/pioasic.git
```

```bash
cd pioasic
```

```bash
make .venv
```

```bash
make test
```

```bash
make replay
```

`make test` should end with all tests passed. `make replay` should print two lines ending in `0 failed`.

Other targets: `make lint`, `make asm`, `make coverage`, `make formal`, `make lockstep` (about 10 minutes), `make campaign FIRST=… N=…`, `make mutation` (about an hour), `make rtl-area`, `make gen`.

**Writing a new program:** put a `.pasm` file in `docs/programs/`, run `make asm` to check it, then `make gen` to add it to the host library tables. Test it like the examples in `tests/test_programs.py`.

**Changing the engine count:** edit `engines` in `spec/isa.toml`, run `make gen`, then `make test` and `make replay`.

**Hardening:** push to GitHub; the `gds` workflow builds the layout, runs precheck and the gate-level test. Results appear under the repo's Actions tab.

## 4. Key files

| Path | What it is |
|---|---|
| `spec/isa.toml` | The single definition of every encoding, register and command. Edit this, never the generated files. |
| `src/pio_engine.sv` | One engine |
| `src/tt_um_anirudh12032008_pioasic.sv` | Top level: engines, memory, pins, flags |
| `src/pio_host_spi.sv`, `src/pio_fifo.sv` | Host interface, FIFO |
| `src/pio_decode.sv`, `src/pio_isa_pkg.sv` | Generated from the spec |
| `src/config.json`, `info.yaml` | Hardening settings, Tiny Tapeout project description |
| `tools/pioasic/model.py` | The reference model: the definition of correct behaviour |
| `tools/pioasic/asm.py` | Assembler and disassembler |
| `tools/gen.py` | Generates the SystemVerilog package and decoder, `docs/isa.md`, `host/pioasic_tables.py` |
| `docs/programs/*.pasm` | Protocol programs |
| `tests/` | Model tests, device stand-ins (`devices.py`), random generator |
| `test/test.py`, `test/replay.cpp` | Lockstep in cocotb, and the fast Verilator replay |
| `formal/` | Proofs |
| `host/` | MicroPython library |
| `results/README.md` | Every hardening run |
| `docs/decisions.md`, `docs/verification.md` | Why things are as they are; how they were checked |

## 5. How it was verified

All results are simulation or formal, none from hardware.

- **Lockstep:** the RTL is compared with the model at every clock, including every register in every engine. About 2.16 billion clocks over directed tests and 103,200 random programs (100,000 of them on GitHub Actions), with no mismatch.
- **Device stand-ins** that share no code with the model: UART monitor, SPI flash, I2C sensor, WS2812 strip, JTAG TAP.
- **Formal proofs** (SymbiYosys, by induction): FIFO correctness, decoder completeness, engine halt/fault/reset safety, and that the host can halt and reset any engine within 68 clocks from any state.
- **Coverage:** 201 of 201 goals.
- **Mutation testing:** 120 injected bugs. Random programs caught 93 %, directed tests 72 %, formal 22 %, all together 96 %. After one gap was closed, every behaviour-changing mutant is caught; the 3 survivors are equivalent.
- **Bugs found:** 15, all listed in `docs/verification.md`.

## 6. Hardening

Hardening is Tiny Tapeout's flow (LibreLane: synthesis, placement, clock tree, routing) on GitHub Actions. Every run is in `results/README.md`. What was learned:

1. **Pad cells used as buffers.** The flow's synthesis put I/O pad cells in its library and used them as buffers, doubling the area. Fixed by excluding them and using a short synthesis script (`src/pioasic_synth.abc`).
2. **60 MHz does not close.** The worst path was 10.8 ns late. 40 MHz closes. The chip is specified to run at 36 MHz, which gives low-speed USB an exact 24 clocks per bit.
3. **Four engines do not route.** Only Metal2–4 carry signals and Metal3 is the only horizontal layer. Four engines fill it to 92–97 %. Two engines route almost cleanly; three are being tested.

## 7. Status

About 75 % of the planned project is complete. See `REMAINING_WORK.md` for everything left, in priority order, with exact steps.

| Done | Not done |
|---|---|
| Rules, architecture, decisions documented | Passing GDS and precheck |
| Spec, assembler, disassembler, model | Gate-level simulation |
| Ten programs working in simulation, two added after the freeze | Ethernet, SWD, CAN transmit |
| RTL matching the model; 100,000 random programs | |
| Lockstep, proofs, coverage, mutation testing | Anything on real hardware |
| Host library (tested against the model only) | Owner's review entries in `docs/ai-usage.md` |

## 8. Known issues

- No layout has passed precheck.
- The final engine count depends on which version routes; at 2 engines, only two protocols can run at the same time.
- Host SPI reads need SCK at most clk/6. Use clk/8.
- The TX pin is low from reset until a program sets it high; a UART receiver sees that as a break.
- The MicroPython demo's pin numbers are not checked against the demo board's pin map.
- Several tests were written by the same author as the model; the device stand-ins reduce, but do not remove, the risk of a shared misunderstanding.
