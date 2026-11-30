"""Runs every Phase 1 program on the model against a small stand-in for the outside world.

These are smoke tests of the programs and the model together. The independent
protocol checkers that share no code with the model come in Phase 4.
"""
import pathlib

from needs import needs_engines
from pioasic.asm import assemble_file
from pioasic.bench import Bench

PROGS = pathlib.Path(__file__).resolve().parents[1] / "docs" / "programs"


def setup(eng, name, clkdiv=None, pins=None, ctrl=None, poly=None, extra=()):
    """One engine running one program. Returns (bench, program)."""
    b = Bench()
    progs = assemble_file(PROGS / f"{name.split(':')[0]}.pasm")
    prog = next(p for p in progs if p.name == name.split(":")[-1])
    b.load(progs)
    b.cfg(eng, "CLKDIV", **(clkdiv or {}))
    b.cfg(eng, "PINS", side_cnt=prog.side_set, **(pins or {}))
    b.cfg(eng, "CTRL", wrap_bot=prog.wrap_bot, wrap_top=prog.wrap_top, **(ctrl or {}))
    if poly is not None:
        b.cfg(eng, "POLY", poly=poly)
    for text in extra:
        b.exec(eng, text, prog.side_set)
    b.start(eng, prog)
    return b, prog


def record(b, bit_of_uo=None, bit_of_line=None):
    trace = []
    prev = b.wire

    def w(bench, uo, line):
        if prev:
            prev(bench, uo, line)
        trace.append((uo >> bit_of_uo) & 1 if bit_of_uo is not None else (line >> bit_of_line) & 1)
    b.wire = w
    return trace


def uart_decode(trace, clk_per_bit):
    out, i = [], 1
    while i < len(trace) - 10 * clk_per_bit:
        if trace[i - 1] == 1 and trace[i] == 0:
            mid = i + clk_per_bit // 2
            bits = [trace[mid + k * clk_per_bit] for k in range(10)]
            assert bits[0] == 0 and bits[9] == 1, "framing"
            out.append(sum(bit << k for k, bit in enumerate(bits[1:9])))
            i = mid + 9 * clk_per_bit
        else:
            i += 1
    return out


def test_uart_tx():
    b, _ = setup(0, "uart_tx", clkdiv=dict(div_int=2), pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1),
                 ctrl=dict(out_right=1), extra=["set pins, 1"])
    trace = record(b, bit_of_uo=4)
    b.ctrl(run=1)
    b.push(0, 0xA5, 0x00, 0xFF, 0x3C)
    b.clk(16 * 10 * 5)
    assert uart_decode(trace, 16) == [0xA5, 0x00, 0xFF, 0x3C]


@needs_engines(2)
def test_uart_loopback():
    b = Bench()
    tx, rx = assemble_file(PROGS / "uart_tx.pasm")[0], None
    import pioasic.asm as A
    progs = A.assemble((PROGS / "uart_tx.pasm").read_text() .replace(".wrap_target", ".program tx\n.wrap_target", 1)
                       + "\n.program rx\n" + (PROGS / "uart_rx.pasm").read_text())
    tx, rx = progs
    b.load(progs)
    for e, p in ((0, tx), (1, rx)):
        b.cfg(e, "CLKDIV", div_int=3)
        b.cfg(e, "CTRL", wrap_bot=p.wrap_bot, wrap_top=p.wrap_top, out_right=1, in_right=1, jmp_pin=11)
        b.start(e, p)
    b.cfg(0, "PINS", set_base=12, set_cnt=1, out_base=12, out_cnt=1)
    b.cfg(1, "PINS", in_base=11)
    b.exec(0, "set pins, 1")
    b.wire = lambda bench, uo, line: bench._pin(3, (uo >> 4) & 1)   # TX pad -> RX pad
    b.clk(20)
    b.ctrl(run=3)
    data = [0x55, 0xA3, 0x00, 0xFF]
    got = []
    for d in data:
        b.push(0, d)
        b.clk(24 * 12)
        got += b.pop(1)
    assert got == data
    assert b.gstatus()["flags"] == 0


def spi_bench(name, inv=0):
    b, p = setup(0, f"spi:{name}", clkdiv=dict(div_int=4),
                 pins=dict(out_base=1, out_cnt=1, in_base=2, side_base=3, set_base=1, set_cnt=3),
                 ctrl=dict(autopull=1, autopush=1, pull_thresh=8, push_thresh=8), extra=["set pindirs, 5 side 0"])
    if inv:
        b.glb("PININV", inv=inv)
    return b


def test_spi_loopback_all_modes():
    for name, inv in (("spi_cpha0", 0), ("spi_cpha1", 0), ("spi_cpha0", 8), ("spi_cpha1", 8)):
        b = spi_bench(name, inv)
        b.wire = lambda bench, uo, line: setattr(bench, "ext", (bench.ext & ~4) | ((line >> 1 & 1) << 2))  # MOSI -> MISO
        b.ctrl(run=1)
        got = []
        for d in (0xA5, 0x3C, 0x81):
            b.push(0, d << 24)
            b.clk(400)
            got += b.pop(0)
        assert got == [0xA5, 0x3C, 0x81], (name, inv, got)


def test_spi_mode0_waveform():
    """Independent check: sample MOSI on every rising SCK edge seen on the pads."""
    b = spi_bench("spi_cpha0")
    seen, last = [], [0]

    def w(bench, uo, line):
        sck, mosi = line >> 3 & 1, line >> 1 & 1
        if sck and not last[0]:
            seen.append(mosi)
        last[0] = sck
    b.wire = w
    b.ctrl(run=1)
    b.push(0, 0xC5 << 24)
    b.clk(400)
    assert seen == [1, 1, 0, 0, 0, 1, 0, 1]


def test_ws2812():
    b, _ = setup(0, "ws2812", clkdiv=dict(div_int=2), pins=dict(side_base=10),
                 ctrl=dict(autopull=1, pull_thresh=24))
    trace = record(b, bit_of_uo=2)
    b.ctrl(run=1)
    b.push(0, 0xA50FF0 << 8)
    b.clk(2 * 10 * 30)
    highs, n = [], 0
    for v in trace:
        if v:
            n += 1
        elif n:
            highs.append(n)
            n = 0
    bits = [int(h > 9) for h in highs[:24]]          # 3 ticks = 6 clocks for 0, 7 ticks = 14 clocks for 1
    assert set(highs[:24]) == {6, 14}
    assert sum(bit << (23 - i) for i, bit in enumerate(bits)) == 0xA50FF0


class I2cTarget:
    """Behavioural I2C target on uio[3]=SDA, uio[2]=SCL: ACKs everything, returns `reply` on reads,
    and stretches the clock for `stretch` clocks after every byte."""

    def __init__(self, reply=0, stretch=0):
        self.reply, self.stretch = reply, stretch
        self.events, self.bits, self.psda, self.pscl = [], [], 1, 1
        self.pull_sda = self.hold = 0
        self.read = False
        self.nbyte = 0

    def __call__(self, b, uo, line):
        sda, scl = line >> 3 & 1, line >> 2 & 1
        if scl and self.pscl:
            if self.psda and not sda:
                self.events.append("S"); self.bits = []; self.nbyte = 0; self.read = False
            if sda and not self.psda:
                self.events.append("P")
        if scl and not self.pscl:
            self.bits.append(sda)
        if self.pscl and not scl:                    # falling SCL: decide what to drive next
            n = len(self.bits)
            self.pull_sda = 0
            if n == 8:
                byte = int("".join(map(str, self.bits)), 2)
                self.events.append(byte)
                if self.nbyte == 0:
                    self.read = bool(byte & 1)
                self.pull_sda = 0 if (self.read and self.nbyte) else 1   # ACK what the controller wrote
                self.hold = self.stretch
            elif n == 9:
                self.events.append("A" if self.bits[8] == 0 else "N")
                self.bits = []
                self.nbyte += 1
            if self.read and self.nbyte >= 1 and len(self.bits) < 8:
                self.pull_sda = 1 - (self.reply >> (7 - len(self.bits)) & 1)
        if self.hold:
            self.hold -= 1
        b.ext = 0xFF & ~(self.pull_sda << 3) & ~((1 if self.hold else 0) << 2)
        self.psda, self.pscl = sda, scl


def i2c_word(data, ack=1, stop=0, restart=0):
    return data << 24 | ack << 23 | stop << 22 | restart << 21


def i2c_bench(target):
    b, _ = setup(0, "i2c", clkdiv=dict(div_int=4), pins=dict(set_base=3, set_cnt=1, out_base=3, out_cnt=1, in_base=3, side_base=2))
    b.glb("PINOD", od=0b1100)
    b.cfg(0, "PINS", side_cnt=1, set_base=2, set_cnt=2, out_base=3, out_cnt=1, in_base=3, side_base=2)
    b.exec(0, "set pins, 3 side 1", 1)
    b.exec(0, "set pindirs, 3 side 1", 1)
    b.cfg(0, "PINS", side_cnt=1, set_base=3, set_cnt=1, out_base=3, out_cnt=1, in_base=3, side_base=2)
    b.wire = target
    b.ctrl(run=1)
    return b


def test_i2c_write_with_stretching():
    t = I2cTarget(stretch=37)
    b = i2c_bench(t)
    b.push(0, i2c_word(0xA0), i2c_word(0x5C, stop=1))
    b.clk(3000)
    assert t.events == ["S", 0xA0, "A", 0x5C, "A", "P"]
    assert b.pop(0, 2) == [0xA0 << 1 | 0, 0x5C << 1 | 0]


def test_i2c_read_with_repeated_start():
    t = I2cTarget(reply=0x96)
    b = i2c_bench(t)
    b.push(0, i2c_word(0xA0, restart=1), i2c_word(0xA1), i2c_word(0xFF, ack=1, stop=1))
    b.clk(4000)
    assert t.events == ["S", 0xA0, "A", "S", 0xA1, "A", 0x96, "N", "P"]
    assert b.pop(0, 3)[2] == 0x96 << 1 | 1


def ps2_send(b, bits, half=30, stop_after=None):
    """Drive DATA = uio[0], CLK = uio[1] as a PS/2 device would."""
    for i, bit in enumerate(bits):
        if stop_after is not None and i == stop_after:
            break
        b.ext = (b.ext & ~1) | bit
        b.clk(half // 2)
        b.ext &= ~2
        b.clk(half)
        b.ext |= 2
        b.clk(half - half // 2)
    b.ext |= 3


def ps2_frame(byte, bad_parity=False):
    data = [byte >> i & 1 for i in range(8)]
    parity = 1 - (sum(data) & 1)
    return [0] + data + [parity ^ int(bad_parity), 1]


def test_ps2_rx():
    b, _ = setup(0, "ps2_rx", clkdiv=dict(div_int=2), pins=dict(in_base=0, in_cnt=2), ctrl=dict(in_right=1))
    b.ctrl(run=1)
    b.clk(20)
    for byte in (0x1C, 0xF0, 0xAA):
        ps2_send(b, ps2_frame(byte))
        b.clk(100)
        word = b.pop(0)[0]
        assert word >> 1 & 0xFF == byte and word & 1 == 0 and word >> 10 == 1
    assert b.gstatus()["flags"] == 0
    ps2_send(b, ps2_frame(0x55, bad_parity=True))
    b.clk(100)
    assert b.gstatus()["flags"] == 2          # parity error raised flag 1


def test_ps2_resync_after_stalled_clock():
    b, _ = setup(0, "ps2_rx", clkdiv=dict(div_int=2), pins=dict(in_base=0, in_cnt=2), ctrl=dict(in_right=1))
    b.ctrl(run=1)
    b.clk(20)
    ps2_send(b, ps2_frame(0xFF), stop_after=5)   # device gives up mid-frame
    b.clk(2 * 200 + 50)                          # longer than the 200-tick watchdog
    ps2_send(b, ps2_frame(0x2A))
    b.clk(100)
    assert b.status(0)["rx_level"] == 1
    assert b.pop(0)[0] >> 1 & 0xFF == 0x2A


def test_jtag_loopback():
    b, _ = setup(0, "jtag", clkdiv=dict(div_int=4),
                 pins=dict(out_base=0, out_cnt=2, in_base=2, side_base=3, set_base=0, set_cnt=4),
                 ctrl=dict(out_right=1), extra=["set pindirs, 11 side 0"])
    tck_edges = []
    last = [0]

    def w(bench, uo, line):
        bench.ext = (bench.ext & ~4) | ((line & 1) << 2)        # TDI -> TDO
        if line >> 3 & 1 and not last[0]:
            tck_edges.append((line >> 1 & 1, line & 1))         # (TMS, TDI) at each rising TCK
        last[0] = line >> 3 & 1
    b.wire = w
    b.ctrl(run=1)
    pairs = [(1, 0), (0, 1), (0, 1), (1, 0), (0, 1), (1, 1), (0, 0)]   # (TMS, TDI)
    word = len(pairs) - 1
    for i, (tms, tdi) in enumerate(pairs):
        word |= (tms << 1 | tdi) << (8 + 2 * i)
    b.push(0, word)
    b.clk(600)
    assert tck_edges == pairs
    assert b.pop(0)[0] == int("".join(str(tdi) for _, tdi in pairs), 2)


def usb_crc16(data):
    crc = 0xFFFF
    for byte in data:
        for i in range(8):
            crc = (crc >> 1) ^ 0xA001 if (crc ^ (byte >> i)) & 1 else crc >> 1
    return crc ^ 0xFFFF


def usb_packet_levels(pid, data, corrupt=False):
    """List of (D+, D-) per bit time for a low-speed packet, including sync, stuffing, CRC16 and EOP."""
    crc = usb_crc16(data) ^ int(corrupt)
    payload = [0x80, pid] + list(data) + [crc & 0xFF, crc >> 8]
    bits = [byte >> i & 1 for byte in payload for i in range(8)]
    stuffed, ones = [], 0
    for bit in bits:
        stuffed.append(bit)
        ones = ones + 1 if bit else 0
        if ones == 6:
            stuffed.append(0)
            ones = 0
    level, out = 0, []             # low speed: idle J is D+ = 0, D- = 1
    for bit in stuffed:
        if bit == 0:
            level ^= 1
        out.append((level, 1 - level))
    return out + [(0, 0), (0, 0), (0, 1)]


def usb_run(data, bit_clocks=24.0, corrupt=False):
    """Returns (bench, received bytes, crc register >> 16). The host drains the FIFO while the packet arrives."""
    b, _ = setup(0, "usb_ls_rx", pins=dict(in_base=0, in_cnt=2),
                 clkdiv=dict(run_len=6, crc_ones=1), ctrl=dict(in_right=1, autopush=1), poly=0x80050000)
    b.ext = 0xFE                    # idle: D+ low, D- high
    b.ctrl(run=1)
    b.clk(50)
    levels = usb_packet_levels(0xC3, data, corrupt)
    start = b.cycle

    def line(bench, uo, ln):
        i = int((bench.cycle - start) / bit_clocks)
        dp, dm = levels[i] if i < len(levels) else (0, 1)
        bench.ext = 0xFC | dm << 1 | dp
    b.wire = line
    words = []
    while b.cycle - start < (len(levels) + 5) * bit_clocks:
        if b.status(0)["rx_level"]:
            words += b.pop(0)
    while b.status(0)["rx_level"]:
        words += b.pop(0)
    nbits = (15 - words[-1]) & 0xFFFFFFFF
    stream = b"".join(w.to_bytes(4, "little") for w in words[:-3])
    if nbits % 32:
        stream += (words[-3] >> (32 - nbits % 32)).to_bytes(4, "little")[:nbits % 32 // 8]
    assert nbits % 8 == 0
    return b, list(stream), words[-2] >> 16


def test_usb_ls_rx_packet_with_stuffing():
    data = [0x00, 0xFF, 0xFF, 0x7E, 0x12, 0xFD, 0xFF, 0x80]     # long runs of ones force bit stuffing
    b, got, residue = usb_run(data)
    crc = usb_crc16(data)
    assert got == [0x80, 0xC3] + data + [crc & 0xFF, crc >> 8]
    assert residue == 0x800D                                      # CRC16 residue of a good packet
    assert b.gstatus()["flags"] == 4                              # end-of-packet flag


def test_usb_ls_rx_tolerates_clock_offset_and_flags_bad_crc():
    data = [0xDE, 0xAD, 0xBE, 0xEF, 0x01]
    for bit_clocks in (23.64, 24.36):                             # +/-1.5 %, the low-speed tolerance
        _, got, residue = usb_run(data, bit_clocks)
        assert got[2:7] == data and residue == 0x800D, bit_clocks
    _, got, residue = usb_run(data, corrupt=True)
    assert residue != 0x800D


# ---- CAN (written after the RTL freeze, program only) ----

def can_crc15(bits):
    crc = 0
    for b in bits:
        nxt = b ^ (crc >> 14 & 1)
        crc = (crc << 1) & 0x7FFF
        if nxt:
            crc ^= 0x4599
    return crc


def can_frame_levels(ident, data, corrupt_crc=False, stuff_error_at=None):
    """Line levels (1 = recessive) for one standard CAN frame, followed by an idle bus."""
    bits = [0] + [ident >> (10 - i) & 1 for i in range(11)] + [0, 0, 0] + [len(data) >> (3 - i) & 1 for i in range(4)]
    bits += [byte >> (7 - i) & 1 for byte in data for i in range(8)]
    crc = can_crc15(bits) ^ int(corrupt_crc)
    unstuffed = bits + [crc >> (14 - i) & 1 for i in range(15)]
    line, run, last = [], 0, None
    for b in unstuffed:                     # stuffing covers SOF to the end of the CRC field
        line.append(b)
        run = run + 1 if b == last else 1
        last = b
        if run == 5:
            line.append(1 - b)
            run, last = 1, 1 - b
    if stuff_error_at is not None:          # a sixth equal bit where the sender should have stuffed
        line[stuff_error_at] = line[stuff_error_at - 1]
    return unstuffed, line + [1] * 3 + [1] * 7 + [1] * 6   # CRC delimiter, ACK, ACK delimiter, EOF, gap


def can_run(frames, bit_clocks=72.0):
    """Send frames back to back; returns (bench, list of (bits, crc register)) decoded from the FIFO."""
    b, _ = setup(0, "can_rx", pins=dict(in_base=0, in_cnt=1),
                 ctrl=dict(in_right=1, autopush=1, pull_thresh=4), poly=0x4599 << 17)
    b.ctrl(run=1)
    b.clk(100)
    levels = [lv for f in frames for lv in f]
    start = b.cycle

    def line(bench, uo, ln):
        i = int((bench.cycle - start) / bit_clocks)
        bench.ext = 0xFE | (levels[i] if i < len(levels) else 1)
    b.wire = line
    words = []
    while b.cycle - start < (len(levels) + 2) * bit_clocks:
        if b.status(0)["rx_level"]:
            words += b.pop(0)
    while b.status(0)["rx_level"]:
        words += b.pop(0)
    return b, words


def can_decode(words):
    """Split the FIFO words into frames: full words, a partial word, then the CRC register."""
    out, i = [], 0
    while i < len(words):
        first = words[i]
        dlc = sum((first >> (15 + k) & 1) << (3 - k) for k in range(4))
        n = 19 + 8 * min(dlc, 8) + 15
        full, part = divmod(n, 32)
        bits = [w >> k & 1 for w in words[i:i + full] for k in range(32)]
        if part:
            bits += [words[i + full] >> (32 - part + k) & 1 for k in range(part)]
        out.append((bits, words[i + full + (1 if part else 0)]))
        i += full + (1 if part else 0) + 1
    return out


def test_can_rx_frames_with_stuffing():
    frames = [(0x000, [0x00, 0xFF, 0xFF]),     # long equal runs: many stuff bits, including after stuff bits
              (0x7FF, []),                     # DLC 0
              (0x123, [0xDE, 0xAD, 0xBE, 0xEF, 0x01, 0x02, 0x03, 0x04])]
    sent = [can_frame_levels(i, d) for i, d in frames]
    b, words = can_run([lv for _, lv in sent])
    got = can_decode(words)
    assert [bits for bits, _ in got] == [u for u, _ in sent]
    assert [crc for _, crc in got] == [0, 0, 0]
    assert b.gstatus()["flags"] == 4


def test_can_rx_clock_tolerance_bad_crc_and_stuff_error():
    good, line = can_frame_levels(0x2A5, [0x55, 0xAA])
    for bit_clocks in (70.9, 73.1):                     # +/-1.5 %
        _, words = can_run([line], bit_clocks)
        assert can_decode(words) == [(good, 0)], bit_clocks
    _, words = can_run([can_frame_levels(0x2A5, [0x55, 0xAA], corrupt_crc=True)[1]])
    assert can_decode(words)[0][1] != 0
    first_stuff = 5                                     # SOF and four ID zeros make five; the stuff bit is next
    b, _ = can_run([can_frame_levels(0x000, [0x00], stuff_error_at=first_stuff)[1]])
    assert b.gstatus()["flags"] & 2


# ---- USB low-speed transmit (written after the RTL freeze, program only) ----

def usb_tx_send(pid, data):
    """Send one packet from engine 0; return per-clock (D+, D-, driven) for the whole run."""
    b, _ = setup(0, "usb_ls_tx", pins=dict(set_base=0, set_cnt=2),
                 clkdiv=dict(run_len=6, crc_ones=1),
                 ctrl=dict(out_right=1, autopull=1), poly=0x8005 << 16)
    b.ctrl(run=1)
    trace = []
    b.wire = lambda bench, uo, line: trace.append((line & 1, line >> 1 & 1, bench.chip.pad_oe & 3))
    payload = bytes(data)
    words = [int.from_bytes(payload[i:i + 4].ljust(4, b"\0"), "little") for i in range(0, len(payload), 4)]
    b.push(0, 0x80 | pid << 8, 8 * len(data) - 1, *words)
    b.xfer([0xA0, 0x00, 0x01])               # FLAGS: set flag 0, the "go" signal
    b.clk(24 * (8 * (len(data) + 4) + 20) + 400)
    return b, trace


def usb_tx_decode(trace):
    """Independent decoder: NRZI, unstuffing and EOP from the sampled line only."""
    driven = [i for i, (_, _, oe) in enumerate(trace) if oe == 3]
    assert driven, "the bus was never driven"
    start, end = driven[0], driven[-1]
    states = [(dp, dm) for dp, dm, _ in trace]
    first_k = next(i for i in range(start, end) if states[i] == (1, 0))
    changes = [i for i in range(first_k + 1, end) if states[i] != states[i - 1]]
    assert all((c - first_k) % 24 == 0 for c in changes), "a line change is off the 24-clock bit grid"
    bits, prev, i = [], (0, 1), first_k + 12
    while states[i] != (0, 0):
        bits.append(int(states[i] == prev))
        prev = states[i]
        i += 24
    se0 = sum(1 for k in range(i - 12, i + 60) if states[k] == (0, 0))
    out, ones = [], 0
    for bit in bits:
        if ones == 6:
            assert bit == 0, "a stuffed bit must be 0"
            ones = 0
            continue
        out.append(bit)
        ones = ones + 1 if bit else 0
    assert len(out) % 8 == 0
    return bytes(sum(out[j + k] << k for k in range(8)) for j in range(0, len(out), 8)), se0, trace[end + 1][2]


def test_usb_ls_tx_packet():
    for data in ([0x01, 0x02, 0x03], [0xFF, 0xFF, 0x00, 0x7E, 0xFF, 0xFF, 0xFF, 0x80], [0x3F]):
        _, trace = usb_tx_send(0x4B, data)                # DATA1
        got, se0, oe_after = usb_tx_decode(trace)
        crc = usb_crc16(data)
        assert got == bytes([0x80, 0x4B] + data + [crc & 0xFF, crc >> 8]), (data, got)
        assert 46 <= se0 <= 50, se0                       # SE0 for two bit times
        assert oe_after == 0                              # bus released after EOP


def test_usb_ls_tx_into_rx_loopback():
    """The transmitter's recorded output, played into the receiver program. The two programs together
    are 77 instructions, more than the 64-word memory, so they run one after the other."""
    data = [0xC0, 0xFF, 0xEE, 0x12, 0xFF, 0xFF]
    _, trace = usb_tx_send(0x4B, data)
    levels = [(dp, dm) if oe == 3 else (0, 1) for dp, dm, oe in trace]   # undriven: the pull-up gives J
    b, _ = setup(0, "usb_ls_rx", pins=dict(in_base=0, in_cnt=2),
                 clkdiv=dict(run_len=6, crc_ones=1), ctrl=dict(in_right=1, autopush=1), poly=0x8005 << 16)
    b.ext = 0xFE
    b.ctrl(run=1)
    b.clk(50)
    start = b.cycle

    def line(bench, uo, ln):
        i = bench.cycle - start
        dp, dm = levels[i] if i < len(levels) else (0, 1)
        bench.ext = 0xFC | dm << 1 | dp
    b.wire = line
    got = []
    while b.cycle - start < len(levels) + 200:
        if b.status(0)["rx_level"]:
            got += b.pop(0)
    while b.status(0)["rx_level"]:
        got += b.pop(0)
    nbits = (15 - got[-1]) & 0xFFFFFFFF
    stream = b"".join(w.to_bytes(4, "little") for w in got[:-3])
    if nbits % 32:
        stream += (got[-3] >> (32 - nbits % 32)).to_bytes(4, "little")[:nbits % 32 // 8]
    crc = usb_crc16(data)
    assert list(stream) == [0x80, 0x4B] + data + [crc & 0xFF, crc >> 8]
    assert got[-2] >> 16 == 0x800D                       # the receiver's CRC check passes
