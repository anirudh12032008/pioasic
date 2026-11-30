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

Each scenario runs once on the model, which records its inputs, its pads and its internal registers at every clock. The inputs are replayed into the RTL in Icarus Verilog. At every clock the test compares the three pad buses, the shared flags, the pin registers, and every register of every engine: `pc`, `x`, `y`, `isr`, `osr`, timer, CRC, shift counters, delay counter, FIFO levels, fault and sticky bits, run counter, CRC tap, wait state and the clock divider.

| Scenario set | Clocks compared | Result |
|---|---|---|
| Directed: program, device and corner scenarios, including CAN receive and USB transmit (70 traces) | 1,046,344 | all equal |
| Random programs, seeds 0 to 199 (`make replay N=200`) | 4,061,734 | all equal |
| Random programs, seeds 1000 to 3999 (`make campaign FIRST=1000 N=3000`, log in `results/random.log`) | 62,780,789 | all equal |
| **Random programs on GitHub Actions: 100,000 programs, all distinct seeds** (`results/campaign.md`) | **2,090,684,788** | **all equal** |
| cocotb on Icarus (`make lockstep`): 24 directed scenarios and 3 random seeds | about 942,000 | 25 of 25 tests pass |

`make lockstep` runs this in cocotb on Icarus, which is the form the gate-level flow uses. `make replay` runs the same comparison compiled with Verilator, comparing the pads and a CRC of every engine register at every clock, about a thousand times faster. The workflow in `.github/workflows/nightly.yaml` runs 25,000 random programs per run on GitHub Actions; four runs on 30 November reached the 100,000-program target.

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

## Mutation testing (`make mutation`, RTL simulation and formal)

The tool makes one small change to the hand-written RTL (swap `&&` and `||`, `==` and `!=`, `+` and `-`, flip a constant bit, drop a negation, add 1 to a small constant), rebuilds, and runs every technique on that mutant. 120 mutants were sampled from 435 possible sites. All compiled.

| Technique | Mutants caught | Share |
|---|---|---|
| Verilator lint | 0 / 120 | 0 % |
| Directed scenarios, pads + internal state | 87 / 120 | 72 % |
| Directed scenarios, pads only | 83 / 120 | 69 % |
| Random programs (100 seeds), pads + internal state | 112 / 120 | 93 % |
| Random programs, pads only | 107 / 120 | 89 % |
| Formal proofs | 27 / 120 | 22 % |
| Any simulation | 113 / 120 | 94 % |
| **Any technique** | **115 / 120** | **96 %** |

What the numbers say:
- **Random programs are the strongest single technique** (93 %), well ahead of the directed protocol tests (72 %). The eight protocols use only part of the instruction set.
- **Comparing internal registers matters**: it catches 4 to 5 more mutants than comparing pads alone, and it catches them at the clock where they happen.
- **Formal caught 2 mutants that no simulation caught.** Its 22 % reflects that the proofs cover safety properties, not full behaviour.
- **Lint caught none.** These are the bugs that compile cleanly.

**The five survivors, examined one by one:**

| Mutant | Verdict | Action |
|---|---|---|
| Run counter wraps to 0 instead of saturating at 7 (equal-bits mode) | **A real hole.** No test ran 8 equal bits in that mode, and the run counter was not among the compared registers. | Added the counter, the divider and the remaining engine bits to the compared state, and a saturation test. Now caught by directed and random runs. |
| `chg_ref` resets to 1 instead of 0 | Cannot change behaviour: the bit is always written before it is read. But it differed from the model. | Now compared, so caught. |
| Host bit counter resets to 1 | Equivalent: the counter is cleared whenever chip select is high, which it is for the first clocks after reset. | None. |
| Side-set value mask widened | Equivalent: the value has no bits outside the original mask. The mask is redundant logic. | None. |
| Out-count clamp threshold 16 becomes 17 | Equivalent: a count of 17 gives the same 16-bit mask as 16. | None. |

After those two fixes, 117 of 120 are caught and the remaining 3 are equivalent, so every mutant that changes behaviour is caught. With the wider comparison, the full trace set was rerun: 893,750 directed and 4,061,734 random clocks, all equal.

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
| 14 | USB transmit program | Reading the data-bit count with `out x, 32` fed that word's lowest bit into the run counter, so the first stuffed bit came one bit early | The independent decoder in the test compared the line against a reference bit stream and found the first difference at bit 21 |
| 15 | CAN test | The stuff-error test corrupted the wrong bit (index 6 instead of 5) | The test failed while the frame tests passed; the frame layout showed the off-by-one |

No RTL-versus-model difference has been found by lockstep, in about 2.16 billion clocks. The RTL was written from the model after the model's bugs were fixed, which is the likely reason. Mutation testing (`results/mutation.md`) is the evidence that the comparison would notice a difference if there were one.
| 13 | Verification gap | The run counter, divider and several engine bits were not in the compared state, so a run-counter bug could hide | Mutation testing: a surviving mutant. They are compared now. |
