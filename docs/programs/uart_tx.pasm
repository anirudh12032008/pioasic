; UART transmit, 8N1.  6 instructions.
; Config: tick = 8 per bit (115200 baud: divider 65 + 27/256 from 60 MHz, error 0.0 %),
;         set_base = TX pin, out_base = TX pin, shift right (LSB first), no autopull.
.wrap_target
        pull block              ; wait for a byte; TX is still high from the stop bit
        set x, 7
        set pins, 0     [7]     ; start bit, 8 ticks
bit:    out pins, 1             ; data bit
        jmp x--, bit    [6]     ; 8 ticks per bit
        set pins, 1     [5]     ; stop bit: 6 ticks here + pull + set x = 8
.wrap

; Variant "uart_tx_framed": 1 instruction. The host library sends 10-bit frames
; (stop, data, start already in place), autopull threshold = 10. Any frame format
; (parity, 9-bit, 2 stop bits) then needs no new program, only a different threshold.
;       out pins, 1     [7]
