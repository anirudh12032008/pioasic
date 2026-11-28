; I2C controller with clock stretching, 100 and 400 kHz.  19 instructions.
; Config: SDA and SCL are open-drain pins (pin config, so writing 1 releases the line).
;         set_base = out_base = in_base = SDA, SCL = in pin 15 (the pin below SDA, as on the Tiny Tapeout I2C Pmod), side_base = SCL (1 side bit),
;         shift left, no autopull, tick = 9 per SCL period
;         (100 kHz: divider 66 + 171/256; 400 kHz: divider 16 + 171/256).
; One FIFO word per byte, MSB first:
;   [31:24] data (0xFF when reading)   [23] ACK slot (1 = release; 0 = we ACK a read)
;   [22] STOP after this byte          [21] repeated START after this byte
; Each byte pushes 9 bits back: the 8 bits seen on SDA and the ACK bit (0 = ACK).
; SCL is low for 5 ticks and high for at least 3, which meets the 400 kHz minimums
; (1.39 us low, 0.83 us high). Every SCL rise waits for the line to really be high,
; so a target may stretch the clock on any bit.
.side_set 1
.wrap_target
idle:   pull block        side 1      ; bus idle: SDA and SCL released
start:  set pins, 0       side 1 [3]  ; START: SDA falls while SCL is high
byte:   set y, 8          side 0      ; 9 bits; SCL low
bit:    out pins, 1       side 0 [3]  ; put the bit on SDA while SCL is low
        wait 1 pin 15     side 1      ; release SCL and wait until it is high (stretching)
        in pins, 1        side 1 [1]  ; sample SDA
        jmp y--, bit      side 0      ; SCL low
        push noblock      side 0      ; 8 data bits + ACK bit to the host
        out x, 1          side 0      ; STOP flag
        jmp !x, nostop    side 0
        set pins, 0       side 0 [3]  ; SDA low while SCL is low
        wait 1 pin 15     side 1 [2]  ; SCL high, then the STOP setup time
        set pins, 1       side 1 [3]  ; STOP: SDA rises while SCL is high
.wrap                                 ; back to idle
nostop: out x, 1          side 0      ; repeated-START flag
        pull block        side 0      ; hold SCL low until the host sends the next byte
        jmp !x, byte      side 0
        set pins, 1       side 0 [3]  ; SDA high while SCL is low
        wait 1 pin 15     side 1 [2]  ; SCL high
        jmp start         side 1
