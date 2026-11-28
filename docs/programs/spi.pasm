; SPI controller, modes 0 to 3.  2 + 3 = 5 instructions for all four modes.
; Config: out_base = MOSI, in_base = MISO, side_base = SCK (1 side-set bit),
;         shift left (MSB first), autopull 8, autopush 8, tick = 4 x SCK frequency.
; CPOL = 1 (modes 2 and 3) is the same program with the SCK pin's invert bit set.
; Chip select is a host-injected "set pins" before and after the transfer.

; ---- spi_cpha0: modes 0 and 2 ----
.program spi_cpha0
.side_set 1
.wrap_target
        out pins, 1     side 0 [1]   ; change MOSI while SCK is in its idle state
        in pins, 1      side 1 [1]   ; sample MISO on the leading edge
.wrap

; ---- spi_cpha1: modes 1 and 3 ----
.program spi_cpha1
.side_set 1
.wrap_target
        out x, 1        side 0       ; stalls here, clock idle, when the TX FIFO is empty
        mov pins, x     side 1 [1]   ; change MOSI on the leading edge
        in pins, 1      side 0       ; sample MISO on the trailing edge
.wrap
