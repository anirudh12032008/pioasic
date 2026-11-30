# Launch kit

Everything here describes only what works today, and says where something is simulation only. If the chip layout passes precheck before you post, add one line saying so; until then, do not claim it.

Repository link to use everywhere: https://github.com/anirudh12032008/pioasic

---

## A. Captions

### 1. LinkedIn

> A UART transmitter is six instructions. A USB receiver is twenty-eight. Same chip.
>
> I'm a first-year ECE student, and for the last few days I've been building an entry for Jane Street's protocol emulator ASIC competition. The brief: design a chip that can be reprogrammed after it's made to speak protocols it wasn't designed for.
>
> Most chips have one fixed circuit per protocol. Mine, pioasic, has small programmable engines instead. Every instruction takes an exact number of clock ticks, so a program is really a description of a waveform. There's no USB circuit in it at all. One instruction, "wait for the line to change, or give up when the timer runs out", turns out to be both USB's clock recovery and its decoder.
>
> The test I cared about most: after freezing the hardware design, I wrote a CAN bus receiver as a program. It worked without changing a single line of the chip.
>
> What I learned:
> → Verification is most of the work. The hardware is checked against a separate software model at every clock tick, 2 billion clocks across 100,000 random programs, plus formal proofs and deliberately injected bugs to test the tests.
> → Area isn't the limit on this process, wiring is. My first design fit the cells easily but couldn't be routed, so I'm cutting it down.
>
> Honest status: everything works in simulation. The physical layout hasn't passed the fab's checks yet.
>
> Stack: SystemVerilog, Python, cocotb, Verilator, SymbiYosys, Tiny Tapeout on IHP 130 nm.
>
> If you've taped out on Tiny Tapeout: what surprised you most about routing?
>
> #ASIC #DigitalDesign #TinyTapeout #Verilog #HardwareVerification

### 2. X / Twitter

**Single post (under 280 characters):**

> Built a chip that learns wire protocols from software. After freezing the hardware I taught it CAN, in 53 instructions. Checked against a model every clock for 2B clocks. Layout WIP. github.com/anirudh12032008/pioasic

**Thread version:**

1. I've been building a chip for Jane Street's protocol emulator competition. The rule: it must learn new protocols after it's made. Here's how mine works 🧵
2. Small engines run short programs. Each instruction takes an exact number of clock ticks, so a program *is* a waveform. UART TX: 6 instructions.
3. After freezing the hardware I wrote a CAN receiver (53 instructions) and a USB transmitter (50) as programs. No hardware change. That's the whole point.
4. No USB circuit anywhere. One instruction, "wait for a pin change or a timeout", does USB's clock recovery and NRZI decoding. A run counter handles bit stuffing; a CRC register checks the packet. 28 instructions.
5. Verification: the hardware is compared against a separate Python model at every clock tick. 2 billion clocks over 100,000 random programs, 0 mismatches. Plus formal proofs, and 120 deliberately injected bugs to see if the tests notice.
6. The surprise: 4 engines fit the area but not the wiring. Only one metal layer runs horizontally on this process. Cutting down and re-routing now; the layout hasn't passed checks yet.
7. Everything is open: github.com/anirudh12032008/pioasic

### 3. Hacker News

**Title:**

> Show HN: A reprogrammable protocol chip for Tiny Tapeout (simulation, layout WIP)

**First comment:**

> This is my entry for Jane Street's protocol emulator ASIC competition, which asks for a chip that can be reprogrammed after fabrication to speak protocols it wasn't built for. It targets Tiny Tapeout on IHP's 130 nm CMOS5L process, in about 1.2 mm².
>
> The design is in the style of the RP2040's PIO: small engines run short programs where every instruction has a fixed cycle cost, so programs describe waveforms. The difference is that there are no protocol-specific blocks. Each engine has a timer with a "wait for a pin event or a timeout" instruction, a run counter, a CRC register with a programmable polynomial, and a small ALU. Low-speed USB receive (NRZI decoding, clock recovery from edges, bit unstuffing, CRC16) is a 28-instruction program built from those.
>
> Verification: a Python cycle-accurate model is the reference. The SystemVerilog is replayed against it with every engine register compared at every clock, about 2.1 billion clocks across directed tests and 100,000 random programs. There are four SymbiYosys proofs (FIFO, decoder, engine halt/fault/reset, host command latency), 201 coverage goals, and mutation testing over 120 injected bugs.
>
> What doesn't work yet: no layout has passed precheck. Four engines route badly because only Metal2 to Metal4 carry signals and Metal3 is the only horizontal layer; 2- and 3-engine versions are being hardened. Timing closes at 40 MHz, not the 60 I planned. Nothing has run on hardware.
>
> Feedback I'd value: routing strategies for wide-and-short dies with one horizontal layer, and whether sharing one multi-ported instruction memory between engines was a mistake.
>
> You can run it: `make .venv && make test && make replay` needs Python, Verilator, Yosys and Icarus.

### 4. Instagram

> I designed a chip that learns new languages.
>
> Not human ones. Wire protocols: UART, SPI, I2C, USB.
>
> Most chips have one circuit per protocol.
> Mine has tiny programmable engines.
> 6 instructions → a UART.
> 28 instructions → a USB receiver.
>
> Every result so far is from simulation, checked tick by tick against a separate model, over 2 billion times.
> The physical layout is the next fight.
>
> Built for Jane Street's chip design competition 🔧
> Link in bio for the code.
>
> #chipdesign #asic #electronics #engineeringstudent #verilog #hardware #tinytapeout #semiconductors #ece #fpga #embedded #digitaldesign #opensource #makers

### 5. Reddit (optional)

**r/FPGA** (technical, dislikes self-promotion without substance)

Title: *Built a PIO-style protocol engine for Tiny Tapeout; 4 engines won't route on IHP CMOS5L, looking for advice*

> I'm a first-year student building an entry for Jane Street's protocol emulator ASIC competition. The design is PIO-style engines without protocol blocks: a timer-with-wait instruction, a run counter and a per-engine CRC let USB LS receive be a 28-instruction program.
>
> Verification is lockstep against a Python model at every clock (about 67 M clocks, 0 mismatches), SymbiYosys proofs, and mutation testing.
>
> The problem: 4 engines plus a 64x16 flop memory with four read ports synthesise to about 494,000 µm² (41 % utilisation in 8x4 tiles), but Metal3, the only horizontal routing layer, ends at 97 % and detailed routing doesn't converge. 2 engines route. Has anyone dealt with this on CMOS5L, and would you bank the memory per engine to cut the read-port wiring?
>
> Code: github.com/anirudh12032008/pioasic

**r/chipdesign**

Title: *First ASIC attempt: lessons from routing congestion on a 4-metal process*

> Short write-up of what went wrong on my first hardening attempts: pad cells used as buffers by synthesis, 60 MHz missing by 10.8 ns, and congestion from a shared multi-ported memory. All six runs are tabulated in `results/README.md` in the repo. Happy to answer questions. github.com/anirudh12032008/pioasic

**r/ECE**

Title: *First-year project: a chip that learns protocols from software (simulation stage)*

> Sharing a student project: how it works, how I verified it, and what I got wrong about area. Everything is simulation so far. github.com/anirudh12032008/pioasic

### 6. YouTube Shorts / Reels

**Title:** *I designed a chip that learns USB from software*

**Description:** *Tiny programmable engines, no protocol hardware inside. UART in 6 instructions, USB receive in 28. Built for Jane Street's chip competition and verified against a software model at every clock tick. Simulation results; the layout is still in progress. Code: github.com/anirudh12032008/pioasic*

---

## B. Video script (about 55 seconds, about 140 words)

| Time | What I say | What's on screen |
|---|---|---|
| 0–3 s | "This chip has no USB circuit. It still reads USB." | `usb_ls_rx.pasm` filling the screen, zooming to "28 instructions" |
| 3–12 s | "Jane Street asked for a chip you can reprogram after it's made, to speak protocols nobody designed it for." | Talking head, then the competition page title |
| 12–22 s | "So I built small engines. Every instruction takes exact clock ticks, so a program is a waveform. Six lines: a UART." | `uart_tx.pasm` beside a waveform of `uo_out[4]` |
| 22–32 s | "One instruction waits for a pin change or a timeout. That's USB's clock recovery and decoder, in software." | The `waitt change` line highlighted in the USB program |
| 32–40 s | "After I froze the hardware, I taught it CAN bus. Just a program. Then two billion clocks against a model: zero mismatches." | Terminal running `make replay`, ending on "0 failed" |
| 40–52 s | "The hard part wasn't logic, it was wiring. Four engines fit, but the wires didn't. So I'm cutting down." | `results/README.md` routing table, the Metal3 97 % row highlighted |
| 52–60 s | "It's all open source. Link's in my bio. Tell me what protocol you'd teach it next." | Talking head, GitHub URL on screen |

**Alternative hook:** "Six lines of code turn this chip into a UART. Twenty-eight turn it into USB."

---

## C. Shot list

### Setup before recording

- Run `make .venv` and `make replay` once beforehand so the second run is fast.
- Close everything except the terminal and the editor. Turn off notifications.
- Editor: dark theme, font size 18 or more, zoom 150 %. Terminal: same font size, window 100 columns wide.
- Waveform: add `COMPILE_ARGS += -DWAVES` in `test/Makefile`, run `make lockstep`, open `test/tb.fst` in GTKWave, add `uo_out[4]`, and zoom to show one UART frame. Remove the line again afterwards.

### Shots, in script order

| # | Shot | Open or do | Seconds | Type |
|---|---|---|---|---|
| 1 | USB program scrolling, zoom to the instruction count | `docs/programs/usb_ls_rx.pasm`, scroll top to bottom | 3 | Screen recording |
| 2 | You explaining the brief | Camera, plain background | 5 | Talking head |
| 3 | Competition page title | https://blog.janestreet.com/protocol-emulator-asic-competition/ | 4 | Screen recording |
| 4 | UART program and its waveform side by side | `docs/programs/uart_tx.pasm` on the left, GTKWave on the right | 10 | Screen recording |
| 5 | The `waitt change` line highlighted | `docs/programs/usb_ls_rx.pasm`, select the line | 10 | Screen recording |
| 6 | Replay run ending in "0 failed" | Terminal: `make replay` | 8 | Screen recording |
| 7 | Routing table with the Metal3 column | `results/README.md` in the GitHub web view, highlight the 97 % row | 12 | Screen recording |
| 8 | You closing, URL overlaid | Camera | 8 | Talking head |
| 9 | Optional: hands on a laptop, the GitHub repo page | Repo home page | 3 to 5 | B-roll |

### Screenshots to take (save in `docs/assets/`)

1. `replay.png`: terminal after `make replay`, showing both "0 failed" lines
2. `usb_program.png`: the USB program in the editor
3. `uart_waveform.png`: the UART frame in GTKWave
4. `routing_table.png`: the hardening table in `results/README.md`
5. `layout.png`: the chip layout from the GitHub viewer page, only once a GDS exists

### Must not appear on screen

- Your email address (git config, terminal prompt, GitHub account menu)
- Browser tabs unrelated to the project, bookmarks bar, other repositories
- `gh auth` output or anything showing a token
- Desktop files and notifications

### Recording tips

- Record vertical 9:16 for Reels, Shorts and TikTok; 16:9 for LinkedIn and YouTube. If you record once, record 16:9 at 4K and crop.
- Clean desktop, captions on (most people watch muted).
- Record talking-head lines in short takes; one sentence per take is fine.
