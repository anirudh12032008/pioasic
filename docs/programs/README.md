# Hand-written programs (Phase 1)

These were written by hand against instruction set v0 in [../architecture.md](../architecture.md), before any assembler or model existed. **None of them has been executed yet.** Phase 2 assembles and runs each one on the model, and any that fail get fixed there and listed in the verification write-up.

| Protocol | File | Instructions | Helpers used |
|---|---|---|---|
| UART TX 8N1 | [uart_tx.pasm](uart_tx.pasm) | 6 (1 with host-side framing) | none |
| UART RX 8N1 + framing error | [uart_rx.pasm](uart_rx.pasm) | 9 | flag |
| SPI controller, modes 0–3 | [spi.pasm](spi.pasm) | 2 + 3 | pin invert for CPOL |
| I2C controller, 100/400 kHz, clock stretching | [i2c.pasm](i2c.pasm) | 19 | open-drain pins |
| WS2812 | [ws2812.pasm](ws2812.pasm) | 4 | none |
| PS/2 device to host | [ps2_rx.pasm](ps2_rx.pasm) | 15 | timer, parity, flag |
| JTAG TAP driver | [jtag.pasm](jtag.pasm) | 6 (2 streaming) | none |
| Low-speed USB receive | [usb_ls_rx.pasm](usb_ls_rx.pasm) | 25 | timer, run counter, CRC, flag |
| **All eight together** | | **89** | |

The instruction memory holds 64. All eight do not fit at once, and they do not need to: the three required protocols together (UART TX and RX, both SPI programs, I2C) take 39, and USB receive with UART TX and RX takes 40.

## What writing them changed in the architecture

1. **I2C** needed pin-direction tricks and host-injected instructions in the classic PIO version. Making open-drain a pin setting removed both, so the program only writes 0 or 1.
2. **USB** did not need an NRZI decoder or a clock-recovery block. One primitive, "wait for a pin change or for the timer", does both jobs, and the same primitive gives PS/2 its watchdog.
3. **USB** needed a source of constant 1 bits (`in ones`), because decoded bits are not read from a pin.
4. **PS/2** needed parity, which is why the ALU has a parity operation.
5. **UART TX** showed that side-set and `out` cannot share a pin when side-set is not optional. I kept side-set simple and the program uses `set`: 6 instructions instead of 4.
6. **USB** CRC checking does not need a compare block: the engine hands the CRC register to the host, which compares it with the known residue.
