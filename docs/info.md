## How it works

pioasic is a programmable protocol engine: four small timed engines share a 64-instruction memory and are loaded over SPI by the demo board's RP2350. See `docs/architecture.md` and `docs/isa.md` in the repository.

This revision is the flow proof: a fixed UART transmitter that sends `pioasic\n` at 115200 baud on `uo_out[4]`.

## How to test

Clock the design at 60 MHz, release reset and read `uo_out[4]` with a UART at 115200 8N1.

## External hardware

None for this revision.
