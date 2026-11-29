# pioasic explained

This document explains the whole project from the beginning, for someone who knows basic digital logic but has not built a chip before. For a one-page version, see [SUMMARY.md](SUMMARY.md).

Contents:
1. The problem
2. The idea
3. What is inside the chip
4. What a program looks like
5. How the host talks to the chip
6. How the chip was built, step by step
7. How we know it works
8. From code to a physical chip
9. What is finished and what is not
10. Where everything lives
11. Words used in this document

---

## 1. The problem

Electronic parts talk to each other over wires using agreed patterns called **protocols**. UART, SPI, I2C and USB are protocols. Each has its own rules: which wire carries the clock, when a bit may change, how a message starts and ends, how errors are detected.

Normally a chip contains one dedicated circuit per protocol. A UART circuit can only ever be a UART.

Jane Street's competition asks for something different: one chip that can be **reprogrammed after it is manufactured** to speak protocols it was not specifically designed for. The required protocols are UART, SPI and I2C. Low-speed USB and 10 Mbit Ethernet are stretch goals. Entries are judged mainly on flexibility, then on the protocols shown, on anything unique, and on how the design was verified.

The chip will be made through Tiny Tapeout, which puts many small designs on one shared piece of silicon. That fixes the limits:

| Limit | Value |
|---|---|
| Area | 8x4 tiles, about 1.2 mm² |
| Pins | 8 inputs, 8 outputs, 8 that can be either, plus clock and reset |
| Clock | 60 MHz, supplied by the demo board |
| Memory | Lost whenever the design is switched off, so programs must be reloaded |

All of this, with sources, is in [rules.md](rules.md).

## 2. The idea

A protocol, seen from the wire, is a waveform: pins going high and low at exact times, and pins being read at exact times. So the chip is built around small machines whose only job is to change and read pins at exact times.

Each machine is called an **engine**. It runs a short list of **instructions**. Every instruction takes a known number of clock ticks, so the person writing the program controls timing exactly.

The important design decision is what *not* to build. There is no USB circuit and no I2C circuit. Looking at many protocols side by side, they need the same few abilities:

| Ability | Who needs it |
|---|---|
| Shift bits in and out at exact times | every protocol |
| Wait for a pin to change, but give up after a set time | USB (to find bit boundaries), PS/2 (to notice a dead device), anything with timeouts |
| Notice a run of equal bits | USB, CAN and HDLC, which insert an extra bit after such a run ("bit stuffing") |
| Compute a CRC, a checksum for catching errors | USB, CAN, Ethernet, SD cards |
| A little arithmetic, including parity | PS/2 and UART parity, checksums |

Each engine gets exactly those abilities as general tools. A protocol is then a program that combines them. This is why a new protocol needs no new hardware.

The idea of timed pin programs comes from the PIO block in the Raspberry Pi RP2040, which the competition names as inspiration. What this design adds is the timer-with-wait, the run counter, the CRC register and the arithmetic, which let the chip do work that the RP2040's version leaves to its processor.

Three approaches were compared before choosing this one. A small processor needed too much program memory. A tiny reprogrammable-logic fabric (like a miniature FPGA) was far too small at this area: about 120 logic elements, less than one UART. The comparison, with measured areas, is in [architecture.md](architecture.md).

## 3. What is inside the chip

```
                      +-----------------------------------------+
   host SPI  <------> |  host interface                         |
   (3 in, 1 out,      |     loads programs, writes settings,    |
    1 interrupt)      |     moves data in and out               |
                      +---------------------+-------------------+
                                            |
                      +---------------------v-------------------+
                      |  instruction memory: 64 x 16 bits       |
                      +----+----------+----------+----------+---+
                           |          |          |          |
                      +----v---+ +----v---+ +----v---+ +----v---+
                      |engine 0| |engine 1| |engine 2| |engine 3|
                      +----+---+ +----+---+ +----+---+ +----+---+
                           |          |          |          |
                      +----v----------v----------v----------v---+
   16 protocol pins <-|  pin logic and 8 shared flags           |
                      +-----------------------------------------+
```

**Four engines.** They are identical and run at the same time, so the chip can speak up to four protocols at once, or split one protocol across two engines.

**Instruction memory.** One memory of 64 instructions, shared. Each engine has its own position in it. This is the most expensive block on the chip, because all four engines read from it on every clock.

**Inside each engine:**

| Part | Size | Purpose |
|---|---|---|
| Program counter | 6 bits | Which instruction is next, with a programmable loop range |
| X and Y | 32 bits each | Scratch registers, usually loop counters |
| Input shift register (ISR) | 32 bits | Collects bits read from pins |
| Output shift register (OSR) | 32 bits | Holds bits waiting to go out on pins |
| Two FIFOs | 4 words each | Queues between the engine and the host, one per direction |
| Clock divider | 16.8 bits | Sets the engine's own tick rate, with a fractional part for odd baud rates |
| Timer | 16 bits | Counts down once per tick |
| CRC register | 32 bits | Checksum with a programmable polynomial |
| Run counter | 3 bits | Counts equal bits in a row |

**Pins.** The 16 protocol pins are numbered P0 to P15. P0 to P7 are the bidirectional pins. Each can be set to "open drain", which means the chip only ever pulls the wire low and lets a resistor pull it high. I2C needs that. Each pin can also be inverted.

**Flags.** Eight single bits that any engine can set, clear or wait for. They let engines signal each other and signal the host through an interrupt pin.

## 4. What a program looks like

Here is the UART transmitter in full. It is six instructions.

```
        pull block              ; wait for a byte from the host
        set x, 7                ; eight data bits to count
        set pins, 0     [7]     ; start bit: line low for 8 ticks
bit:    out pins, 1             ; put the next data bit on the line
        jmp x--, bit    [6]     ; repeat for all 8, 8 ticks per bit
        set pins, 1     [5]     ; stop bit: line high
```

The numbers in square brackets are extra ticks to wait. With the divider set so that a tick is one eighth of a bit time, this produces a correct UART frame at any baud rate.

The instructions fall into a few families:

| Family | What it does |
|---|---|
| `jmp` | Go to another instruction, optionally only if a condition holds |
| `wait`, `waitt` | Pause until a pin or flag has a value; `waitt` also gives up when the timer reaches zero |
| `in`, `out` | Shift bits between pins and the shift registers |
| `push`, `pull` | Move a word between a shift register and a FIFO |
| `mov`, `set`, `alu` | Copy, load constants, do arithmetic |
| `timer`, `flag`, `crc`, `run` | Control the helpers |

The full list with bit patterns is in [isa.md](isa.md), which is generated automatically.

**The most interesting program is the USB receiver.** USB sends no clock, encodes a 0 as "the line changes" and a 1 as "the line stays the same", and inserts an extra 0 after six 1s. A dedicated USB circuit handles each of those with its own block. Here, one instruction does most of it: `waitt change` waits for the line to change *or* for one bit-time to pass. If the line changed, that was a 0, and the timer restarts from that edge, which keeps the receiver in step with the sender. If the timer ran out, that was a 1. The run counter spots six 1s so the stuffed bit can be dropped, and the CRC register checks the packet. The whole receiver is 28 instructions, in [programs/usb_ls_rx.pasm](programs/usb_ls_rx.pasm).

Instruction counts for all eight protocols:

| Protocol | Instructions |
|---|---|
| UART transmit | 6 |
| UART receive, with framing error detection | 9 |
| SPI controller, all four modes | 5 |
| I2C controller, with clock stretching | 19 |
| WS2812 LED strip | 4 |
| PS/2 keyboard receive, with parity check and watchdog | 15 |
| JTAG | 6 |
| Low-speed USB receive | 28 |

## 5. How the host talks to the chip

The host is whatever computer controls the chip; on the demo board it is the RP2350 microcontroller. It uses SPI on fixed pins. Every exchange starts with a command byte:

| Command | Effect |
|---|---|
| Write memory | Load instructions |
| Write configuration | Set an engine's divider, pin mapping, shift directions and so on |
| Push, pop | Put data into an engine's FIFO or take data out |
| Execute | Make an engine run one instruction immediately, used for setup |
| Status | Read whether an engine is running, has faulted, and how full its FIFOs are |
| Control | Start, stop and reset engines |

A small MicroPython library in `host/` wraps these commands, so using the chip looks like this:

```python
chip.reset()
chip.load("uart_tx")
chip.start(0, "uart_tx", clkdiv=dict(div_int=65, div_frac=27), ...)
chip.run(1)
chip.push(0, ord("A"))
```

If an engine ever meets a word that is not a valid instruction, it stops and raises a fault bit that the host can read. There is no undefined behaviour.

## 6. How the chip was built, step by step

A chip like this is not drawn. It is written as text and then checked. The work went in this order.

**Step 1: the rules.** Every constraint was looked up at its source and written down, including several corrections to first assumptions. For example, the usable area is 1.225 mm², not the 1.0 mm² usually quoted.

**Step 2: the architecture.** Three approaches were compared using real area measurements. Then all eight protocol programs were written by hand before the instruction set was fixed, so that weaknesses showed up early. That changed the design six times. The biggest change was making open-drain a pin setting, which removed an awkward trick that I2C otherwise needs.

**Step 3: one source of truth.** A single file, `spec/isa.toml`, defines every instruction's bit pattern, every configuration register and every host command. The assembler, the reference model, part of the hardware and the documentation are all generated from it or read it directly. Nothing is typed twice, so the pieces cannot drift apart.

**Step 4: the reference model.** A Python program that imitates the whole chip, one clock tick at a time. It is the definition of correct behaviour. The eight programs were run on it against pretend devices, which found seven bugs in the model and the programs.

**Step 5: the hardware description.** The real design, written in SystemVerilog in `src/`. This text describes registers and the logic between them. It is about 1,300 lines in four hand-written files plus two generated ones.

**Step 6: verification.** Described next. This is where most of the effort went.

## 7. How we know it works

A chip cannot be patched after it is made, so the question "is it right?" matters more than in software. Five different techniques were used, because each one catches things the others miss.

**Lockstep.** The hardware description and the Python model were written separately. They are given the same inputs and compared at **every clock tick**: every output pin and every register inside every engine. So far that is about 67 million ticks across directed tests and 3,200 randomly generated programs, with no difference. If one differs, the test reports the exact tick and the exact register.

**Independent device stand-ins.** A UART receiver, an SPI flash memory, an I2C sensor, a WS2812 strip and a JTAG device were written as small simulators that know only their own protocol. They share no code with the model. The engines have read a flash chip's ID and a JTAG device's ID code through them. This guards against the model and the hardware agreeing with each other while both being wrong about the protocol.

**Formal proof.** A tool examines every possible state of a circuit, not just the ones a test happens to reach. Four things are proved: the FIFO never loses or reorders data; every instruction word is either exactly one valid instruction or is rejected; a stopped or faulted engine cannot touch anything; and the host can always stop and reset any engine within 68 clock ticks, whatever state the chip is in.

**Coverage.** A list of 201 situations that ought to occur during testing, such as "a FIFO is pushed and popped in the same tick" or "two engines write the same pin at once". All 201 occur. The first measurement was 86 %, which showed exactly which tests were missing.

**Mutation testing.** The most direct test of the tests themselves. A tool deliberately breaks the hardware in one small way, for example changing a `+` to a `-`, and checks whether anything notices. Out of 120 such injected bugs:

| Technique | Bugs caught |
|---|---|
| Random programs | 93 % |
| Directed protocol tests | 72 % |
| Formal proofs | 22 %, including 2 that nothing else caught |
| Everything together | 96 % |

The five that escaped were examined individually. One was a real gap, now closed. One was harmless but is now caught anyway. Three cannot change the chip's behaviour at all. So every injected bug that matters is caught.

Thirteen real bugs were found along the way, all listed with how each was caught in [verification.md](verification.md).

## 8. From code to a physical chip

The hardware description says *what* the logic is. Turning it into a chip needs three more automated steps, together called **hardening**:

1. **Synthesis** turns the description into about 36,000 basic cells (AND gates, flip-flops and so on) from the factory's library.
2. **Placement** decides where each cell sits on the die.
3. **Routing** draws the metal wires between them. This process has only four metal layers for that, which makes routing the hardest part.

The result is a layout file called a GDS. Tiny Tapeout then runs **precheck**, which verifies the layout obeys the factory's rules. A passing GDS and precheck are what the competition requires.

The first hardening attempt failed. The cause was a quirk of the tools, not the design: synthesis mistakenly used enormous input/output pad cells as signal boosters and added tens of thousands of ordinary ones, more than doubling the area. That was reproduced locally and fixed with two settings. The current state of hardening is recorded run by run in `results/README.md`.

## 9. What is finished and what is not

| Item | State |
|---|---|
| Rules, architecture and decisions written down | Done |
| Instruction set, assembler, disassembler | Done |
| Reference model | Done |
| Eight protocol programs | Done, working in simulation |
| Hardware description | Done, matches the model |
| Lockstep, proofs, coverage, mutation testing | Done |
| MicroPython host library | Done, tested only against the model |
| **Hardened layout passing precheck** | **Not yet. Required for submission.** |
| Simulation of the hardened netlist | Waiting for the layout |
| 100,000 random programs | 3,200 so far |
| A new protocol added after the design is frozen | Not started |
| USB transmit, Ethernet | Not started |
| Tested on real hardware | No. No board was available. |

Everything described as working has been shown in **simulation only**. No part of this has run on an FPGA or on silicon.

## 10. Where everything lives

| Path | Contents |
|---|---|
| `spec/isa.toml` | The single definition of all encodings |
| `src/` | The hardware description |
| `tools/pioasic/` | Assembler, reference model, coverage |
| `docs/programs/` | The protocol programs |
| `tests/` | Model tests, device stand-ins, random program generator |
| `test/` | Lockstep tests for the simulator, used by the Tiny Tapeout flow |
| `formal/` | The four proofs |
| `host/` | MicroPython library for the demo board |
| `results/` | Numbers from every hardening run, mutation results, random campaign log |
| `docs/` | This document and the others |

Every result can be reproduced with a `make` command listed in the [README](../README.md).

Other documents worth reading: [decisions.md](decisions.md) records every design choice with the alternative that was rejected, [ai-usage.md](ai-usage.md) states how AI tools were used, and [DEFENSE.md](DEFENSE.md) lists fifty questions a chip designer might ask.

## 11. Words used in this document

| Word | Meaning |
|---|---|
| ASIC | A chip made for one specific purpose |
| Protocol | The agreed pattern two devices use to exchange data over wires |
| Engine | One of the four small programmable machines in this chip |
| Tick | One step of an engine's own clock, set by its divider |
| FIFO | A queue: first in, first out |
| CRC | A checksum sent with data so the receiver can detect errors |
| Bit stuffing | Inserting an extra bit after a long run of equal bits so the receiver stays in step |
| Open drain | A pin that only pulls a wire low, leaving a resistor to pull it high |
| RTL | The hardware description: registers and the logic between them |
| Model | A software imitation of the chip used as the definition of correct behaviour |
| Lockstep | Running the model and the hardware description side by side and comparing them at every tick |
| Formal proof | A mathematical check covering every possible state, not only tested ones |
| Mutation testing | Deliberately breaking the design to see whether the tests notice |
| Hardening | Turning the hardware description into a physical layout |
| GDS | The file that holds the physical layout |
| Precheck | Tiny Tapeout's check that a layout obeys the factory's rules |
