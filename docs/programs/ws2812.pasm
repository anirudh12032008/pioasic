; WS2812 LED strip, 800 kHz.  4 instructions.
; Config: side_base = DIN (1 side-set bit), shift left, autopull 24,
;         tick = 10 per bit = 8 MHz (divider 7 + 128/256).
; Every bit is 10 ticks: high for 3, then 4 ticks of high (1) or low (0), then low for 3.
.side_set 1
.wrap_target
bit:    out x, 1          side 0 [2]  ; end of the previous bit: low for 3 ticks
        jmp !x, zero      side 1 [2]  ; every bit starts high for 3 ticks
        jmp bit           side 1 [3]  ; 1 bit: stay high 4 more ticks
zero:   mov y, y          side 0 [3]  ; 0 bit: go low 4 ticks early
.wrap
; Timing at 125 ns per tick: 0 = 375 ns high / 875 ns low, 1 = 875 ns high / 375 ns low.
; All four are inside the WS2812B windows (0.4 / 0.85 / 0.8 / 0.45 us, each +/-150 ns).
