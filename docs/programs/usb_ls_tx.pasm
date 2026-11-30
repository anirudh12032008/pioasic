; Low-speed USB transmit: NRZI encoding, bit stuffing, CRC16 for data packets, end of packet.
; Written after the RTL freeze (git tag rtl-freeze) as a program only.
;
; Config: set_base = D+, set_cnt 2 (so D- is the next pin), out shift right (LSB first), autopull 32,
;         in shift left (the phase counter below), run counter "count ones", run_len 6,
;         CRC polynomial 0x8005 << 16, initial value all ones, tick = clk (36 MHz: 24 ticks per bit).
; Host:   fill the TX FIFO, then set flag 0. FIFO words:
;           1. SYNC and PID in bits [15:0] (for example 0x4B80 for DATA1), not covered by the CRC
;           2. number of data bits - 1 (at least one data byte)
;           3. data, 32 bits per word, LSB first; keep the FIFO from running empty
;         Push the next packet only after this one has finished (the engine is back at `start`).
;         The engine appends the CRC16, sends SE0 for two bits and J for one, and releases the bus.
;
; Timing: every path is padded so each line change is exactly 24 ticks after the previous one.
; The comments give the tick of each instruction relative to the start of a bit (T).
.side_set 0
.wrap_target
start:  wait 1 flag 0               ; the host has filled the FIFO
        flag clr 0
        pull block                  ; SYNC and PID
        mov isr, null               ; phase: 0 = header, 1 = data, 3 = CRC
        crc out                     ; the run counter sees every bit, so stuffing covers the whole packet
        run clr
        set x, 15                   ; 16 header bits
        set pins, 2                 ; J: D+ low, D- high
        set pindirs, 3      [15]    ; drive the bus
bitloop: out y, 1                   ; T+0
        jmp !y, zero                ; T+1
        jmp x--, more       [1]     ; T+2  a 1 bit: no change on the line
        jmp phase_end               ; T+4
zero:   set tgl, 3                  ; T+2  a 0 bit: change the line (NRZI)
        jmp x--, more               ; T+3
        jmp phase_end               ; T+4
more:   jmp run, stuff      [15]    ; T+4  six ones sent: insert a stuffed 0
        jmp bitloop         [3]     ; T+20
more2:  jmp run, stuff      [5]     ; T+14 the same check, for the bit that ended a phase
        jmp bitloop         [3]     ; T+20
stuff:  nop                 [5]     ; T+20
        set tgl, 3          [15]    ; T+26 the stuffed 0
        run clr             [4]     ; T+42
        jmp bitloop                 ; T+47; the next bit starts at T+48
phase_end: mov y, isr               ; T+5
        in ones, 1                  ; T+6  next phase
        jmp y--, not_header         ; T+7
        pull block                  ; T+8  header done: the data bit count
        crc off                     ; T+9  so reading the count does not feed the run counter
        out x, 32                   ; T+10
        crc out, init               ; T+11 the CRC covers the data only
        jmp more2           [1]     ; T+12
not_header: jmp !y, data_done       ; T+8
        jmp run, last_stuff [15]    ; T+9  CRC sent: one stuffed bit may still be due
        nop                         ; T+25
eop:    set pins, 0         [15]    ; T+26 SE0 for two bits
        nop                 [15]
        nop                 [15]
        set pins, 2         [15]    ; J for one bit
        nop                 [7]
        set pindirs, 0              ; release the bus
        jmp start
data_done: mov y, ~crc              ; T+9
        mov osr, ::y                ; T+10 the inverted CRC, sent MSB of the register first
        set x, 15                   ; T+11 16 CRC bits
        jmp more2           [1]     ; T+12
last_stuff: nop                     ; T+25
        set tgl, 3          [15]    ; T+26
        nop                 [6]     ; T+42
        jmp eop                     ; T+49
.wrap
