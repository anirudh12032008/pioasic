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
| The 12 protocol scenarios (all eight programs) | about 235,000 | all equal |
| Random programs, configuration, pins and host traffic | see `make random` below | |

**Does the comparison bite?** I changed `x--` in the RTL to subtract 2. The UART scenario failed at clock 10,222, naming engine 0 and register `x` (5 against 6). The change was then reverted. A full mutation campaign is still to come.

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

No RTL bug has been found by lockstep yet. The RTL was written from the model after the model's bugs were fixed, which is the likely reason; the random runs and mutation testing are what will show whether the comparison is strong or merely agreeable.
