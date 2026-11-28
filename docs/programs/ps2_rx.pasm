; PS/2 device-to-host receive (keyboard or mouse talking to us).  15 instructions.
; Config: in pin 0 = DATA, in pin 1 = CLK, shift right, tick = 10 us (divider 600).
; Frame: start(0), 8 data bits LSB first, odd parity, stop(1). The device drives CLK.
; Checks parity and framing in the engine, and resynchronises if the clock stops mid-frame.
.wrap_target
frame:  mov isr, null           ; drop any partial frame
        set x, 10               ; 11 bits
        wait 0 pin 1            ; first falling clock edge, no time limit
        jmp samp
bit:    timer 200               ; 2 ms watchdog (a PS/2 clock period is at most 100 us)
        waitt 0 pin 1           ; next falling edge, or the watchdog
        jmp tz, frame           ; clock stopped: start again
samp:   in pins, 1              ; DATA is valid on the falling edge
        wait 1 pin 1
        jmp x--, bit
        alu par x, isr          ; start + data + parity + stop must hold an even number of ones
        jmp !x, ok
        flag set 1              ; parity or framing error
ok:     in null, 21             ; right-justify the 11 bits
        push noblock
.wrap
