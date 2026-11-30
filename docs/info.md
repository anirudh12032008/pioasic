## How it works

pioasic is a programmable protocol engine. This build has one engine (the design supports up to four) with a 64-instruction memory. Each
engine runs a short program in which every instruction takes an exact number of clocks, so a
program is a waveform. UART, SPI, I2C, WS2812, PS/2, JTAG and low-speed USB receive are each
4 to 28 instructions. Each engine has two scratch registers, input and output shift registers
with FIFOs, a fractional clock divider, a timer, a CRC register with a programmable polynomial,
a run counter for bit stuffing and a small ALU.

A host loads programs, writes configuration and exchanges FIFO data over an SPI target on fixed
pins. All state is lost when the design is deselected, so the host reloads after selecting it.

The instruction set is in `docs/isa.md`, the architecture in `docs/architecture.md` and the
example programs in `docs/programs/` in the repository.

## How to test

Clock the design at 36 MHz and reset it. Use SPI mode 0, MSB first, with SCK at or below
4.5 MHz: SCK on `ui_in[0]`, MOSI on `ui_in[1]`, chip select (active low) on `ui_in[2]`,
MISO on `uo_out[0]`. The first byte clocked out of MISO in any transaction is `0x50`.

With the MicroPython library in `host/`:

```python
chip = Pioasic(machine_spi_xfer(spi, cs))
chip.reset()
chip.load("uart_tx")
chip.start(0, "uart_tx", clkdiv=dict(div_int=39, div_frac=16),
           pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1), ctrl=dict(out_right=1))
chip.exec(0, 0xA001)   # line idles high
chip.run(1)
chip.push(0, ord("A"))
```

`uo_out[4]` then sends `A` at 115200 baud, 8N1.

## External hardware

None is needed for UART. Other protocols use Pmods on `uio[7:0]`: pull-ups for I2C, series
resistors and a pull-up for low-speed USB, a level shifter for WS2812 strips that need 5 V data.
