![](../../workflows/gds/badge.svg) ![](../../workflows/docs/badge.svg) ![](../../workflows/test/badge.svg)

# pioasic

**A small chip that can be reprogrammed to speak new wire protocols after it is manufactured.**

An entry for the [Jane Street protocol emulator ASIC competition](https://blog.janestreet.com/protocol-emulator-asic-competition/), designed for [Tiny Tapeout](https://tinytapeout.com) on the IHP 130 nm CMOS5L process.

> **Status: about 85 % complete.** Results marked "works" are from **simulation**. The final one-engine layout was still hardening on GitHub when work stopped (run 46412247027 on `main`; check the `gds` badge above). One- and two-engine builds already routed with zero violations and passed DRC and LVS. Nothing has run on real hardware. See [Current status](#current-status-and-known-limitations).

---

## Overview

Electronic parts talk over wires using protocols such as UART, SPI, I2C and USB. A normal chip has one fixed circuit per protocol. pioasic instead has small programmable **engines**: a host loads a short program, and the engine produces and reads the waveform that program describes.

Every instruction takes an exact number of clock ticks, so a program *is* a waveform. A UART transmitter is 6 instructions; a low-speed USB receiver is 28.

**The one idea:** there is no UART block, USB block or I2C block anywhere in the chip. Each engine has four general tools, and protocols are built from them in software:

| Tool | What it enables |
|---|---|
| `waitt`: wait for a pin, or give up when a timer runs out | USB clock recovery and NRZI decoding in one instruction; timeouts for any protocol |
| Run counter: counts equal bits in a row | Bit stuffing in USB, CAN and HDLC |
| CRC register with a programmable polynomial | Error checks for USB, CAN, Ethernet, SD |
| Small ALU with parity | UART and PS/2 parity, checksums |

### Key features

- Programmable engines sharing a 64-instruction memory, each with shift registers, FIFOs, a fractional clock divider, a timer, a CRC register and a run counter
- Ten working protocol programs (simulation): UART TX and RX, SPI modes 0 to 3, I2C with clock stretching, WS2812, PS/2, JTAG, low-speed USB receive and transmit, and CAN receive
- Two of them, CAN receive and USB transmit, were written after the hardware was frozen (git tag `rtl-freeze`), with no hardware change: the flexibility the competition asks for
- One spec file (`spec/isa.toml`) from which the assembler, model, hardware decoder, documentation and host library tables are all generated
- Verification: lockstep against a reference model at every clock, formal proofs, functional coverage and mutation testing

## Screenshots and demo

There are no screenshots yet; the layout does not exist until hardening passes. To add them:

1. **Chip layout:** after a passing `gds` workflow run, open the run's "viewer" page on GitHub Pages, take a screenshot, and save it as `docs/assets/layout.png`.
2. **Waveform:** build the cocotb test with waveforms on (add `COMPILE_ARGS += -DWAVES` in `test/Makefile`), run `make lockstep`, open `test/tb.fst` in GTKWave or Surfer, show the UART pin `uo_out[4]`, and save as `docs/assets/uart_waveform.png`.
3. **Test results:** run `make replay` and screenshot the terminal as `docs/assets/replay.png`.

Then add them here with `![Chip layout](docs/assets/layout.png)`.

## Tech stack

| Area | Tools |
|---|---|
| Hardware description | SystemVerilog (a conservative subset accepted by Yosys, Verilator and Icarus) |
| Chip flow | Tiny Tapeout flow on GitHub Actions: LibreLane 3.1.0.dev4, Yosys, OpenROAD, KLayout; PDK IHP SG13CMOS5L |
| Simulation | Icarus Verilog 13 with cocotb 2.0.1; Verilator 5.054 for the fast replay harness |
| Formal | SymbiYosys 0.71 with Bitwuzla |
| Toolchain and model | Python 3.12 (assembler, disassembler, cycle-accurate model, generators) |
| Tests | pytest, hypothesis |
| Host software | MicroPython (for the demo board's RP2350) |

## Project structure

```
pioasic/
├── spec/isa.toml          Single source of truth: every instruction encoding, register and host command
├── src/                   The chip itself (SystemVerilog) plus the Tiny Tapeout flow settings
│   ├── pio_engine.sv        One engine
│   ├── pio_fifo.sv          4-deep FIFO
│   ├── pio_host_spi.sv      SPI target the host talks to
│   ├── tt_um_..._pioasic.sv Top level: engines, memory, pins, flags
│   ├── pio_decode.sv        Instruction decoder (generated)
│   ├── pio_isa_pkg.sv       Constants (generated)
│   ├── config.json          Hardening settings
│   └── pioasic_synth.abc    Synthesis script used by the flow
├── tools/                 Python toolchain
│   ├── pioasic/             Assembler, disassembler, reference model, coverage, test bench
│   ├── gen.py               Generates the decoder, package, ISA reference and host tables from the spec
│   ├── mktraces.py          Records model runs for the fast RTL replay
│   ├── campaign.py          Random-program campaign
│   ├── mutate.py            Mutation testing
│   └── cov.py               Functional coverage report
├── docs/                  Documentation
│   ├── programs/            The ten protocol programs (.pasm)
│   ├── isa.md               Instruction set reference (generated)
│   ├── architecture.md      Why this design, with area numbers
│   ├── verification.md      How it was verified, every bug found
│   ├── decisions.md         Every decision and the alternative rejected
│   ├── rules.md             Competition rules with sources
│   ├── ai-usage.md          How AI tools were used
│   ├── DEFENSE.md           Fifty questions a chip designer might ask
│   └── info.md              Project description for the Tiny Tapeout datasheet
├── tests/                 Model-level tests, device stand-ins, random program generator
├── test/                  cocotb lockstep test (run by Tiny Tapeout's CI) and the Verilator replay harness
├── formal/                Formal proof scripts and properties
├── host/                  MicroPython host library and demo
├── study/                 Phase 1 area probes (not the real design)
├── results/               Numbers from every hardening run, mutation results, random campaign log
├── handover/              Final handover documents and launch kit
├── archive/               Superseded files kept for the record
├── info.yaml              Tiny Tapeout project description (tiles, pins, top module)
├── Makefile               Every command below
└── CHANGELOG.md           What was built, by phase
```

## Prerequisites

- macOS or Linux
- Python 3.11 or newer
- Verilator 5, Yosys 0.5x or newer, Icarus Verilog 12 or newer
- For `make formal` only: SymbiYosys and Bitwuzla

On macOS with Homebrew:

```bash
brew install verilator yosys icarus-verilog sby bitwuzla
```

On Ubuntu:

```bash
sudo apt-get install -y verilator yosys iverilog zlib1g-dev
```

Hardening needs no local tools: it runs on GitHub Actions when you push.

## Installation

```bash
git clone https://github.com/anirudh12032008/pioasic.git
```

```bash
cd pioasic
```

```bash
make .venv
```

`make .venv` creates a Python virtual environment in `.venv/` and installs the pinned packages in `requirements.txt`.

## How to run

| Command | What it does | Time |
|---|---|---|
| `make test` | Assembler, model, all programs, device stand-ins, host library, property tests | about 5 min |
| `make lint` | Verilator `-Wall` on the hardware | seconds |
| `make replay` | Hardware against the model at every clock: directed scenarios plus 50 random programs | about 1 min |
| `make asm` | Assemble and list every example program | seconds |
| `make coverage` | Functional coverage table | about 2 min |
| `make formal` | The four formal proofs | about 1 min |
| `make lockstep` | The same comparison in cocotb on Icarus (what Tiny Tapeout's CI runs) | about 10 min |
| `make campaign FIRST=10000 N=1000` | More random programs; results appended to `results/random.log` | about 10 min per 1,000 |
| `make mutation` | Mutation testing (needs `make replay` first) | about 1 hour |
| `make rtl-area` | Pre-layout cell area | about 3 min |
| `make gen` | Regenerate everything derived from `spec/isa.toml` | seconds |

Example: assemble the UART transmitter and see its encoding.

```bash
cd tools && ../.venv/bin/python -m pioasic.asm ../docs/programs/uart_tx.pasm
```

Using the chip from the demo board (MicroPython, untested on hardware):

```python
chip = Pioasic(machine_spi_xfer(spi, cs))
chip.reset()
chip.load("uart_tx")
chip.start(0, "uart_tx", clkdiv=dict(div_int=39, div_frac=16),
           pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1), ctrl=dict(out_right=1))
chip.exec(0, 0xA001)   # line idles high
chip.run(1)
chip.push(0, ord("A"))  # sends "A" at 115200 baud on uo_out[4]
```

## Configuration

There are no environment variables, secrets or API keys in this project.

The settings that matter:

| Setting | Where | Meaning |
|---|---|---|
| `engines` | `spec/isa.toml` | Number of engines built (1 to 4). Run `make gen` after changing it. |
| `CLOCK_PERIOD` | `src/config.json` | Timing constraint for hardening, in ns (25 = 40 MHz) |
| `PL_TARGET_DENSITY_PCT` | `src/config.json` | Placement density for hardening |
| `clock_hz` | `info.yaml` | Operating clock for the datasheet (36 MHz) |
| `tiles` | `info.yaml` | Chip area: `8x4` |
| `BIT` | `docs/programs/usb_ls_rx.pasm` | Clocks per USB bit (24 at 36 MHz) |

## Current status and known limitations

**Works, in simulation:**
- All ten protocol programs, against independent device stand-ins and decoders
- The hardware matches the reference model at every clock: 100,000 random programs on GitHub Actions plus directed tests, about 2.16 billion clocks, no mismatch
- Four formal proofs pass; 201 of 201 coverage goals hit; every behaviour-changing injected bug caught by mutation testing
- Timing closes at 40 MHz in the hardening flow

**Not done or not working:**
- **Layout:** this build has **one engine** (`engines = 1` in `spec/isa.toml`), because four engines do not fit the available wiring in 8x4 tiles. One engine runs every program, one protocol at a time. Its final hardening run was in progress at handover; earlier one- and two-engine runs routed cleanly and passed DRC and LVS (`results/README.md`).
- **Clock:** rated 36 MHz at the typical and fast corners. The slow corner (1.08 V, 125 °C) does not meet 40 MHz; a 25 MHz all-corner build was running on branch `t-allcorners`. 10 Mbit Ethernet is not possible at these speeds.
- Host SPI reads need SCK at most clk/6 (writes work up to clk/4). Recommended: clk/8 (4.5 MHz).
- The TX pin is low from reset until a program sets it high, which a UART receiver sees as a break.
- Ethernet, SWD and CAN transmit are not written. USB transmit and receive together (78 instructions) do not fit the 64-word memory at the same time.
- Nothing has run on an FPGA or real silicon. The demo-board script is untested.

## Roadmap

In priority order: a passing layout with precheck and gate-level simulation; hardware testing; CAN transmit; private instruction memory per engine to relieve routing. Full details and exact steps: [handover/REMAINING_WORK.md](handover/REMAINING_WORK.md).

## Documentation

| Document | For |
|---|---|
| [handover/ONE_PAGE_SUMMARY.md](handover/ONE_PAGE_SUMMARY.md) | The whole project on one page |
| [handover/SHORT_GUIDE.md](handover/SHORT_GUIDE.md) | Setup, use, key files and status in under 10 pages |
| [handover/FULL_GUIDE.md](handover/FULL_GUIDE.md) | Everything, with plain-language summaries and a glossary |
| [handover/REMAINING_WORK.md](handover/REMAINING_WORK.md) | What is left and exactly how to do it |
| [handover/launch-kit.md](handover/launch-kit.md) | Social posts, video script and shot list |
| [docs/isa.md](docs/isa.md) | Instruction set reference |
| [docs/verification.md](docs/verification.md) | Verification results and the bug log |

## License and credits

Apache License 2.0, see [LICENSE](LICENSE). The project started from Tiny Tapeout's [ttihp-verilog-template](https://github.com/TinyTapeout/ttihp-verilog-template), which is Apache-2.0, so the whole project keeps that licence.

- Author: Anirudh Sahu
- Built with substantial help from an AI coding assistant (Claude); see [docs/ai-usage.md](docs/ai-usage.md)
- Inspired by the RP2040's PIO block and TI's PRU, both named in the competition brief
- Tiny Tapeout for the template, flow and shuttle; IHP for the open PDK
