"""Test bench around the model: clocking, pin wiring and a bit-banged SPI host."""
from .asm import assemble, assemble_file, image
from .model import Chip
from .spec import SPEC

HALF = 4  # default clocks per half SCK period (SCK = clk/8). Writes work down to 2; reads need 3 or more.


class Bench:
    recording = None     # set to a list to make every new bench record its trace into it

    def __init__(self, half=HALF):
        self.half = half
        self.chip = Chip()
        self.ui = 0b100          # CS high
        self.ext = 0xFF          # what the outside world puts on uio (pull-ups by default)
        self.wire = None         # optional callback(bench, uo, line) run every clock
        self.cycle = 0
        self.uo = self.line = 0
        self.trace = [] if Bench.recording is not None else None   # per clock: inputs, pads, internal state
        if self.trace is not None:
            Bench.recording.append(self.trace)

    def clk(self, n=1):
        for _ in range(n):
            uo, out, oe = self.chip.outputs()
            line = (out & oe) | (self.ext & ~oe & 0xFF)
            self.uo, self.line = uo, line
            if self.wire:
                self.wire(self, uo, line)
                line = (out & oe) | (self.ext & ~oe & 0xFF)
            if self.trace is not None:
                c = self.chip
                eng = tuple((e.pc, e.x, e.y, e.isr, e.osr, e.t, e.crc, e.icnt, e.ocnt, e.dly, len(e.tx), len(e.rx),
                             int(e.fault), e.run, e.last, ("off", "in", "out").index(e.tap), int(e.chg_wait),
                             e.chg_ref, int(e.exec_stall), int(e.txover), int(e.rxover), e.div_cnt, e.div_frac)
                            for e in c.eng) + ((0,) * 23,) * (4 - len(c.eng))
                self.trace.append((self.ui, line, uo, out, oe, c.flags, c.out_r, c.dir_r, c.run, eng))
            self.chip.step(self.ui, line)
            self.cycle += 1

    def _pin(self, bit, val):
        self.ui = (self.ui & ~(1 << bit)) | (val << bit)

    def xfer(self, tx, nread=0):
        """One CS-framed transaction. Returns the bytes read after the tx bytes."""
        self._pin(2, 0)
        self.clk(self.half)
        got = []
        for byte in list(tx) + [0] * nread:
            r = 0
            for i in range(7, -1, -1):
                self._pin(1, (byte >> i) & 1)
                self._pin(0, 0)
                self.clk(self.half)
                r = (r << 1) | (self.uo & 1)
                self._pin(0, 1)
                self.clk(self.half)
            got.append(r)
        self._pin(0, 0)
        self.clk(self.half)
        self._pin(2, 1)
        self.clk(self.half)
        return got[len(tx):], got[:len(tx)]

    def _cmd(self, name, low=0):
        return (SPEC.cmds[name] << 4) | low

    def load(self, progs):
        mem = image(progs)
        self.xfer([self._cmd("WRITE_MEM"), 0] + [b for w in mem for b in (w >> 8, w & 255)])

    def cfg(self, eng, reg, **fields):
        v = SPEC.reg_pack(reg, **fields)
        self.xfer([self._cmd("WRITE_CFG", SPEC.regs[reg]["index"] << 2 | eng)] + list(v.to_bytes(4, "big")))

    def glb(self, reg, **fields):
        v = SPEC.reg_pack(reg, SPEC.gregs, **fields)
        self.xfer([self._cmd("WRITE_GLB", SPEC.gregs[reg]["index"])] + list(v.to_bytes(4, "big")))

    def push(self, eng, *words):
        self.xfer([self._cmd("TX_PUSH", eng)] + [b for w in words for b in w.to_bytes(4, "big")])

    def pop(self, eng, n=1):
        rd, _ = self.xfer([self._cmd("RX_POP", eng)], 4 * n)
        return [int.from_bytes(bytes(rd[i:i + 4]), "big") for i in range(0, 4 * n, 4)]

    def status(self, eng):
        rd, _ = self.xfer([self._cmd("STATUS", eng)], 4)
        return SPEC.reg_fields("STATUS", int.from_bytes(bytes(rd), "big"), SPEC.sregs)

    def gstatus(self):
        rd, _ = self.xfer([self._cmd("GSTATUS")], 4)
        return SPEC.reg_fields("GSTATUS", int.from_bytes(bytes(rd), "big"), SPEC.sregs)

    def exec(self, eng, text, side_set=0):
        w = assemble(f".side_set {side_set}\n{text}")[0].words[0]
        self.xfer([self._cmd("EXEC", eng), w >> 8, w & 255])

    def ctrl(self, run=0, reset=0):
        self.xfer([self._cmd("CTRL"), reset << 4 | run])

    def start(self, eng, prog):
        """Point an engine at a program: wrap bounds and a jump to its first instruction."""
        self.exec(eng, f"jmp {prog.origin}")
