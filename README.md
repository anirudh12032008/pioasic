# pioasic: a programmable protocol engine

An entry for the Jane Street protocol emulator ASIC competition, targeting Tiny Tapeout on IHP SG13CMOS5L at 8x4 tiles.

**Status (29 Nov 2026):** RTL written and matching its reference model clock for clock in simulation. **Not yet hardened**: no GDS, no precheck, no gate-level run. Every result below is labelled with how it was obtained.

## What it is

Four small engines share a 64-instruction memory. Each engine runs a short program whose every instruction takes an exact, known number of clocks, so a program *is* a waveform: UART, SPI, I2C, WS2812, PS/2, JTAG and low-speed USB receive are each 4 to 28 instructions. A host (the demo board's RP2350) loads programs and exchanges data over SPI.

## The one idea

Protocols differ in framing but share a small set of needs: shift bits at exact times, wait for a pin, give up after a while, count runs of equal bits, and check a CRC. So instead of protocol blocks there are four generic pieces in every engine:

- **`waitt`**: wait for a pin event *or* for the engine's timer. An edge re-arms the timer; a timeout is information. That one instruction is USB's clock recovery and NRZI decoder, PS/2's watchdog, and a timeout for anything else.
- **A run counter**: "n equal bits in a row" is bit stuffing in USB, HDLC and CAN.
- **A CRC register** with a programmable polynomial, fed by whatever the program shifts.
- **A small ALU** with parity, so checks happen in the engine and not in the host.

A new protocol is a new program. Nothing in the hardware knows what USB is.

## Protocols

Instruction counts are exact (`make asm`). Speeds are design estimates from the clock budget at 60 MHz, not measurements.

| Protocol | Instructions | Estimated maximum | Checked in simulation against |
|---|---|---|---|
| UART TX, 8N1 | 6 | 7.5 Mbaud | UART monitor at 115200 baud with the real fractional divider |
| UART RX, 8N1, framing error flag | 9 | 7.5 Mbaud | loopback from the TX engine |
| SPI controller, modes 0 to 3 | 2 + 3 | 15 MHz write, about 5 MHz read | SPI flash stand-in: JEDEC ID and memory read |
| I2C controller, clock stretching | 19 | 400 kHz as written | I2C sensor stand-in: register read with repeated START and stretching |
| WS2812 | 4 | 800 kHz (fixed by the LED) | pulse widths against the datasheet windows |
| PS/2 device to host, parity, watchdog | 15 | 16.7 kHz (fixed by the device) | generated frames, bad parity, stalled clock |
| JTAG TAP driver | 6 | about 6 MHz TCK | 16-state TAP stand-in: IDCODE read |
| Low-speed USB receive | 28 | 1.5 Mbit/s | generated packets with stuffing, ±1.5 % clock, bad CRC |

Not done: USB transmit, 10 Mbit Ethernet, CAN, SWD.

## How it is verified

| Technique | Result so far | Kind |
|---|---|---|
| RTL against the Python model at every clock, pads and every engine register | 893,750 clocks of directed scenarios and 66.8 million clocks of 3,200 random programs: all equal | RTL simulation |
| Functional coverage | 201 of 201 goals | model |
| Formal proofs by induction: FIFO, decoder, engine halt/fault/reset, host command | 4 of 4 pass | formal |
| Assembler round trip | all 36,976 legal words, 5 side-set widths | model |
| Mutation testing, 120 injected bugs | 115 caught at first; after closing one real hole, every behaviour-changing mutant is caught (3 are equivalent) | RTL simulation and formal |

The details, the bugs found and how each was caught are in [docs/verification.md](docs/verification.md).

## Reproduce

Needs Python 3.11+, Verilator 5, Yosys, Icarus Verilog; `sby` and `bitwuzla` for the proofs.

| Command | What it does | Time |
|---|---|---|
| `make test` | assembler, model, programs, devices, host library, property tests | about 5 min |
| `make lint` | Verilator `-Wall` on the RTL | seconds |
| `make replay` | RTL against the model: directed scenarios and 50 random programs | about 1 min |
| `make lockstep` | the same comparison in cocotb (this is the test the gate-level run uses) | about 10 min |
| `make formal` | the four proofs | about 1 min |
| `make coverage` | functional coverage table | about 2 min |
| `make mutation` | mutation testing | about 1 hour |
| `make rtl-area` | pre-layout cell area | about 3 min |
| `make gen` | regenerate the decoder, the package, the ISA reference and the host tables from `spec/isa.toml` | seconds |

## Where things are

- [spec/isa.toml](spec/isa.toml): the single source for every encoding
- [docs/isa.md](docs/isa.md): instruction set reference (generated)
- [docs/architecture.md](docs/architecture.md): why this architecture, with area numbers
- [docs/programs/](docs/programs/): the protocol programs
- [docs/decisions.md](docs/decisions.md): every decision and the alternative rejected
- [docs/rules.md](docs/rules.md): the competition rules with sources
- [docs/ai-usage.md](docs/ai-usage.md): how AI was used
- `src/`: RTL. `tools/pioasic/`: assembler and model. `tests/`, `test/`, `formal/`: verification. `host/`: MicroPython library.
