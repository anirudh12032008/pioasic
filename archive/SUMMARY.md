# pioasic in one page

**What it is.** A small chip that can be taught to speak different wire protocols after it is made. It is an entry for the Jane Street protocol emulator ASIC competition, built for Tiny Tapeout on the IHP 130 nm CMOS5L process.

**How it works.** The chip holds four tiny engines and a shared memory of 64 instructions. A host computer (the demo board's RP2350) loads a short program into the memory over SPI. Each instruction takes an exact number of clock ticks, so a program is really a description of a waveform. One engine running a 6-instruction program is a UART transmitter; a different 28-instruction program makes it a low-speed USB receiver.

**The one idea.** There is no UART block, USB block or I2C block. Each engine has four general tools instead: wait for a pin or a timeout, count runs of equal bits, compute a CRC, and do small arithmetic. Protocols are built from those in software, so a new protocol needs a new program and no new hardware.

**What it can do today (in simulation).** UART send and receive, SPI in all four modes, I2C with clock stretching, WS2812 LEDs, PS/2, JTAG, and low-speed USB receive.

**How we know it works.** The hardware description is compared against a separate software model at every clock tick, over about 67 million ticks, with no difference found. Four properties are proved mathematically. When 120 small bugs were injected on purpose, every one that changed behaviour was caught.

**What is not done.** The chip has not yet been turned into a physical layout that passes Tiny Tapeout's checks, which the competition requires. Nothing has run on real hardware. USB transmit and Ethernet are not written.

**Where to read more.** [EXPLAINED.md](EXPLAINED.md) explains everything in detail. The [README](../README.md) shows how to reproduce each result.
