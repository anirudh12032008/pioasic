# Hand-written programs (Phase 1)

These were written by hand against instruction set v0 in [../architecture.md](../architecture.md), before any assembler or model existed. Since Phase 2 every one of them assembles and runs on the Python model (`make test`). What had to change is listed in [../verification.md](../verification.md).

| Protocol | File | Instructions | Helpers used |
|---|---|---|---|
| UART TX 8N1 | [uart_tx.pasm](uart_tx.pasm) | 6 (1 with host-side framing) | none |
| UART RX 8N1 + framing error | [uart_rx.pasm](uart_rx.pasm) | 9 | flag |
| SPI controller, modes 0–3 | [spi.pasm](spi.pasm) | 2 + 3 | pin invert for CPOL |
| I2C controller, 100/400 kHz, clock stretching | [i2c.pasm](i2c.pasm) | 19 | open-drain pins |
| WS2812 | [ws2812.pasm](ws2812.pasm) | 4 | none |
| PS/2 device to host | [ps2_rx.pasm](ps2_rx.pasm) | 15 | timer, parity, flag |
| JTAG TAP driver | [jtag.pasm](jtag.pasm) | 6 (2 streaming) | none |
| Low-speed USB receive | [usb_ls_rx.pasm](usb_ls_rx.pasm) | 28 | timer, run counter, CRC, flag |
| CAN receive (classic, 11-bit ID): bit timing, unstuffing, stuff errors, DLC, CRC-15. **Written after the RTL freeze** | [can_rx.pasm](can_rx.pasm) | 53 | timer, CRC, ALU, flags; the OSR shift counter as a run-length counter |
| Low-speed USB transmit: NRZI, bit stuffing, CRC16, EOP. **Written after the RTL freeze** | [usb_ls_tx.pasm](usb_ls_tx.pasm) | 50 | CRC, run counter, flags |
| **All ten together** | | **195** | |

The instruction memory holds 64. All eight do not fit at once, and they do not need to: the three required protocols together (UART TX and RX, both SPI programs, I2C) take 39, and USB receive with UART TX and RX takes 43.

## What writing them changed in the architecture

1. **I2C** needed pin-direction tricks and host-injected instructions in the classic PIO version. Making open-drain a pin setting removed both, so the program only writes 0 or 1.
2. **USB** did not need an NRZI decoder or a clock-recovery block. One primitive, "wait for a pin change or for the timer", does both jobs, and the same primitive gives PS/2 its watchdog.
3. **USB** needed a source of constant 1 bits (`in ones`), because decoded bits are not read from a pin.
4. **PS/2** needed parity, which is why the ALU has a parity operation.
5. **UART TX** showed that side-set and `out` cannot share a pin when side-set is not optional. I kept side-set simple and the program uses `set`: 6 instructions instead of 4.
6. **USB** CRC checking does not need a compare block: the engine hands the CRC register to the host, which compares it with the known residue.

## Written after the RTL freeze

`can_rx.pasm` and `usb_ls_tx.pasm` were written on 30 November 2026, after the hardware was tagged `rtl-freeze` in git, and without any change to `src/` (check with `git diff rtl-freeze -- src`). They are the evidence for the competition's main question: the chip learned protocols it was not designed for.

USB transmit and receive together are 78 instructions, more than the 64-word memory, so a USB device would reload between sending and receiving. Its test checks the transmitter with an independent decoder and by playing its recorded output into the receiver program.

It also shows a protocol needing something the hardware does not provide directly. CAN counts its stuff bit as the first bit of the next run, which the run counter cannot express. The program instead measures runs as the bits between edges, counting timeouts in the OSR's shift counter, which this program does not otherwise use.
