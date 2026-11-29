# Verification

This file grows with each phase. Every number comes from a make target, named beside it. Results are labelled **model** (Python model only), **RTL simulation** or **formal**. Nothing here is a gate-level, FPGA or silicon result yet.

## What exists after Phase 2

| Check | What it shows | Result |
|---|---|---|
| Spec patterns do not overlap | Every 16-bit word decodes to at most one instruction | pass |
| Round trip, exhaustive | All 36,976 legal words, at each of the 5 side-set widths: disassemble then assemble gives the same word | pass |
| Round trip, random programs (hypothesis) | Lists of up to 64 legal words | pass |
| Assembler on random text (hypothesis) | Garbage input gives a clear `AsmError`, never another exception | pass |
| Error messages | Six typical mistakes each name the file, the line and the problem | pass |
| Random programs on the model (hypothesis) | Any memory image (legal or not), any configuration, any pin activity: FIFO levels, registers and outputs stay in range | pass, 150 cases per run |
| Eight protocol programs | Each runs against a stand-in device and a waveform check (12 tests) | pass |

The protocol tests are smoke tests. Their device stand-ins live in the test file and were written by the same hand as the model. The independent checkers come in Phase 4.

## RTL against the model (`make lockstep`, RTL simulation)

Each scenario runs once on the model, which records its inputs, its pads and its internal registers at every clock. The inputs are replayed into the RTL in Icarus Verilog. At every clock the test compares the three pad buses, the shared flags, the pin registers, and for every engine: `pc`, `x`, `y`, `isr`, `osr`, timer, CRC, both shift counters, the delay counter, both FIFO levels and the fault bit.

| Scenario set | Clocks compared | Result |
|---|---|---|
| Directed: 12 program scenarios, 6 device scenarios, 6 corner cases (58 traces) | 872,918 | all equal |
| Random programs, seeds 0 to 199 (`make replay N=200`) | 4,061,734 | all equal |

`make lockstep` runs this in cocotb on Icarus, which is the form the gate-level flow uses. `make replay` runs the same comparison compiled with Verilator, comparing the pads and a CRC of every engine register at every clock, about a thousand times faster. The nightly workflow in `.github/workflows/nightly.yaml` is set up to run 25,000 random programs a night; it has not run yet because the repository is not on GitHub.

A random scenario is 64 random instructions (97 % legal), random configuration for all four engines, random pin activity, and 40 random host actions: pushes, pops, status reads, injected instructions, flag writes, engine resets, and rewrites of configuration and memory while engines run. Host SCK varies from clk/4 to clk/8.

**Does the comparison bite?** I changed `x--` in the RTL to subtract 2. The UART scenario failed at clock 10,222, naming engine 0 and register `x` (5 against 6). The change was then reverted. A full mutation campaign is still to come.

## Independent device stand-ins (`tests/devices.py`, model, and RTL through lockstep)

These work on pin levels only and import nothing from the model, assembler or spec.

| Device | What it checks |
|---|---|
| UART monitor | 8N1 framing at 115200 baud with the real divider (65 + 27/256 at 60 MHz) |
| SPI flash | JEDEC ID and memory read, chip select, bit order, clock phase |
| I2C sensor | address match, register pointer, repeated START, clock stretching, NACK on a wrong address, no SDA movement while SCL is high |
| WS2812 strip | every pulse width in nanoseconds against the datasheet windows, with the real 7.5 divider |
| JTAG TAP | the 16-state controller; the engine reads IDCODE through it |

## Functional coverage (`make coverage`, model)

201 goals: every jump condition taken and not taken; every wait kind stalling, completing and timing out; every source and destination of `in`, `out`, `mov`, `set` and `alu` with shift counts of 1, 2 to 31 and 32; every push and pull outcome; FIFO full and empty crossings, a push and a pop in the same clock, both overflow flags; divider of 1, small, large and fractional; all side-set widths; wrap; one engine's wait ending on a flag set by another; every kind of host access while the target engine runs; two engines writing one pin.

| Suite | Goals hit |
|---|---|
| Directed scenarios alone | 90 of 201 (45 %) |
| 150 random programs alone | 199 of 201 (99 %) |
| Together | **201 of 201** |

The first measurement was 86 %. The misses were shift counts of exactly 1 and 32, a same-clock push and pop, and pin conflicts. The generator was biased toward the first, and directed tests in `tests/test_corner.py` were written for the others.

## Formal proofs (`make formal`, SymbiYosys with bitwuzla)

All four are proved by k-induction, so they hold for every state the hardware can be in, not only for states a test reached.

| Proof | What is proved |
|---|---|
| `formal/fifo.sby` | The pointer-based FIFO equals a shift-register reference on level, head word and second word, for every sequence of pushes, pops and clears that respects "no push when full, no pop when empty". |
| `formal/decode.sby` | Every 16-bit word is exactly one instruction or is illegal. |
| `formal/engine.sby` | (1) A halted or faulted engine drives no pin write, no flag change and no FIFO access. (2) The host's reset strobe always returns the engine to its reset state on the next clock. (3) An illegal instruction always sets the fault bit, and the fault stays until reset. (4) A halted or faulted engine's state does not change. (5) The engine never pushes to a full FIFO or pops an empty one. |
| `formal/host.sby` | From **any** state of the host interface, a CTRL command (halt and reset) sent at SCK = clk/4 takes effect exactly 68 clocks after the host starts it, with the right data byte. |

Together, the last two give the bounded-halt claim: the host can halt and reset any engine within 68 clocks, whatever the engine and the interface were doing. The one link not proved formally is the two lines of top-level wiring between them; lockstep covers those.

The engine proof was checked for vacuity: with `&& !fault` removed from the run condition, property 4 fails at step 3.

`tests/test_rtl_decode.py` also compares the generated RTL decoder with the Python decoder for all 65,536 words.

## Bugs found so far

| # | Where | Bug | How it was caught |
|---|---|---|---|
| 1 | Spec | `wait gpio` and `wait flag` had overlapping bit patterns | Reading the patterns before the overlap check existed. `SPEC.check()` now guards it. |
| 2 | Assembler | The second `.program` in a file was placed at address 0, on top of the first | Assembling `spi.pasm` and reading the listing |
| 3 | Model, host interface | Reading one RX FIFO word removed two | USB test: words went missing at end of packet. A word is now removed only after its last bit is read. |
| 4 | Model, CRC | "All ones" start value filled all 32 bits, so a 16-bit CRC was polluted from below | USB test: CRC residue was 0x82DD, not 0x800D. The start value now covers only the polynomial's own width. |
| 5 | USB program | One byte per FIFO word overflowed the 4-deep FIFO on a 13-byte packet | USB test. Now 4 bytes per word, and the engine reports the bit count. 25 instructions became 28. |
| 6 | USB program | SE0 was tested 2 clocks after an edge, before slow low-speed edges settle | Review while calibrating timer values. The test now happens 10 clocks after the edge. |
| 7 | I2C program | STOP setup time was one tick, under the 0.6 µs minimum at 400 kHz | Review of the timing budget |
| 8 | Flow proof commit | The source file was not renamed, so `info.yaml` pointed at a file that did not exist | Lint on the committed tree |
| 9 | FIFO formal setup | The FIFO's "caller never overflows" assumption would have silently applied inside the engine proof too, hiding any engine bug of that kind | Review before trusting the first PASS. Inside the engine it is now an assertion. |
| 10 | Host interface (design finding, not a coding bug) | Reads fail at SCK = clk/4: the reply bit reaches the pad 4 clocks after the SCK edge that asks for it, which is exactly one SCK period. Writes are fine. | Reasoning about the bench's sample point when adding faster host rates to the random scenarios. The limit is now documented (reads at clk/6 or slower, clk/8 recommended). |
| 11 | WS2812 program | 0-bit high time was 250 ns and low time 1000 ns, each on the edge of its datasheet window | The WS2812 stand-in's window check. Proportions changed from 2/5/3 to 3/4/3 ticks. |
| 12 | Host test | A UART receiver attached before setup sees the TX pad low from reset as a break | Host library test. Documented: set the idle level before enabling the receiver. |

No RTL-versus-model difference has been found by lockstep, in 4.9 million clocks. The RTL was written from the model after the model's bugs were fixed, which is the likely reason. Mutation testing (`results/mutation.md`) is the evidence that the comparison would notice a difference if there were one.
