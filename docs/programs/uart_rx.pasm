; UART receive, 8N1, with framing-error flag.  9 instructions.
; Config: tick = 8 per bit, in_base = RX pin, jmp_pin = RX pin, shift right.
.wrap_target
start:  wait 0 pin 0            ; falling edge of the start bit
        set x, 7        [10]    ; 12 ticks = 1.5 bits: lands mid-way through bit 0
bit:    in pins, 1
        jmp x--, bit    [6]     ; 8 ticks per bit
        jmp pin, good           ; middle of the stop bit: must be high
        flag set 0              ; framing error or break: tell the host
        wait 1 pin 0            ; wait for the line to go idle again
good:   in null, 24             ; right-justify the byte
        push noblock
.wrap
