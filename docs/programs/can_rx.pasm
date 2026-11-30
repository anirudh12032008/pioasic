; CAN receive (classic CAN 2.0A, standard 11-bit identifier): bit timing recovery, bit
; unstuffing, stuff-error detection, frame length from the DLC field, and CRC-15.
; Written after the RTL freeze (git tag rtl-freeze) as a program only: no hardware was changed.
;
; Config: in pin 0 = CAN RX from a transceiver (dominant = 0), in_count 1, shift right (LSB of each
;         FIFO word = first bit received), autopush 32, pull_thresh 4 (see "runs" below),
;         CRC polynomial 0x4599 << 17 = 0x8B320000, initial value zero, tick = clk / divider so that
;         one bit = BIT ticks (500 kbit/s at 36 MHz: divider 1, BIT 72).
; Output: the destuffed frame from SOF to the last CRC bit, 32 bits per FIFO word, then the CRC
;         register (0 when the CRC is good). Flag 2 = frame received, flag 1 = stuff error.
;
; How it works:
;   - CAN is NRZ: the level is the bit. Like the USB receiver, "waitt change" ends on an edge or a
;     timeout. An edge gives a new bit and re-arms the timer for 1.5 bits (re-synchronisation);
;     a timeout gives the same bit again, sampled mid-bit.
;   - Runs: a run of equal bits is exactly the bits between two edges, so the number of timeouts
;     since the last edge (counted in the OSR's shift counter, which no other part of this program
;     uses) tells the run length. After 5 equal bits the sender inserts an opposite stuff bit, so an
;     edge after a run of 5 is a stuff bit: it is dropped, but it starts the next run, as CAN requires.
;     A sixth equal bit is a stuff error.
;   - Frame length: after the 19 header bits (SOF, ID, RTR, IDE, r0, DLC) the DLC is the last four
;     bits in the ISR; it sets how many data bits follow. Then 15 CRC bits.
.define BIT     72                 ; ticks per bit
.define T_SOF   BIT * 3 / 2 - 7    ; timeouts land mid-bit; each constant subtracts the ticks spent
.define T_EDGE  BIT * 3 / 2 - 5    ; on its own path before the timer is loaded
.define T_STUFF BIT * 3 / 2 - 4
.define T_ONE   BIT - 5
.side_set 0
.wrap_target
idle:   wait 0 pin 0                ; start of frame: the first dominant edge (hard sync)
        mov isr, null
        crc in, init                ; the CRC covers SOF to the end of the data field
        set y, 18                   ; 19 header bits
        set x, 2                    ; phase: 2 = header, 1 = data, 0 = CRC
        mov osr, null               ; run length so far: 1 bit (no timeouts yet)
        in pins, 1                  ; SOF
        timer T_SOF
        jmp count
edge:   jmp !osre, data             ; fewer than 4 timeouts since the previous edge: a data bit
        mov osr, null               ; run of 5 ended: this bit is a stuff bit. Dropped, starts a run
        timer T_STUFF
        jmp look
data:   mov osr, null
        in pins, 1                  ; the level after the edge is the bit
        timer T_EDGE
        jmp count
look:   waitt change pin 0
        jmp !tz, edge
        jmp !osre, same             ; timeout: one more equal bit, unless that makes six
        jmp stuff_err
same:   out null, 1                 ; count the timeout
        in pins, 1
        timer T_ONE
count:  jmp y--, look               ; more bits in this phase
        jmp x--, not_crc            ; phase over. x was 0: the CRC field is complete
        crc off
        push                        ; the last, partly filled word (its bits are at the top)
        mov isr, crc                ; CRC register: 0 when the frame is good
        push
        flag set 2                  ; frame received: interrupt the host
        jmp bus_idle
not_crc: jmp x--, header_done       ; x was 2: the header is complete. x was 1: the data is complete
to_crc: set y, 14                   ; 15 CRC bits
        set x, 0
        jmp look
header_done: mov x, ::isr           ; reversed, so the last four bits received are x[3:0] = DLC
        set y, 15
        alu and x, y
        alu shl x, x
        alu shl x, x
        alu shl x, x                ; x = 8 * DLC data bits
        jmp !x, to_crc              ; DLC 0: no data field
        mov y, x
        jmp y--, dec                ; y = 8 * DLC - 1 (dec is the next instruction)
dec:    set x, 1
        jmp look
stuff_err: flag set 1
bus_idle: set y, 9                  ; wait for 10 recessive bit times (ACK delimiter, EOF, gap)
idle_bit: timer BIT - 2
        waitt 0 pin 0               ; a dominant level before the timer runs out: start counting again
        jmp !tz, bus_idle
        jmp y--, idle_bit
.wrap
