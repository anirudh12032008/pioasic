"""Stand-ins for real devices, working purely on pin levels, one call per clock.

Nothing in this file imports the chip model, the assembler or the spec: a device only knows its
own protocol. They are the independent checkers of Phase 4 and the "virtual bench" of Phase 6.
"""


class UartMonitor:
    """Decodes 8N1 on one line and checks framing. `bytes` and `errors` collect the result."""

    def __init__(self, clk_per_bit):
        self.cpb, self.bytes, self.errors = clk_per_bit, [], []
        self.prev, self.t, self.bits = 1, None, []

    def step(self, level):
        if self.t is None:
            if self.prev == 1 and level == 0:
                self.t, self.bits = 0, []
        else:
            self.t += 1
            mid = self.t - self.cpb // 2
            if mid >= 0 and mid % self.cpb == 0:
                self.bits.append(level)
                if len(self.bits) == 10:
                    if self.bits[0] != 0 or self.bits[9] != 1:
                        self.errors.append("framing")
                    self.bytes.append(sum(b << i for i, b in enumerate(self.bits[1:9])))
                    self.t = None
        self.prev = level


class SpiFlash:
    """A small SPI NOR flash: 0x9F reads the JEDEC ID, 0x03 + 3 address bytes reads memory. Mode 0 or 3."""

    JEDEC = [0xEF, 0x40, 0x16]

    def __init__(self, memory):
        self.mem = memory
        self.psck, self.pcs = 0, 1
        self.miso = 1
        self._deselect()

    def _deselect(self):
        self.inbits, self.inbytes, self.outq = [], [], []

    def step(self, cs, sck, mosi):
        """Returns the level the flash puts on MISO."""
        if cs:
            if not self.pcs:
                self._deselect()
            self.miso = 1
        else:
            if sck and not self.psck:                       # rising edge: take a bit
                self.inbits.append(mosi)
                if len(self.inbits) == 8:
                    self.inbytes.append(int("".join(map(str, self.inbits)), 2))
                    self.inbits = []
                    self._byte()
            if self.psck and not sck:                       # falling edge: give a bit
                self.miso = self.outq.pop(0) if self.outq else 1
        self.psck, self.pcs = sck, cs
        return self.miso

    def _byte(self):
        b = self.inbytes
        if b[0] == 0x9F and len(b) <= 3:
            data = self.JEDEC[len(b) - 1]
        elif b[0] == 0x03 and len(b) >= 4:
            data = self.mem[(int.from_bytes(bytes(b[1:4]), "big") + len(b) - 4) % len(self.mem)]
        else:
            return
        self.outq = [data >> i & 1 for i in range(7, -1, -1)]


class I2cSensor:
    """An I2C target at one 7-bit address with a register pointer, like a temperature sensor.
    Write: first byte sets the pointer, later bytes store. Read: bytes from the pointer on.
    `stretch` holds SCL low for that many clocks after every byte. `log` records bus events."""

    def __init__(self, address, registers, stretch=0):
        self.addr, self.regs, self.stretch = address, registers, stretch
        self.log = []
        self.psda = self.pscl = 1
        self.bits, self.nbyte = [], 0
        self.active = self.reading = False
        self.ptr = 0
        self.sda_low = False
        self.hold = 0
        self.violations = []

    def step(self, sda, scl):
        """Returns (pull SDA low, pull SCL low)."""
        if scl and self.pscl and sda != self.psda:
            if not sda:
                self.log.append("S")
                self.bits, self.nbyte, self.active, self.reading = [], 0, False, False
            else:
                self.log.append("P")
                self.active = False
            if 0 < len(self.bits) < 9 and self.bits != [self.psda]:
                self.violations.append("SDA moved while SCL high inside a byte")
        if scl and not self.pscl:
            self.bits.append(sda)
        if self.pscl and not scl:
            self.sda_low = False
            n = len(self.bits)
            if n == 8:
                byte = int("".join(map(str, self.bits)), 2)
                self.log.append(byte)
                if self.nbyte == 0:
                    self.active, self.reading = (byte >> 1) == self.addr, bool(byte & 1)
                    self.sda_low = self.active
                elif self.active and not self.reading:
                    if self.nbyte == 1:
                        self.ptr = byte
                    else:
                        self.regs[self.ptr % len(self.regs)] = byte
                        self.ptr += 1
                    self.sda_low = True
                self.hold = self.stretch
            elif n == 9:
                self.log.append("A" if self.bits[8] == 0 else "N")
                if self.reading and self.nbyte >= 1 and self.bits[8] == 1:
                    self.active = False                     # controller sent NACK: stop sending
                self.bits = []
                self.nbyte += 1
            if self.active and self.reading and self.nbyte >= 1 and len(self.bits) < 8:
                value = self.regs[(self.ptr + self.nbyte - 1) % len(self.regs)]
                self.sda_low = not (value >> (7 - len(self.bits)) & 1)
        if self.hold:
            self.hold -= 1
        self.psda, self.pscl = sda, scl
        return self.sda_low, self.hold > 0


class Ws2812Strip:
    """Decodes the WS2812B waveform by pulse width in nanoseconds and checks the datasheet windows."""

    T0H, T1H, T0L, T1L = (250, 550), (650, 950), (700, 1000), (300, 600)

    def __init__(self, ns_per_clk):
        self.ns, self.prev, self.n = ns_per_clk, 0, 0
        self.bits, self.violations = [], []
        self.high = None

    def step(self, level):
        if level != self.prev:
            width = self.n * self.ns
            if self.prev == 1:
                self.high = width
            elif self.high is not None:
                self._bit(self.high, width)
            self.n = 0
        self.n += 1
        self.prev = level

    def _bit(self, high, low):
        if self.T0H[0] <= high <= self.T0H[1]:
            bit, window = 0, self.T0L
        elif self.T1H[0] <= high <= self.T1H[1]:
            bit, window = 1, self.T1L
        else:
            self.violations.append(f"high time {high:.0f} ns matches neither bit")
            return
        if not window[0] <= low <= window[1] and low < 50_000:   # a long low is the reset gap
            self.violations.append(f"low time {low:.0f} ns after a {bit}")
        self.bits.append(bit)

    def pixels(self):
        """Completed 24-bit colours. The last bit of a frame has no following edge, so it is not counted."""
        return [int("".join(map(str, self.bits[i:i + 24])), 2) for i in range(0, len(self.bits) - 23, 24)]


class JtagTap:
    """A JTAG device: the standard 16-state TAP controller, a 4-bit IR, IDCODE and BYPASS."""

    NEXT = {"TLR": ("RTI", "TLR"), "RTI": ("RTI", "SDS"), "SDS": ("CDR", "SIS"), "CDR": ("SDR", "E1D"),
            "SDR": ("SDR", "E1D"), "E1D": ("PDR", "UDR"), "PDR": ("PDR", "E2D"), "E2D": ("SDR", "UDR"),
            "UDR": ("RTI", "SDS"), "SIS": ("CIR", "TLR"), "CIR": ("SIR", "E1I"), "SIR": ("SIR", "E1I"),
            "E1I": ("PIR", "UIR"), "PIR": ("PIR", "E2I"), "E2I": ("SIR", "UIR"), "UIR": ("RTI", "SDS")}
    IDCODE_IR, BYPASS_IR = 0b0001, 0b1111

    def __init__(self, idcode):
        self.idcode, self.state, self.ir, self.sr, self.len = idcode, "TLR", self.IDCODE_IR, 0, 32
        self.ptck, self.tdo, self.visited = 0, 1, ["TLR"]

    def step(self, tck, tms, tdi):
        """Returns TDO."""
        if tck and not self.ptck:
            if self.state in ("SDR", "SIR"):
                self.sr = (self.sr >> 1) | (tdi << (self.len - 1))
            self.state = self.NEXT[self.state][tms]
            self.visited.append(self.state)
            if self.state == "TLR":
                self.ir = self.IDCODE_IR
            elif self.state == "CDR":
                self.sr, self.len = (self.idcode, 32) if self.ir == self.IDCODE_IR else (0, 1)
            elif self.state == "CIR":
                self.sr, self.len = 0b0001, 4
            elif self.state == "UIR":
                self.ir = self.sr & 0xF
        if self.ptck and not tck and self.state in ("SDR", "SIR"):
            self.tdo = self.sr & 1
        self.ptck = tck
        return self.tdo
