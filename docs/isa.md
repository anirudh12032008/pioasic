# Instruction set reference

*GENERATED from spec/isa.toml by tools/gen.py. Do not edit.*

Each instruction is 16 bits. In the patterns, `s` is the side-set/delay field and the other letters are the fields listed. A word that matches no pattern, or uses a value that is not listed, is illegal: the engine halts and sets its fault bit.

## Instructions

| Syntax | Pattern (bit 15 first) | Meaning |
|---|---|---|
| `jmp [cond,] label` | `00ccssssccaaaaaa` | Go to label if the condition holds. x-- and y-- test for non-zero, then always decrement. |
| `wait\|waitt 0\|1 pin\|gpio n` | `010tsssspq00iiii` | Stall until the pin equals pol. pin is relative to in_base, gpio is absolute. waitt also ends when the timer is 0. |
| `wait\|waitt 0\|1 flag n` | `010tssssp0100iii` | Stall until shared flag n equals pol. |
| `wait\|waitt change pin n` | `010tssss1011iiii` | Stall until the pin differs from its value on the first tick of this instruction (so at least 2 ticks). |
| `in src, n` | `0110ssssrrrnnnnn` | Shift n bits (1 to 32, encoded 0 for 32) from src into ISR. May autopush. |
| `out dst, n` | `0111ssssdddnnnnn` | Shift n bits out of OSR into dst. May autopull. |
| `push [iffull] [block\|noblock]` | `1000ssss0fb00000` | Move ISR to the RX FIFO and clear ISR. |
| `pull [ifempty] [block\|noblock]` | `1000ssss1fb00000` | Load OSR from the TX FIFO. A non-blocking pull from an empty FIFO loads X. |
| `mov dst, [~\|::]src` | `1001ssssdddoorrr` | Copy src to dst, optionally inverted (~) or bit-reversed (::). |
| `set dst, value` | `1010ssssdddvvvvv` | Write a 5-bit constant. tgl toggles the set pins whose bit is 1. |
| `timer value` | `1011ssssvvvvvvvv` | Load the timer with an 8-bit constant. It counts down once per tick and stops at 0. |
| `flag set\|clr\|tgl n` | `1100ssssoo000iii` | Change shared flag n. |
| `alu op dst, src` | `1101ssssoood0rrr` | dst = dst op src for add, sub, and, or, xor. shl and shr: dst = src shifted by 1. par: dst = parity of src. |
| `crc off\|in\|out [, init]` | `1110ssss00000itt` | Choose which shifts feed the CRC and run counter. init reloads the CRC register. |
| `run clr` | `1110ssss00100000` | Clear the run counter. |

## Operand values

- **cond**: `always` = 0, `!x` = 1, `x--` = 2, `!y` = 3, `y--` = 4, `x!=y` = 5, `pin` = 6, `!pin` = 7, `!osre` = 8, `tz` = 10, `!tz` = 11, `run` = 12, `txne` = 13
- **insrc**: `pins` = 0, `x` = 1, `y` = 2, `null` = 3, `ones` = 4, `crc` = 5, `t` = 6, `osr` = 7
- **outdst**: `pins` = 0, `x` = 1, `y` = 2, `null` = 3, `pindirs` = 4, `pc` = 5, `isr` = 6, `t` = 7
- **movdst**: `pins` = 0, `x` = 1, `y` = 2, `t` = 3, `crc` = 4, `pc` = 5, `isr` = 6, `osr` = 7
- **src**: `pins` = 0, `x` = 1, `y` = 2, `null` = 3, `t` = 4, `crc` = 5, `isr` = 6, `osr` = 7
- **movop**: `none` = 0, `inv` = 1, `rev` = 2
- **setdst**: `pins` = 0, `x` = 1, `y` = 2, `pindirs` = 3, `tgl` = 4
- **flagop**: `set` = 0, `clr` = 1, `tgl` = 2
- **aluop**: `add` = 0, `sub` = 1, `and` = 2, `or` = 3, `xor` = 4, `shl` = 5, `shr` = 6, `par` = 7
- **aludst**: `x` = 0, `y` = 1
- **tap**: `off` = 0, `in` = 1, `out` = 2

## Engine configuration registers

### CLKDIV (index 0)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 31:16 | `div_int` | 1 | Clocks per tick, integer part. 0 behaves as 1. |
| 15:8 | `div_frac` | 0 | Fractional part in 1/256. |
| 4 | `crc_ones` | 0 | CRC init value: 0 = zero, 1 = ones from bit 31 down to the lowest set bit of POLY (the CRC's own width). |
| 3 | `run_eq` | 0 | Run counter mode: 0 = count ones, 1 = count equal bits. |
| 2:0 | `run_len` | 0 | The run condition is true when the count reaches this. |

### PINS (index 1)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 31:29 | `side_cnt` | 0 | Side-set bits taken from the top of the side/delay field, 0 to 4. |
| 28:25 | `side_base` | 0 | First side-set pin. |
| 24:22 | `set_cnt` | 0 | Pins written by set, 0 to 5. |
| 21:18 | `set_base` | 0 | First set pin. |
| 17:13 | `out_cnt` | 0 | Pins written by out and mov, 0 to 16. |
| 12:9 | `out_base` | 0 | First out pin. |
| 8:4 | `in_cnt` | 16 | Pins read by in and mov, 0 to 16. |
| 3:0 | `in_base` | 0 | First in pin. Also the base for wait pin. |

### CTRL (index 2)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 29 | `out_right` | 0 | OSR shifts right (LSB first). |
| 28 | `in_right` | 0 | ISR shifts right (LSB first). |
| 27 | `autopull` | 0 | Refill OSR automatically at pull_thresh. |
| 26 | `autopush` | 0 | Push ISR automatically at push_thresh. |
| 25:21 | `pull_thresh` | 0 | Bits shifted out before OSR counts as empty. 0 means 32. |
| 20:16 | `push_thresh` | 0 | Bits shifted in before ISR counts as full. 0 means 32. |
| 15:12 | `jmp_pin` | 0 | Absolute pin tested by jmp pin. |
| 11:6 | `wrap_top` | 63 | After this address execution continues at wrap_bot. |
| 5:0 | `wrap_bot` | 0 | Wrap target. |

### POLY (index 3)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 31:0 | `poly` | 0 | CRC polynomial, left-aligned, MSB-first form. |


## Global registers

### PINOD (index 0)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 7:0 | `od` | 0 | Open-drain: the pin is driven only while its output value is 0. |

### PININV (index 1)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 15:0 | `inv` | 0 | Invert the pin in both directions. |

### IRQEN (index 2)

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 12 | `irq_fault` | 0 | Interrupt when any engine has faulted. |
| 11:8 | `irq_rxne` | 0 | Interrupt while engine n has RX data. |
| 7:0 | `irq_flags` | 0 | Interrupt while any enabled flag is set. |


## Status words (read only)

### STATUS

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 31 | `fault` | 0 | The engine met an illegal instruction and halted. |
| 30 | `exec_stall` | 0 | A host-injected instruction would have stalled and was dropped. |
| 29 | `txover` | 0 | The host pushed to a full TX FIFO; the word was dropped. |
| 28 | `rxover` | 0 | A non-blocking push met a full RX FIFO; the word was dropped. |
| 27 | `running` | 0 | The engine's run bit. |
| 21:16 | `pc` | 0 | Program counter. |
| 10:8 | `rx_level` | 0 | Words in the RX FIFO. |
| 2:0 | `tx_level` | 0 | Words in the TX FIFO. |

### GSTATUS

| Bits | Field | Reset | Meaning |
|---|---|---|---|
| 31:24 | `flags` | 0 | The shared flags. |
| 19:16 | `faults` | 0 | Fault bit of each engine. |
| 15:12 | `run` | 0 | Run bit of each engine. |
| 11:8 | `rx_ne` | 0 | RX FIFO not empty, per engine. |
| 3:0 | `tx_full` | 0 | TX FIFO full, per engine. |

## Host commands

SPI mode 0, MSB first, one command per chip-select frame. The first byte is `code << 4 | low nibble`. While it is clocked in, the chip returns `0x50`.

| Code | Name | Meaning |
|---|---|---|
| 1 | `WRITE_MEM` | Byte 2 = address. Then 2 bytes per instruction, high byte first; the address increments. |
| 2 | `WRITE_CFG` | Low nibble = register << 2 | engine. Then 4 bytes, MSB first. |
| 3 | `WRITE_GLB` | Low nibble = global register. Then 4 bytes. |
| 4 | `TX_PUSH` | Low nibble = engine. Every 4 bytes are pushed to its TX FIFO. |
| 5 | `RX_POP` | Low nibble = engine. Every 4 bytes read return one word from its RX FIFO (0 when empty). A word is removed only after its last bit is read. |
| 6 | `EXEC` | Low nibble = engine. 2 bytes: an instruction executed once, immediately. If it would stall it is dropped. |
| 7 | `STATUS` | Low nibble = engine. Read 4 bytes of engine status. |
| 8 | `GSTATUS` | Read 4 bytes of global status. |
| 9 | `CTRL` | 1 byte: [7:4] engines to reset, [3:0] engines that run. |
| 10 | `FLAGS` | 2 bytes: flags to clear, then flags to set. |
