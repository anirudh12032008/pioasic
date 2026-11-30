; Low-speed USB receive: clock recovery, NRZI decode, bit unstuffing, CRC16, end of packet.
; 28 instructions. No protocol-specific hardware: it uses the timer, the run counter and the CRC.
; Config: tick = clk (36 MHz, exactly 24 ticks per 1.5 Mbit/s bit), in pin 0 = D+, in pin 1 = D-,
;         in_count 2, shift right, autopush 32 (4 bytes per FIFO word), run counter = "count ones", threshold 6,
;         CRC polynomial 0x8005, initial value all ones, tap on IN.
; Idea: in NRZI a transition means 0 and "no transition for one bit time" means 1.
;   - "waitt change" ends on a D+ edge or when the timer runs out, whichever is first.
;   - An edge re-arms the timer for 1.5 bits, which is the clock recovery: every edge resyncs.
;   - A timeout means a 1 bit; the timer is re-armed for exactly one more bit.
;   - After six 1 bits the next edge is a stuffed 0, which is dropped.
; The timer values are the bit times minus the ticks spent on each path, so they follow from BIT.
; For another clock, change BIT to clk / 1.5 MHz (it must be an even whole number of at least 18).
.define BIT     24             ; clocks per bit: 36 MHz / 1.5 MHz
.define T_EDGE  BIT * 3 / 2 - 16   ; timeout lands 1.5 bits after the edge
.define T_STUFF BIT * 3 / 2 - 14   ; the same point, on the shorter unstuff path
.define T_ONE   BIT - 6            ; timeout lands 1 bit after the previous one
.side_set 0
.wrap_target
idle:   wait 1 pin 0            ; start of packet: idle J -> K, D+ rises
        set y, 15               ; the 8 sync bits and 8 PID bits are not covered by the CRC
        crc off, init
edge:   jmp run, unstuff   [7]  ; six ones came before this edge: it is a stuffed bit.
                                ; The delay lets the slow low-speed edges settle before SE0 is tested.
        mov x, pins             ; x = {D-, D+}
        jmp !x, eop             ; both low = SE0 = end of packet
        in null, 1              ; transition = 0 bit
        timer T_EDGE
        jmp count
look:   waitt change pin 0
        jmp !tz, edge
        mov x, pins
        jmp !x, eop             ; J -> SE0 does not move D+, so check here too
        in ones, 1              ; a whole bit time without a transition = 1 bit
        timer T_ONE
count:  jmp y--, look           ; still inside sync + PID (afterwards y wraps and this always jumps)
        crc in                  ; reached exactly once: from here every data bit feeds the CRC
        jmp look
unstuff: run clr                ; the stuffed bit is neither stored nor fed to the CRC
        timer T_STUFF
        jmp look
eop:    push                    ; the last, partly filled word (bits sit at the top)
        mov isr, crc            ; CRC16 register after data + received CRC: 0x800D when good
        push        
        mov isr, y              ; 15 - y = number of bits received, so the host knows the length
        push        
        flag set 2              ; end of packet: interrupt the host
        wait 1 pin 1            ; wait for the bus to return to idle (D- high)
.wrap
