# Architecture study (Phase 1)

Status: proposal for your approval. Every area number is **pre-layout cell area from Yosys 0.71 and ABC against the CMOS5L typical liberty file**, reproduced by `make area`. They are not Tiny Tapeout flow results: they exclude the clock tree, hold buffers and routing effects. The probe RTL in `study/probe.v` is a structural sketch, not the real design.

## 1. What the die can hold

| Quantity | Value | Source |
|---|---|---|
| 8x4 boundary | 1724.16 × 710.64 µm = 1,225,000 µm² | precheck tile table |
| Placeable cell area at the template's 60 % target density | about 735,000 µm² | 0.60 × boundary, margins ignored |
| **Budget with 25 % margin** | **about 551,000 µm²** | 0.75 × 735,000 |
| One flip-flop with reset (`dfrbpq_1`) | 49.0 µm² | liberty |
| One 2-input NAND | 7.3 µm² | liberty |

So the whole chip is worth about 11,000 flip-flops if it held nothing else. That number shapes every choice below.

## 2. Three approaches compared

| | (a) PIO-style engines | (b) Tiny CPU, PRU style | (c) eFPGA or FSM fabric |
|---|---|---|---|
| What is programmable | Short timed programs, one per engine, cycle-exact | Ordinary software on one core | The logic itself |
| Area for a useful configuration | **472,000 µm² measured** for 4 engines + 64 instructions (section 5) | About 30,000 for a 16-bit core, but software protocols need about 256 instructions: 4 × 84,000 = **about 336,000** for program memory in flops. Estimate from the measured 64-word single-port memory. | About 4,500 µm² per LUT4 with its routing (60 configuration flops plus muxes), so **about 120 LUTs** in the whole budget. Estimate from cell areas. |
| Protocols at the same time | 4, each with exact timing | 1 comfortably. More need interrupts, which add timing jitter. | 1 simple one. A UART alone is 100 to 150 LUTs. |
| Fastest pin activity | 1 instruction per clock: 30 MHz toggle | 5 to 10 instructions per bit: 6 to 12 Mbit/s | Clock rate |
| New protocol after tapeout | New program, tens of instructions | New program, hundreds of instructions | New bitstream, if it fits |
| Toolchain a solo entrant must build | Assembler | Assembler (or a C compiler port) | Synthesis, place and route, bitstream generator |
| Weakness | Little arithmetic, so framing logic lives in the host | Timing depends on code path; memory dominates without SRAM | Too small at this area, and latch-free configuration is expensive |

**Recommendation: (a), with three things borrowed from (b)**: a small ALU, a timer and a CRC register in every engine. That keeps exact timing and concurrency, and removes PIO's known weakness that checksums, parity and timeouts must be done by the host.

**What would change my mind**
- *SRAM proven on CMOS5L before about 10 December.* A 256×16 SRAM macro is 28,100 µm², against 127,500 µm² for 64×16 in flops with four read ports. That is 18 times more instructions per unit area. It would make (b) viable, or give each engine a private 256-word memory. It would also need wider jump addresses, so it must be decided before the instruction set freezes.
- *First hardening run above 75 % utilisation, or routing congestion in four metals.* Then drop to 3 engines, which saves 81,000 µm².
- *Timing fails at 60 MHz in the slow corner.* Then run at 48 MHz. USB low speed is still an exact 32 clocks per bit, but 10 Mbit Ethernet is gone.

## 3. Your proposal, attacked

| Your proposal | Verdict | Why |
|---|---|---|
| Four engines, one shared instruction memory | **Kept, but it is the most expensive block** | Four engines fetching every clock need four read ports. 64 words cost 127,500 µm², of which only 53,000 is storage. That is 1.6 engines' worth of area. 128 words would cost 255,700 and does not fit. |
| 16-bit instructions | **Kept** | Flop memory could be any width, but 16 bits keeps the SRAM option open and fits everything below. |
| Two scratch registers, ISR and OSR with auto push and pull | **Kept** | Multi-bit shifts cost only 7,400 µm² per engine, so I kept shifts of 1 to 32 bits. |
| Fractional clock divider | **Kept** | UART at 115200, I2C and WS2812 all use the fraction. |
| Side-set and delay | **Kept, simplified** | One 4-bit field. Side-set is not optional per instruction, which costs UART TX two instructions and saves a bit in every instruction. |
| CRC and LFSR helper unit | **Changed: one per engine** | A shared unit needs ownership rules. One per engine costs 3,100 µm² each and every engine stays identical, which is far easier to verify. |
| Edge detector with oversampling bit-clock recovery | **Rejected as a block** | Replaced by one instruction, `waitt`: wait for a pin event or for the timer. The USB program shows it recovers the clock, and it also gives timeouts to every other protocol. |
| NRZI support | **Rejected as a block** | Receive: a transition is a 0 and a timeout is a 1, so no decoder is needed. Transmit: `set tgl` toggles pins, which also serves Manchester and differential pairs. |
| Bit-stuffing support | **Kept, generalised** | A run counter per engine (about 10 flops) with a mode for "ones" (USB, HDLC) or "equal bits" (CAN) and a programmable length. The program decides what to do when it fires. |
| Timer with compare | **Changed** | A 16-bit down-counter per engine that `waitt` and `jmp` can test, and that programs can read to measure pulse widths. |
| Shared flags | **Kept** | 8 flags. Any engine can set, clear or wait on them, and the host can route them to the interrupt pin. |
| SPI host interface on fixed pins + interrupt | **Kept** | Sampled by our own clock, so host SCK is at most 15 MHz. |
| `out exec` style tricks | **Rejected** | The host can inject one instruction into an engine through the host interface, which covers setup and debugging. Programs themselves never execute data. |

## 4. Instruction set v0

Each engine has: a 6-bit program counter with wrap bounds, scratch registers X and Y (32 bits), input and output shift registers ISR and OSR (32 bits, with bit counters), a timer T (16 bits, counts down to 0 once per tick), a CRC register (32 bits, programmable polynomial), a run counter, a 4-deep TX FIFO and a 4-deep RX FIFO. A **tick** is one output of the engine's 16.8 fractional clock divider. Every instruction takes one tick, plus its delay.

Instruction word: `[15:12] opcode | [11:8] side-set and delay | [7:0] operand`.

| Instruction | Meaning |
|---|---|
| `jmp [cond,] addr` | Conditions: always, `!x`, `x--`, `!y`, `y--`, `x!=y`, `pin`, `!pin`, `!osre`, `isrfull`, `tz` (timer is zero), `!tz`, `run` (run counter reached its length), `txne` (TX FIFO not empty), `flag`, `rxfull` |
| `wait 0|1 pin n` / `gpio n` / `flag n`, `wait change pin n` | Stall until the condition holds |
| `waitt ...` | The same, but also ends when the timer reaches 0. `jmp tz` then tells which happened. |
| `in src, n` | Shift n bits into ISR from: pins, x, y, null (zeros), ones, crc, t, osr |
| `out dst, n` | Shift n bits out of OSR to: pins, x, y, null, pindirs, pc, isr, t |
| `push` / `pull` | With `iffull`, `ifempty`, `block`, `noblock` |
| `mov dst, [~]src` | Between pins, x, y, t, crc, pc, isr, osr |
| `set dst, imm5` | dst: pins, x, y, pindirs, tgl (toggle pins) |
| `timer imm8` | Load the timer |
| `flag set|clr n` | Shared flags |
| `alu op dst, src` | add, sub, and, or, xor, shl, shr, par (parity) on x or y |
| `crc off|in|out [, init]`, `run clr` | Choose whether shifted-in or shifted-out bits feed the CRC and the run counter |
| any undefined opcode | Halts the engine and sets its fault bit for the host. There is no undefined behaviour. |

The CRC and run counter advance once per `in` or `out`, using the first bit shifted. Programs that use them shift one bit at a time, which every serial protocol with a CRC already does.

**Timing structure.** The instruction register is loaded one clock ahead: the address of the next instruction is computed from the current one (including whether a jump is taken) and the memory is read into a register. Jumps cost no extra cycle, and the long path "read memory, decode, shift, write" is split in two. Inputs pass through two flip-flops. Outputs are registered at the pads.

Phase 2 turns this table into the single machine-readable spec file. The exact bit encodings are fixed there, not here.

## 5. Area budget

| Block | Area (µm²) | Share of 551,000 budget | Basis |
|---|---|---|---|
| Instruction memory, 64 × 16, 4 read ports | 127,500 | 23 % | measured |
| Engine × 4 (81,100 each) | 324,300 | 59 % | measured |
| — of which FIFOs, 2 × 4 × 32 per engine | 20,800 each | | measured |
| — of which multi-bit shifting | 7,400 each | | measured (difference) |
| — of which ALU | 3,100 each | | measured (difference) |
| — of which CRC | 3,100 each | | measured (difference) |
| — of which registers, divider, config, decode, pin mapping | 46,700 each | | remainder |
| Host SPI, pin registers, flags, synchronisers | 20,700 | 4 % | measured (whole chip minus the blocks above) |
| **Total (whole chip synthesised flat)** | **472,500** | **86 %** | measured |
| Left inside the 25 % margin budget | about 79,000 | 14 % | |

The total is 64 % of the 735,000 µm² that 60 % density allows, so the pre-layout margin is 36 %. Clock tree, hold fixing and timing repair typically add 10 to 20 %, which would leave between 20 % and 29 %. **So the 25 % margin is likely but not proven until the first hardening run.** If that run comes out above 75 % of placeable area, the cuts are, in order: (1) 3 engines instead of 4 (measured whole chip: 376,500); (2) 48 instructions instead of 64, saving about 32,000. For comparison, the measured whole chip is 535,700 with 96 instructions and 599,400 with 128.

**Instruction memory decision: 64 words in flip-flops.** 32 words (63,900) cannot hold I2C and UART together with anything else. 96 words (191,100) and 128 words (255,700) push the total over the budget. SRAM is recorded as rejected for now in `decisions.md`, with the condition that would reopen it.

## 6. Pin plan

| Pin | Use |
|---|---|
| `ui_in[0]`, `ui_in[1]`, `ui_in[2]` | Host SPI: SCK, MOSI, CS (active low) |
| `uo_out[0]`, `uo_out[1]` | Host SPI MISO, interrupt to the host |
| `uio[7:0]` | Protocol pins P0–P7: bidirectional, each can be open-drain or inverted |
| `ui_in[7:3]` / `uo_out[7:2]` | Protocol pins P8–P15: inputs from `ui_in`, outputs to `uo_out` |

This matches the Tiny Tapeout recommendations: UART on `ui_in[3]` (RX) and `uo_out[4]` (TX) reaches the RP2350's USB bridge, and the SPI, I2C and UART Pmods sit on either row of `uio`. Engines address pins relative to a base that wraps around, so the same program runs on either Pmod row.

## 7. Expected speeds (design estimates, nothing measured)

| Protocol | Limit | What sets it |
|---|---|---|
| UART | 7.5 Mbaud | 8 ticks per bit |
| SPI controller, write | 15 MHz SCK | 4 ticks per bit |
| SPI controller, read | about 5 MHz with the standard program | 4 clocks of synchroniser and output register, plus pad delay, must fit in half an SCK period |
| I2C | 400 kHz as written, 1 MHz by divider | 9 ticks per bit |
| WS2812 | 800 kHz | fixed by the LED |
| JTAG | about 6 MHz TCK | same read path as SPI |
| USB low speed | 1.5 Mbit/s | exactly 40 clocks per bit at 60 MHz |

## 8. Stretch goals against the schedule

- **Low-speed USB receive: in.** The program (28 instructions) runs on the model and uses no USB-specific hardware. Transmit is a second program of similar size and is planned after the required three protocols pass lockstep.
- **10 Mbit Ethernet: cut to "transmit only, if time remains after 20 December".** 60 MHz gives exactly 3 clocks per Manchester half-bit, so transmit is one `out` per half-bit and is realistic. Receive needs clock recovery at 3 samples per half-bit plus external magnetics, and with no FPGA or hardware to test against, any claim would be simulation of our own model. It is not worth the risk to the 3 January freeze.
- **CAN, SWD:** not planned. The run counter's "equal bits" mode exists so that CAN can be the post-freeze protocol that proves flexibility.
