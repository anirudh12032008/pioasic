; JTAG TAP driver (controller).  6 instructions, plus a 2-instruction streaming variant.
; Config: out_base = TDI, out pin 1 = TMS (out_count 2), in_base = TDO, side_base = TCK,
;         shift right for OUT, shift left for IN, no autopull, tick = 5 x TCK frequency.
; One FIFO word = one burst: [7:0] clocks - 1 (0 to 11), then 2 bits per clock, {TMS, TDI}.
; Because TMS travels with every bit, the host can walk any path through the TAP state
; machine; the engine knows nothing about TAP states. TDO bits come back right-justified.
.side_set 1
.wrap_target
        pull block        side 0
        out x, 8          side 0      ; number of clocks - 1
bit:    out pins, 2       side 0 [1]  ; TMS and TDI change while TCK is low
        in pins, 1        side 1 [1]  ; TCK rises; TDO sampled as it was before the edge
        jmp x--, bit      side 0
        push noblock      side 0
.wrap

; Variant "jtag_stream" for long shifts: autopull 32, autopush 16, 16 clocks per word.
;       out pins, 2       side 0 [1]
;       in pins, 1        side 1 [1]
