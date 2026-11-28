; WS2812 LED strip, 800 kHz.  4 instructions.
; Config: side_base = DIN (1 side-set bit), shift left, autopull 24,
;         tick = 10 per bit = 8 MHz (divider 7 + 128/256).
; A 0 bit is high for 2 ticks and a 1 bit for 7 ticks.
.side_set 1
.wrap_target
bit:    out x, 1          side 0 [2]  ; end of the previous bit: low for 3 ticks
        jmp !x, zero      side 1 [1]  ; every bit starts high for 2 ticks
        jmp bit           side 1 [4]  ; 1 bit: stay high 5 more ticks
zero:   mov y, y          side 0 [4]  ; 0 bit: go low 5 ticks early
.wrap
; Timing at 125 ns per tick: 0 = 250 ns high / 1000 ns low, 1 = 875 ns high / 375 ns low.
; These are the same 2/5/3 tick proportions as the widely used RP2040 PIO driver.
