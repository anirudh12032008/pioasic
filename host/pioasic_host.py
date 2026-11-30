"""Host library for pioasic. Runs on MicroPython (the demo board's RP2350) and on CPython.

It talks to the chip through one function, `xfer(tx_bytes, nread) -> bytes`, which performs a
single chip-select-framed SPI transaction (mode 0, MSB first) and returns the `nread` bytes
clocked in after the `tx_bytes`. On the demo board, make one with `machine_spi_xfer` below.

State is lost whenever the design is deselected or reset, so call `Pioasic.reset()` and reload.
"""
from pioasic_tables import CMD, GREGS, JMP_ADDR_BITS, JMP_MASK, JMP_VALUE, PROGRAMS, REGS, SREGS


def _pack(table, name, fields):
    index, layout = table[name]
    value = 0
    for field, (lo, width, reset) in layout.items():
        v = fields.pop(field, reset)
        if not 0 <= v < (1 << width):
            raise ValueError("%s.%s = %d is out of range" % (name, field, v))
        value |= v << lo
    if fields:
        raise ValueError("%s has no field %s" % (name, sorted(fields)))
    return index, value


def _unpack(table, name, value):
    return {field: (value >> lo) & ((1 << width) - 1) for field, (lo, width, _) in table[name][1].items()}


class Pioasic:
    ID = 0x50

    def __init__(self, xfer):
        self._xfer = xfer
        self.origin = {}          # program name -> address it was loaded at
        self._next = 0

    def _cmd(self, name, low=0):
        return bytes([CMD[name] << 4 | low])

    # ---- chip level ----
    def reset(self):
        """Stop and reset all four engines and clear the flags. Programs and configuration stay."""
        self._xfer(self._cmd("CTRL") + bytes([0xF0]), 0)
        self._xfer(self._cmd("FLAGS") + bytes([0xFF, 0x00]), 0)

    def run(self, mask):
        """Set which engines run: bit n = engine n."""
        self._xfer(self._cmd("CTRL") + bytes([mask & 0xF]), 0)

    def gstatus(self):
        return _unpack(SREGS, "GSTATUS", int.from_bytes(self._xfer(self._cmd("GSTATUS"), 4), "big"))

    def flags(self, clear=0, set=0):
        self._xfer(self._cmd("FLAGS") + bytes([clear, set]), 0)

    def glb(self, name, **fields):
        index, value = _pack(GREGS, name, fields)
        self._xfer(self._cmd("WRITE_GLB", index) + value.to_bytes(4, "big"), 0)

    # ---- programs ----
    def load(self, name, words=None):
        """Load a program at the next free address and return that address.
        `name` is a key of PROGRAMS, or any label when `words` (assembled at address 0) is given."""
        words = list(words if words is not None else PROGRAMS[name][0])
        origin = self._next
        if origin + len(words) > 64:
            raise ValueError("program memory is full")
        data = bytearray()
        for w in words:
            if (w & JMP_MASK) == JMP_VALUE:
                w += origin                       # jump targets move with the program
            data += bytes([w >> 8, w & 0xFF])
        self._xfer(self._cmd("WRITE_MEM") + bytes([origin]) + bytes(data), 0)
        self.origin[name] = origin
        self._next += len(words)
        return origin

    def start(self, eng, name, clkdiv=None, pins=None, ctrl=None, poly=None):
        """Configure engine `eng` for a loaded program from PROGRAMS and point it at its first instruction.
        The engine starts executing when its bit is set with run()."""
        _, wrap_bot, wrap_top, side_set = PROGRAMS[name]
        origin = self.origin[name]
        self.cfg(eng, "CLKDIV", **(clkdiv or {}))
        self.cfg(eng, "PINS", side_cnt=side_set, **(pins or {}))
        self.cfg(eng, "CTRL", wrap_bot=origin + wrap_bot, wrap_top=origin + wrap_top, **(ctrl or {}))
        if poly is not None:
            self.cfg(eng, "POLY", poly=poly)
        self.exec(eng, JMP_VALUE | origin)

    # ---- one engine ----
    def cfg(self, eng, name, **fields):
        index, value = _pack(REGS, name, fields)
        self._xfer(self._cmd("WRITE_CFG", index << 2 | eng) + value.to_bytes(4, "big"), 0)

    def exec(self, eng, word):
        """Run one instruction word on the engine right now (see docs/isa.md)."""
        self._xfer(self._cmd("EXEC", eng) + bytes([word >> 8, word & 0xFF]), 0)

    def push(self, eng, *words):
        data = b"".join(w.to_bytes(4, "big") for w in words)
        self._xfer(self._cmd("TX_PUSH", eng) + data, 0)

    def pop(self, eng, n=1):
        raw = self._xfer(self._cmd("RX_POP", eng), 4 * n)
        return [int.from_bytes(raw[i:i + 4], "big") for i in range(0, 4 * n, 4)]

    def status(self, eng):
        return _unpack(SREGS, "STATUS", int.from_bytes(self._xfer(self._cmd("STATUS", eng), 4), "big"))

    def read(self, eng, n=1, tries=1000):
        """Pop `n` words, waiting for each to arrive."""
        out = []
        while len(out) < n:
            for _ in range(tries):
                if self.status(eng)["rx_level"]:
                    break
            else:
                raise OSError("engine %d produced no data" % eng)
            out += self.pop(eng)
        return out


def machine_spi_xfer(spi, cs):
    """Build the `xfer` function from a MicroPython machine.SPI and a chip-select machine.Pin.
    Keep SCK at or below one eighth of the chip clock (4.5 MHz at 36 MHz)."""
    def xfer(tx, nread):
        cs(0)
        spi.write(tx)
        rx = spi.read(nread, 0x00) if nread else b""
        cs(1)
        return rx
    return xfer
