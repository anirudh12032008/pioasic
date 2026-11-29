# GENERATED from spec/isa.toml by tools/gen.py. Do not edit.
# Constants for host/pioasic_host.py, plus every example program already assembled.

CMD = {'WRITE_MEM': 1, 'WRITE_CFG': 2, 'WRITE_GLB': 3, 'TX_PUSH': 4, 'RX_POP': 5, 'EXEC': 6, 'STATUS': 7, 'GSTATUS': 8, 'CTRL': 9, 'FLAGS': 10}

REGS = {
    'CLKDIV': (0, {'div_int': (16, 16, 1), 'div_frac': (8, 8, 0), 'crc_ones': (4, 1, 0), 'run_eq': (3, 1, 0), 'run_len': (0, 3, 0)}),
    'PINS': (1, {'side_cnt': (29, 3, 0), 'side_base': (25, 4, 0), 'set_cnt': (22, 3, 0), 'set_base': (18, 4, 0), 'out_cnt': (13, 5, 0), 'out_base': (9, 4, 0), 'in_cnt': (4, 5, 16), 'in_base': (0, 4, 0)}),
    'CTRL': (2, {'out_right': (29, 1, 0), 'in_right': (28, 1, 0), 'autopull': (27, 1, 0), 'autopush': (26, 1, 0), 'pull_thresh': (21, 5, 0), 'push_thresh': (16, 5, 0), 'jmp_pin': (12, 4, 0), 'wrap_top': (6, 6, 63), 'wrap_bot': (0, 6, 0)}),
    'POLY': (3, {'poly': (0, 32, 0)}),
}

GREGS = {
    'PINOD': (0, {'od': (0, 8, 0)}),
    'PININV': (1, {'inv': (0, 16, 0)}),
    'IRQEN': (2, {'irq_fault': (12, 1, 0), 'irq_rxne': (8, 4, 0), 'irq_flags': (0, 8, 0)}),
}

SREGS = {
    'STATUS': (0, {'fault': (31, 1, 0), 'exec_stall': (30, 1, 0), 'txover': (29, 1, 0), 'rxover': (28, 1, 0), 'running': (27, 1, 0), 'pc': (16, 6, 0), 'rx_level': (8, 3, 0), 'tx_level': (0, 3, 0)}),
    'GSTATUS': (0, {'flags': (24, 8, 0), 'faults': (16, 4, 0), 'run': (12, 4, 0), 'rx_ne': (8, 4, 0), 'tx_full': (0, 4, 0)}),
}

# a word w is a jump when (w & JMP_MASK) == JMP_VALUE; its target is the low JMP_ADDR_BITS bits
JMP_MASK = 0xc000
JMP_VALUE = 0x0000
JMP_ADDR_BITS = 6

# name: (words assembled at address 0, wrap_bot, wrap_top, side-set bits)
PROGRAMS = {
    'i2c': ([34976, 43776, 41032, 29441, 18575, 26881, 4099, 32768, 28705, 77, 41728, 19087, 43777, 28705, 32928, 66, 41729, 19087, 2049], 0, 12, 1),
    'jtag': ([32928, 28712, 28930, 26881, 130, 32768], 0, 5, 1),
    'ps2_rx': ([37059, 41002, 16385, 7, 45256, 20481, 8320, 24577, 16513, 132, 53478, 77, 49153, 24693, 32768], 0, 14, 0),
    'spi_cpha0': ([28929, 26881], 0, 1, 1),
    'spi_cpha1': ([28705, 39169, 24577], 0, 2, 1),
    'uart_rx': ([16384, 43559, 24577, 1666, 4231, 49152, 16512, 24696, 32768], 0, 8, 0),
    'uart_tx': ([32928, 40999, 42752, 28673, 1667, 42241], 0, 5, 0),
    'usb_ls_rx': ([16512, 41039, 57348, 14098, 36896, 85, 24673, 45100, 15, 20656, 8387, 36896, 85, 24705, 45090, 4105, 57345, 9, 57376, 45102, 9, 32800, 37061, 32800, 37058, 32800, 49154, 16513], 0, 27, 0),
    'ws2812': ([29217, 2627, 2816, 37698], 0, 3, 1),
}
