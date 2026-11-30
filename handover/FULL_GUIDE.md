# pioasic — full guide

The complete reference for this project. Each section ends with an **In simple words** box for readers without a technical background. A glossary is at the end.

Shorter versions: [ONE_PAGE_SUMMARY.md](ONE_PAGE_SUMMARY.md) and [SHORT_GUIDE.md](SHORT_GUIDE.md). What is left to do: [REMAINING_WORK.md](REMAINING_WORK.md).

## Table of contents

1. Purpose and goals
2. The competition and its rules
3. Architecture: why programmable engines
4. Inside an engine
5. The instruction set
6. The protocol programs
7. The host interface and host library
8. Pins and the pin plan
9. The single source of truth and the generators
10. The assembler and disassembler
11. The reference model
12. The hardware description (RTL)
13. Verification: lockstep
14. Verification: device stand-ins
15. Verification: formal proofs
16. Verification: functional coverage
17. Verification: mutation testing
18. Hardening: from code to layout
19. Hardening results so far
20. Project structure, file by file
21. Setup and installation
22. Running, building and changing things
23. Configuration
24. Decisions and why
25. Known issues and limitations
26. Troubleshooting
27. Credentials and secrets
28. Glossary

---

## 1. Purpose and goals

pioasic is an entry for the Jane Street protocol emulator ASIC competition, announced on 10 September 2026 with a deadline of 18 January 2027. The competition asks for a chip, made through Tiny Tapeout on the IHP 130 nm CMOS5L process, that can be **reprogrammed after fabrication** to speak communication protocols it was not specifically designed for. Jane Street plans to pay to fabricate around four of the most novel entries.

The goals set at the start of the project were:

- Support the three required protocols (UART, SPI, I2C) and aim for the stretch goals (low-speed USB, 10 Mbit Ethernet).
- Make flexibility the core of the design, since it is the main judging criterion.
- Win on verification: reuse the style of the author's earlier RISC-V core (lockstep against a model, formal proofs, mutation testing) and document it thoroughly, because the write-up is weighted heavily.
- Never claim a result that a `make` target cannot reproduce, and label simulation, FPGA and silicon claims separately.
- Record every design decision with the alternative rejected (`docs/decisions.md`).

The project was built in phases: rules (Phase 0), architecture (1), golden model and toolchain (2), RTL (3), verification (4), hardening (5), demonstration (6) and write-up (7). Phase 6 was changed because no FPGA board was available (decision D0.4): demonstrations are simulated against independent device models.

> **In simple words**
> A bank wanted people to design a tiny computer chip that can learn to "talk" to other electronic parts in many different ways, even ways nobody planned for when the chip was made. This project is one such design. The plan was to make it flexible, to prove carefully that it works, and to write everything down honestly. All the technical details are in the section above.

## 2. The competition and its rules

Every rule, with its source and the date it was checked, is in `docs/rules.md`. The ones that shape the design:

| Rule | Value | Effect on the design |
|---|---|---|
| Area | 8x4 tiles: 1724.16 × 710.64 µm = 1.225 mm² | Everything must fit; it turned out wiring, not cells, is the limit |
| Pins | 8 inputs, 8 outputs, 8 bidirectional, clock, reset | 3 inputs and 2 outputs go to the host; the rest are protocol pins |
| I/O | 3.3 V on the demo board, no analog pads | Pull-ups, level shifters and transceivers live on add-on boards |
| Clock | From the demo board's RP2350; no fixed target | The chip runs at 36 MHz (section 19) |
| Pad delay | About 10 ns round trip (an estimate; no silicon yet) | Host SPI is sampled by the chip clock |
| State | Lost when the design is deselected | The host must reload programs every time |
| Flow | Must use the Tiny Tapeout flow; a passing GDS and precheck are required | Hardening on GitHub Actions |
| Judging | No fixed weighting; flexibility first, then protocols shown, unique features, design and verification; the write-up counts heavily | Shapes the documentation as much as the design |
| AI | Allowed; must be described | `docs/ai-usage.md` |

Facts that were corrected during Phase 0: the repo only needs to be public at submission; "1,000 cells per tile" is Jane Street's rough guess, not a specification; the usable area is 1.225 mm², not the 1.0 mm² usually quoted; the 10 ns pad estimate is not measured.

> **In simple words**
> The contest sets hard limits, like a baking competition that fixes the size of the tin. The chip must fit in a space smaller than a grain of rice, has only a couple of dozen connection points, and loses its memory when switched off. The design had to work inside all of those limits. All the technical details are in the section above.

## 3. Architecture: why programmable engines

Three approaches were compared in `docs/architecture.md`, with areas measured by synthesising probe designs:

| Approach | Area for a useful version | Verdict |
|---|---|---|
| PIO-style engines (timed state machines) | 472,500 µm² for four engines (pre-layout) | **Chosen** |
| A small CPU in the style of TI's PRU | About 336,000 µm² just for 256 instructions of program memory in flip-flops; one protocol at a time | Rejected: memory too expensive without SRAM |
| A tiny eFPGA (reprogrammable logic) | About 120 four-input logic elements in the whole budget | Rejected: less than one UART |

The engines are in the style of the RP2040's PIO block, which the competition names as inspiration. The distinguishing choice is **what the engines do not contain**. A protocol, seen from the wire, needs only a few abilities: shift bits at exact times, wait for a pin with a timeout, count runs of equal bits, compute a CRC, and do a little arithmetic. Each engine has those as general tools instead of protocol-specific blocks. Several helper blocks from the author's original proposal were rejected for this reason: an edge detector with clock recovery and an NRZI decoder were replaced by one instruction, `waitt` (decision D1.3).

Before the instruction set was frozen, all eight protocol programs were written by hand against it. That changed the design six times; the biggest change was making open-drain a pin setting, which removed the awkward tricks I2C otherwise needs.

> **In simple words**
> Three ways to build the chip were compared, like choosing between a few small specialised robots, one general-purpose robot, or a box of loose parts. The small robots won: they are cheap, can work at the same time, and are precise. Instead of giving each robot a special tool for each job, each got a few general tools, and the jobs are done by combining them. All the technical details are in the section above.

## 4. Inside an engine

| Part | Size | Purpose |
|---|---|---|
| Program counter | 6 bits | Next instruction; wraps between `wrap_bot` and `wrap_top`, so loops need no jump |
| X, Y | 32 bits each | Scratch registers, usually counters |
| ISR (input shift register) | 32 bits + count | Collects bits from pins; can push to the RX FIFO automatically at a threshold |
| OSR (output shift register) | 32 bits + count | Holds bits for pins; can refill from the TX FIFO automatically |
| TX and RX FIFOs | 4 × 32 bits each | Queues between the engine and the host |
| Clock divider | 16-bit integer, 8-bit fraction | Sets the engine's tick rate; the fraction gives exact odd baud rates on average |
| Timer | 16 bits | Counts down once per tick; `waitt` and `jmp tz` test it |
| CRC register | 32 bits | Shifted once per `in` or `out`; programmable polynomial; optional all-ones start |
| Run counter | 3 bits | Counts ones, or equal bits, in a row; `jmp run` tests it |
| Delay counter | 4 bits | Extra ticks after an instruction |
| Fault and sticky bits | | Illegal instruction, dropped host instruction, FIFO overflows |

Each engine has its own configuration registers: `CLKDIV` (divider, run counter mode, CRC start value), `PINS` (which pins `in`, `out`, `set` and side-set use), `CTRL` (shift directions, auto push and pull thresholds, jump pin, wrap range) and `POLY` (CRC polynomial). Their exact layout is in `docs/isa.md`.

Everything happens on **ticks**. On each tick, either the delay counter counts down, or one instruction runs. An instruction that cannot complete (a `wait` that is not satisfied, a `push` to a full FIFO) **stalls**: it changes nothing and runs again on the next tick. Side-set pins are still driven during a stall.

> **In simple words**
> Each engine is a tiny worker with a short to-do list, a couple of notepads, two in-trays and out-trays for talking to the boss, a metronome that sets its pace, a kitchen timer, a checksum calculator, and a tally counter. It does one thing per beat of its metronome, and if it is waiting for something it simply waits without doing anything else. All the technical details are in the section above.

## 5. The instruction set

Instructions are 16 bits: `[15:12]` opcode, `[11:8]` side-set and delay, `[7:0]` operand. The full reference with every bit pattern is `docs/isa.md`, generated from `spec/isa.toml`.

| Instruction | What it does |
|---|---|
| `jmp [cond,] label` | Jump if a condition holds: always, `!x`, `x--`, `!y`, `y--`, `x!=y`, `pin`, `!pin`, `!osre`, `tz`, `!tz`, `run`, `txne` |
| `wait 0|1 pin|gpio|flag n` | Stall until the pin or flag has the value |
| `wait change pin n` | Stall until the pin differs from its value at the start |
| `waitt …` | The same, but also finishes when the timer reaches zero |
| `in src, n` | Shift n bits into ISR from pins, x, y, zeros, ones, crc, timer or osr |
| `out dst, n` | Shift n bits out of OSR to pins, pin directions, x, y, nowhere, pc, isr or timer |
| `push`, `pull` | Move ISR to the RX FIFO or the TX FIFO to OSR; optional `iffull`/`ifempty`, `block`/`noblock` |
| `mov dst, [~|::]src` | Copy, optionally inverted or bit-reversed |
| `set dst, value` | Load a 5-bit constant into pins, x, y or pin directions, or toggle pins |
| `timer value` | Load the timer |
| `flag set|clr|tgl n` | Change a shared flag |
| `alu op dst, src` | add, sub, and, or, xor, shl, shr, parity |
| `crc off|in|out [, init]` | Choose which shifts feed the CRC and run counter |
| `run clr` | Clear the run counter |

The side-set/delay field is split by configuration: the top `side_cnt` bits drive side-set pins, the rest are delay ticks. Any 16-bit word that matches no pattern is **illegal**: the engine stops and sets its fault bit. 36,976 of the 65,536 possible words are legal.

> **In simple words**
> The instructions are the words the engines understand, such as "wait until this wire goes high", "send the next bit", "jump back to the start". Each is exactly 16 on/off switches long. If an engine ever reads gibberish, it stops safely and raises a flag instead of doing something unpredictable. All the technical details are in the section above.

## 6. The protocol programs

Ten programs are in `docs/programs/`. The last two were written after the hardware was tagged `rtl-freeze`, with no change to `src/` since (`git diff rtl-freeze -- src` is empty). That is the direct answer to the competition's question: the chip learned protocols it was not designed for. Each file starts with a comment block that explains its configuration. All run on the model against device stand-ins, and the RTL matches the model on all of them.

| Program | Instructions | What it does |
|---|---|---|
| `uart_tx.pasm` | 6 | 8N1 transmit; 8 ticks per bit |
| `uart_rx.pasm` | 9 | 8N1 receive, samples mid-bit, sets a flag on a framing error |
| `spi.pasm` | 2 + 3 | Controller: one program for CPHA 0, one for CPHA 1; CPOL by pin inversion |
| `i2c.pasm` | 19 | Controller with START, STOP, repeated START, ACK/NACK, clock stretching on every bit |
| `ws2812.pasm` | 4 | LED strip waveform, 10 ticks per bit |
| `ps2_rx.pasm` | 15 | Keyboard or mouse receive with parity check and a 2 ms watchdog |
| `jtag.pasm` | 6 | TAP driver: the host sends TMS and TDI for each clock, so any TAP path works |
| `usb_ls_rx.pasm` | 28 | Low-speed USB receive: clock recovery, NRZI decoding, bit unstuffing, CRC16, end of packet |
| `usb_ls_tx.pasm` | 50 | Low-speed USB transmit: NRZI, bit stuffing, CRC16, end of packet. **Written after the RTL freeze** |
| `can_rx.pasm` | 53 | CAN receive: bit timing, unstuffing, stuff errors, DLC, CRC-15. **Written after the RTL freeze** |

**How the USB receiver works.** USB sends no clock. A 0 bit is a change of the line; a 1 bit is no change for one bit time; after six 1s the sender inserts a 0. The program uses `waitt change`: wait for the line to change, or for the timer to expire. A change is a 0 bit, and re-arms the timer from that edge, which is clock recovery. A timeout is a 1 bit. The run counter spots six 1s so the next 0 can be dropped. The CRC register checks the packet. Timer constants are derived from one value, `BIT`, the number of clocks per bit (24 at 36 MHz), so the program can be retuned for another clock by changing one line.

> **In simple words**
> Each program is a short recipe for one way of talking. Two recipes, CAN and USB sending, were written after the chip's design was frozen, which shows it can learn new languages without being rebuilt. The cleverest is the USB receiver: USB doesn't send a beat to keep time, so the engine keeps time by itself and resets its timer every time the signal changes, the way you might keep pace by listening for footsteps. All the technical details are in the section above.

## 7. The host interface and host library

The host talks to the chip over SPI mode 0, MSB first, one command per chip-select frame. The first byte is `code << 4 | low nibble`. While that byte is clocked in, the chip returns `0x50`, which lets the host check the connection.

| Command | Effect |
|---|---|
| `WRITE_MEM` | Address, then 2 bytes per instruction |
| `WRITE_CFG` | Register and engine, then 4 bytes |
| `WRITE_GLB` | Global register (open-drain, inversion, interrupt enables), then 4 bytes |
| `TX_PUSH`, `RX_POP` | 4 bytes per FIFO word |
| `EXEC` | Run one instruction now; dropped (and flagged) if it would stall |
| `STATUS`, `GSTATUS` | Read engine or chip status |
| `CTRL` | Engines to reset, engines that run |
| `FLAGS` | Flags to clear, flags to set |

The interface is sampled by the chip clock. Writes work with SCK up to clk/4 (proved formally, section 15); reads need clk/6 or slower because the reply bit takes 4 clocks to reach the pad. Use clk/8: 4.5 MHz at 36 MHz.

**Host library** (`host/pioasic_host.py`) runs on MicroPython and CPython. It needs one function, `xfer(tx_bytes, nread)`, which `machine_spi_xfer()` builds from a MicroPython SPI object. Methods: `reset`, `run`, `load` (relocates jump targets automatically), `start`, `cfg`, `glb`, `exec`, `push`, `pop`, `read`, `status`, `gstatus`, `flags`. All command codes, register layouts and assembled example programs come from `host/pioasic_tables.py`, which `make gen` generates. `host/demo_uart.py` is a demo-board example; it is **untested on hardware**, and its pin numbers must be checked against the demo board's pin map.

> **In simple words**
> The host is the boss, a small computer on the demo board. It talks to the chip over four wires, giving short commands like "store this recipe", "start worker 2" or "give me what you received". A small helper library turns those commands into simple function calls, so using the chip takes a few lines of code. All the technical details are in the section above.

## 8. Pins and the pin plan

| Chip pin | Use |
|---|---|
| `ui_in[0]`, `ui_in[1]`, `ui_in[2]` | Host SCK, MOSI, CS (active low) |
| `uo_out[0]`, `uo_out[1]` | Host MISO, interrupt |
| `uio[7:0]` | Protocol pins P0–P7: bidirectional, each can be open-drain and inverted |
| `ui_in[7:3]`, `uo_out[7:2]` | Protocol pins P8–P15: inputs from `ui_in`, outputs on `uo_out` |

This follows Tiny Tapeout's recommended Pmod pinouts: UART on `ui_in[3]` (RX) and `uo_out[4]` (TX) reaches the demo board's USB bridge, and SPI, I2C and UART Pmods fit either row of `uio`. Engines address pins relative to a base that wraps around, so the same program runs on either Pmod row.

Inputs pass through two flip-flops before engines see them; outputs are registered at the pads. Engine 0's pin writes are applied first and the highest engine's last, so the highest engine wins a conflict.

> **In simple words**
> The chip has a few dozen tiny metal contacts. A handful are reserved for the boss to talk to the chip; the rest are free for the engines to use however a program says. The layout matches the plug-in boards Tiny Tapeout already sells, so common gadgets plug straight in. All the technical details are in the section above.

## 9. The single source of truth and the generators

`spec/isa.toml` defines everything that has an encoding: every instruction's bit pattern and fields, every operand value, every configuration and status register with reset values, every host command, and the number of engines. Nothing else in the project types an encoding by hand.

| Consumer | How it uses the spec |
|---|---|
| Assembler and disassembler (`tools/pioasic/asm.py`) | Reads it directly |
| Reference model (`tools/pioasic/model.py`) | Reads it directly through `tools/pioasic/spec.py` |
| SystemVerilog constants (`src/pio_isa_pkg.sv`) | Generated by `tools/gen.py` |
| Instruction decoder (`src/pio_decode.sv`) | Generated by `tools/gen.py` |
| Instruction set reference (`docs/isa.md`) | Generated by `tools/gen.py` |
| Host library tables (`host/pioasic_tables.py`) | Generated by `tools/gen.py`, including the assembled example programs |

`make test` fails if any generated file is out of date (`tools/gen.py --check`). `SPEC.check()` fails if two instruction patterns overlap.

> **In simple words**
> There is one master rulebook. Everything else (the translator, the simulator, part of the chip itself, the manual and the boss's helper library) is either read straight from it or printed from it automatically. That way the pieces can never disagree about what an instruction means. All the technical details are in the section above.

## 10. The assembler and disassembler

`tools/pioasic/asm.py` turns `.pasm` text into 16-bit words.

- **Labels** (`loop:`), **expressions** (`BIT * 3 / 2 - 16`, with `+ - * / % << >> & | ^ ~` and parentheses) and **constants** (`.define NAME value`)
- **Several programs per file** (`.program name`), placed one after another in memory
- **Directives:** `.side_set n`, `.wrap_target`, `.wrap`, `.engine n`
- **Errors** name the file, the line and the problem, for example `t.pasm:1: unknown name 'nowhere'`
- **Disassembler:** `disassemble(word, side_set)` gives canonical text; illegal words come back as `.word 0x....  ; illegal`

Run it on a file:

```bash
cd tools && ../.venv/bin/python -m pioasic.asm ../docs/programs/uart_tx.pasm
```

The output lists each address, its hex word and its disassembly. Property tests check that disassembling then assembling gives back every legal word, at every side-set width.

> **In simple words**
> The assembler is a translator: people write recipes in short readable words, and it turns them into the on/off patterns the chip understands. The disassembler translates back. Both are tested on every possible pattern. All the technical details are in the section above.

## 11. The reference model

`tools/pioasic/model.py` is a Python program that behaves exactly like the whole chip, one clock edge at a time. `Chip.step(ui_in, uio_in)` is one rising clock edge; `Chip.outputs()` gives the pads between edges. Everything in a step reads the state from before the edge and commits together, as hardware does.

It covers the engines, the shared memory, the pin logic, the flags, the input synchronisers, the pad registers and the host SPI interface bit by bit. It is the **definition of correct behaviour**: when the RTL and the model disagree, the RTL is wrong unless a deliberate decision says otherwise.

`tools/pioasic/bench.py` wraps the model with a bit-banged SPI host, pin wiring and trace recording. `tools/pioasic/coverage.py` counts coverage goals while it runs.

> **In simple words**
> Before building the chip, a perfect imitation of it was written as an ordinary computer program. It is the "answer key": the real chip design is checked against it, beat by beat. All the technical details are in the section above.

## 12. The hardware description (RTL)

The chip is written in SystemVerilog in `src/`, one module per file:

| File | Module | Contents |
|---|---|---|
| `pio_engine.sv` | `pio_engine` | One engine: configuration, divider, datapath, all instructions, FIFOs, formal properties |
| `pio_fifo.sv` | `pio_fifo` | 4-deep FIFO with a formal reference model |
| `pio_host_spi.sv` | `pio_host_spi` | Host SPI target |
| `tt_um_anirudh12032008_pioasic.sv` | top | Reset synchroniser, memory, engines, pin and flag merging, pads |
| `pio_decode.sv` | `pio_decode` | Generated decoder |
| `pio_isa_pkg.sv` | `pio_isa_pkg` | Generated constants, including `NENG` |

Rules followed: a conservative SystemVerilog subset accepted by Yosys, Verilator and Icarus (decision D3.4); no latches; every flop that needs a known state is reset; outputs registered at the pads; asynchronous reset with a two-flop release synchroniser (D3.3); lint-clean with `verilator -Wall` at every engine count. The instruction memory resets to an illegal word, so an engine that runs off its program faults (D3.6).

The engine count is the `engines` value in the spec. Empty host slots read as zero and ignore writes, so the host library works unchanged at any count.

> **In simple words**
> This is the actual chip, written as text that describes wires and memory cells rather than steps to follow. Special tools turn this text into the physical chip later. It is written carefully so every tool reads it the same way. All the technical details are in the section above.

## 13. Verification: lockstep

The RTL and the model are given the same inputs and compared **at every clock**: the three pad buses, the shared flags, the pin registers and every register of every engine (program counter, X, Y, ISR, OSR, timer, CRC, counters, FIFO levels, fault bits, run counter, wait state, divider).

There are two forms. `test/test.py` runs in cocotb on Icarus; Tiny Tapeout's CI runs it, and at gate level it compares pads only. `test/replay.cpp` with Verilator compares pads and a checksum of all state, about a thousand times faster. Scenarios are recorded on the model by `tools/mktraces.py` and replayed into the RTL. Replay is valid because the recorded inputs only stay valid while outputs match, and outputs are checked at every clock.

| Scenario set | Clocks | Result |
|---|---|---|
| Directed: programs, devices, corner cases | about 0.9 million | all equal |
| Random programs, locally (3,200) | about 67 million | all equal |
| Random programs on GitHub Actions (100,000, all distinct seeds; `results/campaign.md`) | 2,090,684,788 | all equal |

A random scenario is 64 random instructions (97 % legal), random configuration, random pin activity and 40 random host actions, including rewriting memory and configuration while engines run, at host speeds from clk/4 to clk/8.

> **In simple words**
> The chip design and the answer key are run side by side and compared after every single tick, tens of millions of times, with random programs as well as real ones. Not one difference was found. It is like checking a student's working line by line against the teacher's, rather than only the final answer. All the technical details are in the section above.

## 14. Verification: device stand-ins

`tests/devices.py` contains small simulators of real devices. They work on pin levels only and import nothing from the model, assembler or spec, so they catch mistakes that the model and RTL might share.

| Device | Checks |
|---|---|
| UART monitor | Framing at 115200 baud with the real divider |
| SPI flash | JEDEC ID read and memory read |
| I2C sensor | Address match, register pointer, repeated START, clock stretching, NACK on a wrong address, no SDA movement while SCL is high |
| WS2812 strip | Every pulse width against the datasheet windows |
| JTAG TAP | The 16-state controller; the engine reads IDCODE through it |

> **In simple words**
> Pretend gadgets (a fake memory chip, a fake sensor, a fake LED strip) were written that know only their own rules. If the chip could talk to them correctly, it would very likely talk to the real ones too. All the technical details are in the section above.

## 15. Verification: formal proofs

SymbiYosys proves properties for **every possible state**, not just states a test reaches, by k-induction. Run with `make formal`.

| Proof | What it shows |
|---|---|
| `formal/fifo.sby` | The FIFO equals a simple reference on every sequence of pushes, pops and clears |
| `formal/decode.sby` | Every 16-bit word is exactly one instruction or illegal |
| `formal/engine.sby` | A halted or faulted engine touches nothing; reset always works; an illegal instruction always faults and stays faulted; a halted engine's state does not move; the engine never overflows or underflows a FIFO |
| `formal/host.sby` | From any state of the host interface, a halt-and-reset command takes effect exactly 68 clocks after the host starts it |

The engine proof was checked for vacuity by breaking the design on purpose and seeing it fail.

> **In simple words**
> Testing tries many examples. A proof is a mathematical argument that covers all cases at once. Four important promises were proved this way, for example that the boss can always stop any worker within a fixed short time, whatever is happening. All the technical details are in the section above.

## 16. Verification: functional coverage

`tools/pioasic/coverage.py` lists 201 situations that ought to happen during testing, such as every jump condition both taken and not taken, every shift source and destination with counts of 1, 2–31 and 32, a FIFO pushed and popped in the same clock, two engines writing one pin, one engine's wait ending on a flag another set, and every kind of host access while the target engine runs. `make coverage` reports them.

Directed tests alone hit 45 %; random programs 99 %; together **201 of 201**. The first measurement was 86 %, which showed exactly which tests were missing.

> **In simple words**
> Coverage is a checklist of tricky situations. It makes sure the tests actually visited every corner, the way a building inspector checks every room rather than only the hallway. All 201 boxes are ticked. All the technical details are in the section above.

## 17. Verification: mutation testing

`tools/mutate.py` deliberately breaks the RTL in one small way at a time (swaps `&&` and `||`, `+` and `-`, flips a constant), rebuilds, and checks whether each technique notices. Results from 120 mutants are in `results/mutation.md`:

| Technique | Caught |
|---|---|
| Verilator lint | 0 % |
| Directed scenarios | 72 % |
| Random programs | 93 % |
| Formal proofs | 22 %, including 2 nothing else caught |
| All together | 96 % |

Of the five survivors, one was a real gap (the run counter was not compared and had no saturation test), now closed; one differed only in a never-read reset value and is now caught; three cannot change behaviour. So every behaviour-changing mutant is caught.

> **In simple words**
> To test the tests, small mistakes were planted in the chip on purpose to see if anything noticed. Almost all were caught, and the few that weren't were either harmless or exposed a gap that was then fixed. All the technical details are in the section above.

## 18. Hardening: from code to layout

Hardening turns the RTL into a physical layout (a GDS file). Tiny Tapeout's flow runs on GitHub Actions on every push (`.github/workflows/gds.yaml`): synthesis into about 36,000 standard cells, floorplan, placement, clock-tree synthesis, timing repair, global and detailed routing, then **precheck** (design rules, layers, pins, boundary, netlist syntax) and a **gate-level test** that reruns `test/test.py` on the netlist.

Settings are in `src/config.json`. The important ones are the clock constraint (25 ns), placement density (65 %), the excluded I/O pad cells, and the synthesis script `src/pioasic_synth.abc`. Tiny Tapeout's tool merges this file with its own keys (die area, pin template, power pins).

Precheck does not check timing; closing timing is the designer's job.

> **In simple words**
> Hardening is the step that turns the written design into an actual drawing of the chip: where every one of tens of thousands of tiny switches sits and how the wires run between them. A computer does it automatically, then a checker makes sure the drawing follows the factory's rules. All the technical details are in the section above.

## 19. Hardening results so far

Every run is in `results/README.md`. What they showed:

1. **Pad cells used as buffers.** The first run failed in placement at 81 % use: synthesis had used 22 I/O pad cells (14,400 µm² each) as buffers and added 34,000 others. Fixed by excluding pad cells and using a short synthesis script (D5.1). Synthesis area dropped from 1,207,000 to about 494,000 µm².
2. **60 MHz is too fast.** The worst path was 10.8 ns late. 40 MHz closes. The chip is specified to run at **36 MHz**, which gives 10 % margin, an exact 24 clocks per USB bit, and an exact UART divider (D5.2). 10 Mbit Ethernet is no longer possible.
3. **Four engines do not route.** Only Metal2, Metal3 and Metal4 carry signals, and Metal3 is the only horizontal one. Four engines need about 5.4 m of wire and fill Metal3 to 92–97 %; detailed routing never got below about 56,000 violations (D5.3). Three engines reach 66 % and two reach 46 %; the two-engine version came within 9 violations before a time cap. The earlier area budget counted cells and assumed wiring would follow, which was wrong on this process.

The final engine count is whichever version routes cleanly and passes precheck; see the status in `ONE_PAGE_SUMMARY.md`.

> **In simple words**
> The first attempts to draw the chip failed for clear reasons. A tool quirk wasted space (fixed). The chip was asked to run too fast (slowed down a little). And with four workers, there simply wasn't room for all the wires, like a town with only one east-west road. A smaller version with fewer workers fits. All the technical details are in the section above.

## 20. Project structure, file by file

```
pioasic/
├── spec/isa.toml              The single source of truth
├── src/                       RTL and flow settings (section 12, 18)
├── tools/
│   ├── pioasic/spec.py          Loads the spec
│   ├── pioasic/asm.py           Assembler, disassembler
│   ├── pioasic/model.py         Reference model
│   ├── pioasic/bench.py         Test bench around the model
│   ├── pioasic/coverage.py      Coverage goals and counting
│   ├── gen.py                   Generators
│   ├── mktraces.py              Records model runs as traces
│   ├── campaign.py              Random-program campaign
│   ├── mutate.py                Mutation testing
│   └── cov.py                   Coverage report
├── docs/
│   ├── programs/                The protocol programs
│   ├── isa.md                   Generated ISA reference
│   ├── architecture.md          Phase 1 study
│   ├── verification.md          Verification write-up and bug log
│   ├── decisions.md             Decision log
│   ├── rules.md                 Rules with sources
│   ├── ai-usage.md              AI usage statement
│   ├── DEFENSE.md               Fifty questions
│   └── info.md                  Tiny Tapeout datasheet text
├── tests/
│   ├── test_programs.py         Every program on the model
│   ├── test_devices.py          Programs against device stand-ins
│   ├── test_corner.py           Corner cases
│   ├── test_host.py             Host library on the model
│   ├── test_props.py            Hypothesis property tests
│   ├── test_rtl_decode.py       Generated decoder against the Python decoder, all 65,536 words
│   ├── devices.py               Device stand-ins
│   └── random_scenarios.py      Random scenario generator
├── test/
│   ├── test.py                  cocotb lockstep (Tiny Tapeout CI and gate level)
│   ├── tb.v                     Testbench wrapper
│   ├── Makefile                 cocotb build (template)
│   ├── vtop.sv, replay.cpp      Verilator replay harness
│   └── requirements.txt         CI test dependencies
├── formal/                    Four .sby scripts and two property modules
├── host/                      pioasic_host.py, pioasic_tables.py (generated), demo_uart.py
├── study/                     Phase 1 area probes (probe.v, area.sh, area.txt)
├── results/                   README.md (hardening runs), mutation.md/json, random.log
├── handover/                  These documents and the launch kit
├── archive/                   Superseded files
├── .github/workflows/         gds, test, docs, fpga (off), nightly (manual)
├── info.yaml, Makefile, requirements.txt, CHANGELOG.md, LICENSE, README.md
```

Ignored and not in git: `.venv/` (Python environment), `build/` (traces and the replay harness), `pdk/` (downloaded cell library, from `make pdk`), simulation outputs in `test/`.

> **In simple words**
> The project is organised like a tidy workshop: one drawer for the design itself, one for the tools, one for the tests, one for the manuals, and one for old papers kept just in case. All the technical details are in the section above.

## 21. Setup and installation

Prerequisites: macOS or Linux; Python 3.11 or newer; Verilator 5; Yosys; Icarus Verilog. For `make formal` also SymbiYosys and Bitwuzla. For `make area` and `make rtl-area`, `make pdk` downloads the cell library (about 2 MB) automatically.

macOS:

```bash
brew install verilator yosys icarus-verilog sby bitwuzla
```

Ubuntu:

```bash
sudo apt-get install -y verilator yosys iverilog zlib1g-dev
```

Then:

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

Expected: all tests pass in about 5 minutes. Hardening needs no local install.

> **In simple words**
> Setting up means installing a handful of free tools, downloading the project, and running one command that checks everything works. It takes a few minutes on a normal laptop. All the technical details are in the section above.

## 22. Running, building and changing things

| Command | What it does |
|---|---|
| `make test` | Generated files current; assembler, model, programs, devices, host, properties |
| `make lint` | Verilator `-Wall` |
| `make replay` | RTL against the model, directed plus 50 random (`FIRST=` and `N=` to change) |
| `make lockstep` | The same in cocotb |
| `make campaign FIRST=a N=b` | Random programs in chunks of 100; appends to `results/random.log`; keeps any mismatching trace |
| `make coverage` | Coverage table |
| `make formal` | Four proofs |
| `make mutation` | Mutation testing; needs `make replay` first; writes `results/mutation.md` |
| `make rtl-area`, `make area` | Pre-layout area of the RTL, or of the Phase 1 probes |
| `make gen` | Regenerate from the spec |
| `make asm` | Assemble every example |

**Add a protocol:** write `docs/programs/name.pasm`; `make asm`; add a test in `tests/test_programs.py` using `setup()`; `make gen` to add it to the host library; `make test`; `make replay`.

**Change the instruction set:** edit `spec/isa.toml`; `make gen`; update `tools/pioasic/model.py` and `src/pio_engine.sv` for behaviour; `make test`; `make replay`; `make formal`.

**Change the engine count:** edit `engines` in `spec/isa.toml`; `make gen`; `make test`; `make replay`; push to harden.

**Harden:** push to `main`, or to a branch to experiment. The `gds` workflow runs automatically. Add `[skip ci]` to a commit message to avoid starting a run.

> **In simple words**
> Each common job has a one-word command: check everything, compare the design with the answer key, run the proofs, and so on. Adding a new way of talking is mostly writing one new recipe file and one test. All the technical details are in the section above.

## 23. Configuration

There are no environment variables and no secrets. The configuration that matters:

| Setting | File | Current value | Effect |
|---|---|---|---|
| `engines` | `spec/isa.toml` | see `ONE_PAGE_SUMMARY.md` | Engines built |
| `CLOCK_PERIOD` | `src/config.json` | 25 ns | Timing constraint for hardening |
| `PL_TARGET_DENSITY_PCT` | `src/config.json` | 65 | Placement density |
| `SYNTH_ABC_STRATEGY_SCRIPT` | `src/config.json` | `pioasic_synth.abc` | Synthesis script |
| `EXTRA_EXCLUDED_CELLS` | `src/config.json` | the 15 IOPad cells | Keeps pad cells out of synthesis |
| `tiles` | `info.yaml` | 8x4 | Area |
| `clock_hz` | `info.yaml` | 36000000 | Operating clock on the datasheet |
| `BIT` | `docs/programs/usb_ls_rx.pasm` | 24 | Clocks per USB bit |

> **In simple words**
> A few settings control the important trade-offs: how many workers the chip has, how fast it runs, and how tightly the parts are packed. Each lives in one obvious file. There are no passwords anywhere. All the technical details are in the section above.

## 24. Decisions and why

The full log is `docs/decisions.md`. The most important:

| Decision | Chosen | Rejected |
|---|---|---|
| D1.1 Architecture | Programmable engines | A small CPU; an eFPGA |
| D1.2 Instruction memory | 64 × 16 in flip-flops, shared | 128 words (too big); SRAM (unproven on this process) |
| D1.3 Helpers | General tools (`waitt`, run counter, CRC) | Dedicated clock recovery, NRZI codec, shared CRC unit |
| D1.5 Executing data | Not allowed; the host can inject one instruction | PIO's `exec` destinations |
| D0.4 Demonstration | Simulated devices | An FPGA board (none available) |
| D4.1 Lockstep | Record on the model, replay into the RTL | Stepping both inside cocotb |
| D5.1 Synthesis | Pad cells excluded, short ABC script | The flow's default (doubled the area) |
| D5.2 Clock | 36 MHz operating, 40 MHz constraint | 60 MHz (does not close) |
| D5.3 Engines | Fewer engines, chosen by which routes | Four (does not route) |

> **In simple words**
> Every important choice is written down with the option that was turned down and why, so someone later can understand the reasoning rather than guess. All the technical details are in the section above.

## 25. Known issues and limitations

- **No layout has passed precheck** at the time of writing. This is required for submission.
- **Fewer engines** than designed: the final count depends on routing, and fewer engines means fewer protocols at the same time.
- **36 MHz clock**, not 60: 10 Mbit Ethernet is not possible.
- **Host SPI reads** need SCK at most clk/6. Writes work up to clk/4.
- **TX pin low from reset** until a program sets it high, which a UART receiver sees as a break. Set the idle level before enabling the receiver.
- **Ethernet, SWD and CAN transmit** are not written. USB transmit and receive together are 78 instructions, so a USB device reloads between them.
- **Nothing has run on hardware.** The MicroPython demo's pin numbers are unchecked.
- **Shared authorship:** most tests and the model came from the same author as the RTL; device stand-ins reduce this risk.
- **Gate-level runs** skip the random scenarios and alignment sweeps to save time (D4.4).

> **In simple words**
> The design works in simulation but has not yet been turned into a drawing that passes the factory's checks. It also runs a little slower and with fewer workers than first planned, and it has never been tried on a real chip. All the technical details are in the section above.

## 26. Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `make test` says generated files are stale | The spec changed without regenerating | `make gen` |
| `make replay` reports a mismatch | RTL and model disagree | Rerun only that trace: `build/replay/Vvtop build/traces/…/name.bin`; reproduce in the model with the matching test; fix whichever is wrong |
| `make replay` mismatch at clock 0 on old trace names | Stale traces (fixed: the tool now clears its folder) | Rerun `make replay` |
| `verilator` error about `pio_isa_pkg` | Files compiled in the wrong order | Use `make lint`, which takes the order from `src/files.txt` |
| `make formal` fails to start | `sby` or `bitwuzla` missing | Install them (section 21) |
| GitHub `gds` run fails in placement | Utilisation too high | Check synthesis area in the log; lower `PL_TARGET_DENSITY_PCT` or engines |
| `gds` run hits the 6-hour limit | Routing congestion | Reduce engines; see section 19 |
| `gh` commands fail with HTTP 403 | API rate limit (5,000 requests an hour) | Wait for the reset; poll less often |
| cocotb test fails only at gate level | A real netlist problem, or an X from an unreset flop | Run `make -B GATES=yes` in `test/` locally with the PDK, compare pads |

> **In simple words**
> Most problems have a known cause and a one-line fix, listed in the table above, like a car manual's "if this light comes on, do that". All the technical details are in the section above.

## 27. Credentials and secrets

There are none in this project: no API keys, passwords, tokens or `.env` files. GitHub access uses the owner's own `gh` login on their machine, which is not stored in the repository. No `.env.example` is needed.

> **In simple words**
> Nothing secret is stored in the project, so it is safe to share publicly. All the technical details are in the section above.

---

## 28. Glossary

| Term | Meaning in simple words |
|---|---|
| ABC | A tool inside the synthesis step that picks which basic cells to use |
| ALU | The part that does arithmetic, like a tiny calculator |
| ASIC | A chip made for a specific purpose, as opposed to a general processor |
| Assembler | A translator from readable instruction words to the chip's on/off patterns |
| Bit | One on/off value |
| Bit stuffing | Inserting an extra bit after a long run of equal bits so the receiver can keep time |
| Buffer | A cell that strengthens a signal so it can travel further or drive more things |
| cocotb | A tool for writing chip tests in Python |
| Congestion | Too many wires wanting the same space |
| Coverage | A checklist of situations the tests should reach |
| CPOL, CPHA | SPI settings for the clock's idle level and which edge carries data |
| CRC | A checksum sent with data so errors can be detected |
| Cycle-accurate | Matching the real chip tick for tick, not just in the end result |
| Demo board | Tiny Tapeout's circuit board that holds the chip and an RP2350 controller |
| Detailed routing | The final step that draws every wire exactly |
| DRC | Design rule check: whether the drawing follows the factory's rules |
| eFPGA | A small block of reprogrammable logic inside a chip |
| Engine | One of the chip's small programmable workers |
| FIFO | A queue: first in, first out |
| Flip-flop | A cell that stores one bit until the next clock tick |
| Formal proof | A mathematical check that covers every possible case |
| Gate-level simulation | Testing the actual cell-by-cell netlist, not the written description |
| GDS | The file that holds the chip's physical drawing |
| Global routing | A rough plan of where wires will go |
| Hardening | Turning the design into a physical layout |
| Host | The computer that controls the chip (the RP2350) |
| I2C | A two-wire protocol for sensors and small chips |
| IHP CMOS5L | The 130 nm manufacturing process this chip targets |
| Induction | A proof method: if it is true now, and staying true is guaranteed, it is always true |
| JTAG | A protocol for testing and programming chips |
| Lint | An automatic check for suspicious code |
| Lockstep | Running two versions side by side and comparing them at every step |
| Metal layer | A level of wiring on the chip; this process has three usable for signals |
| Model | A software imitation of the chip used as the answer key |
| Mutation testing | Planting small bugs on purpose to see if the tests notice |
| Netlist | The list of cells and how they connect |
| NRZI | An encoding where a change means 0 and no change means 1 |
| Open drain | A pin that only pulls low and lets a resistor pull high |
| PDK | The factory's kit of cell designs and rules |
| Pmod | A small plug-in board standard |
| Placement | Deciding where each cell sits |
| Precheck | Tiny Tapeout's checks that a layout is acceptable |
| Protocol | The agreed rules two devices use to talk over wires |
| PS/2 | The old keyboard and mouse protocol |
| Register | A small group of flip-flops holding a value |
| RTL | Register-transfer level: the written description of the chip's logic |
| Shift register | A register that moves bits in or out one end at a time |
| Side-set | Driving extra pins alongside an instruction's main action |
| SPI | A four-wire protocol for fast chip-to-chip transfer |
| Stall | An instruction waiting, doing nothing, until it can complete |
| Standard cell | A pre-designed building block such as a gate or flip-flop |
| Synthesis | Turning the written description into standard cells |
| SystemVerilog | The language the chip is written in |
| Tick | One step of an engine's own clock |
| Tile | Tiny Tapeout's unit of chip area |
| Timing closure | Making sure every signal arrives within one clock period |
| Tiny Tapeout | A project that puts many small designs on one shared chip |
| UART | A simple two-wire serial protocol |
| USB low speed | The slowest USB mode, 1.5 million bits per second |
| Utilisation | How much of the area the cells fill |
| Verilator | A tool that turns chip descriptions into fast simulators |
| WS2812 | A common addressable LED with a one-wire protocol |
| Yosys | The open-source synthesis tool |
