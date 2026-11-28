# Verification

This file grows with each phase. Every number here comes from `make test` unless it says otherwise. All results so far are **simulation of the Python model**; there is no RTL yet.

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
