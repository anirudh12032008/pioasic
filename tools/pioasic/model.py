"""Cycle-accurate model of the whole chip.

One call to Chip.step() is one rising clock edge. Everything is computed from
the register values before the edge and committed together, exactly as the RTL
does. Chip.outputs() returns the pad registers as they are between edges.

Pin numbering inside the chip: P0-P7 are uio[0..7]; P8-P15 read ui_in[0..7]
and drive uo_out[0..7] (uo_out[0] and [1] belong to the host interface).
"""
from .spec import SPEC

M32 = 0xFFFFFFFF
FIFO_DEPTH = 4
NENG = SPEC.engines   # engines built; the host interface always addresses four slots
ID_BYTE = 0x50


def mask(n):
    return (1 << n) - 1


def place(base, count, value):
    """(mask16, value16) for `count` pins starting at `base`, wrapping after pin 15."""
    m = v = 0
    for i in range(count):
        pin = (base + i) & 15
        m |= 1 << pin
        v |= ((value >> i) & 1) << pin
    return m, v


def rev32(v):
    return int(f"{v:032b}"[::-1], 2)


class Engine:
    def __init__(self):
        self.cfg = {r: SPEC.reg_fields(r, SPEC.reg_reset(r)) for r in SPEC.regs}
        self.reset()

    def reset(self):
        self.pc = self.x = self.y = self.isr = self.osr = 0
        self.icnt, self.ocnt = 0, 32
        self.t = self.crc = self.run = self.last = self.dly = 0
        self.tap = "off"
        self.chg_wait, self.chg_ref = False, 0
        self.fault = self.exec_stall = self.txover = self.rxover = False
        self.div_cnt, self.div_frac = 1, 0
        self.tx, self.rx = [], []
        self.t_written = False

    def c(self, name):
        for fields in self.cfg.values():
            if name in fields:
                return fields[name]
        raise KeyError(name)


class Chip:
    def __init__(self):
        self.mem = [0xF000] * 64
        self.eng = [Engine() for _ in range(NENG)]
        self.flags = 0
        self.run = 0
        self.out_r = self.dir_r = 0            # logical pin output value and direction
        self.pad_out = self.pad_oe = 0         # pad registers, 16 bits (P0..P15)
        self.pad_miso = self.pad_irq = 0
        self.s1 = self.s2 = 0                  # input synchroniser, 16 bits
        self.glb = {r: SPEC.reg_fields(r, SPEC.reg_reset(r, SPEC.gregs), SPEC.gregs) for r in SPEC.gregs}
        # host SPI
        self.sck_q, self.cs_q, self.mosi_q = [0, 0, 0], [1, 1, 1], [0, 0]
        self.h_sh = self.h_bit = self.h_cnt = self.h_cmd = self.h_addr = self.h_acc = 0
        self.h_got_addr = False
        self.h_so = ID_BYTE << 24
        self.cov = None                        # optional pioasic.coverage.Coverage

    # ---- outputs between clock edges ----
    def outputs(self):
        """(uo_out, uio_out, uio_oe)"""
        uo = ((self.pad_out >> 8) & 0xFC) | (self.pad_irq << 1) | self.pad_miso
        return uo, self.pad_out & 0xFF, self.pad_oe & 0xFF

    def g(self, name):
        for fields in self.glb.values():
            if name in fields:
                return fields[name]
        raise KeyError(name)

    def status(self, n):
        if n >= NENG:
            return 0
        e = self.eng[n]
        return SPEC.reg_pack("STATUS", SPEC.sregs, fault=int(e.fault), exec_stall=int(e.exec_stall),
                             txover=int(e.txover), rxover=int(e.rxover), running=(self.run >> n) & 1,
                             pc=e.pc, rx_level=len(e.rx), tx_level=len(e.tx))

    def gstatus(self):
        bits = lambda f: sum(int(f(e)) << i for i, e in enumerate(self.eng))
        return SPEC.reg_pack("GSTATUS", SPEC.sregs, flags=self.flags, faults=bits(lambda e: e.fault), run=self.run,
                             rx_ne=bits(lambda e: len(e.rx) > 0), tx_full=bits(lambda e: len(e.tx) == FIFO_DEPTH))

    # ---- one clock edge ----
    def step(self, ui_in, uio_in):
        pins = (self.s2 ^ self.g("inv")) & 0xFFFF
        host = self._host(ui_in)

        # pad registers load from the values before this edge
        inv, od = self.g("inv"), self.g("od")
        pad_out = self.out_r ^ inv
        pad_oe = self.dir_r & ~(od & self.out_r) & 0xFF
        irq = bool(self.flags & self.g("irq_flags")) or bool(self.gstatus() >> 8 & 0xF & self.g("irq_rxne")) \
            or bool(self.g("irq_fault") and any(e.fault for e in self.eng))
        pad_miso = (self.h_so >> 31) & 1
        if "so" in host:
            self.h_so = host["so"]

        # engines, all reading the state before the edge
        act = {"out": self.out_r, "dir": self.dir_r, "flags": self.flags}
        tx_len = [len(e.tx) for e in self.eng]
        rx_len = [len(e.rx) for e in self.eng]
        for n, e in enumerate(self.eng):
            self._engine(n, e, pins, host, act, tx_len[n], rx_len[n])
        if self.cov is not None:
            self.cov.clock(self, host, tx_len, rx_len)
        # host FIFO access uses the levels before the edge
        for n, e in enumerate(self.eng):
            if host.get("push", (None,))[0] == n:
                if tx_len[n] == FIFO_DEPTH:
                    e.txover = True
                else:
                    e.tx.append(host["push"][1])
            if host.get("pop") == n and rx_len[n]:
                e.rx.pop(0)
        if "mem" in host:
            self.mem[host["mem"][0]] = host["mem"][1]
        if "cfg" in host and host["cfg"][0] < NENG:
            n, r, v = host["cfg"]
            name = next(k for k, d in SPEC.regs.items() if d["index"] == r)
            self.eng[n].cfg[name] = SPEC.reg_fields(name, v)
        if "glb" in host:
            name = next((k for k, d in SPEC.gregs.items() if d["index"] == host["glb"][0]), None)
            if name:
                self.glb[name] = SPEC.reg_fields(name, host["glb"][1], SPEC.gregs)
        flags = act["flags"]
        if "fclr" in host:
            flags &= ~host["fclr"]
        if "fset" in host:
            flags |= host["fset"]
        if "ctrl" in host:
            self.run = host["ctrl"] & 0xF
            for n, e in enumerate(self.eng):
                if host["ctrl"] >> (4 + n) & 1:
                    e.reset()
        self.flags = flags & 0xFF
        self.out_r, self.dir_r = act["out"], act["dir"]
        self.pad_out, self.pad_oe, self.pad_irq, self.pad_miso = pad_out, pad_oe, int(irq), pad_miso
        self.s2, self.s1 = self.s1, ((ui_in & 0xFF) << 8) | (uio_in & 0xFF)

    # ---- host SPI target ----
    def _host(self, ui_in):
        """Advance the SPI receiver; return the actions that take effect at this edge."""
        act = {}
        rise = self.sck_q[1] == 1 and self.sck_q[2] == 0
        cs_active = self.cs_q[1] == 0
        mosi = self.mosi_q[1]
        C = SPEC.cmds
        if not cs_active:
            self.h_bit = self.h_cnt = self.h_cmd = 0
            self.h_got_addr = False
            act["so"] = ID_BYTE << 24
        elif rise:
            byte = ((self.h_sh << 1) | mosi) & 0xFF
            self.h_sh = byte
            act["so"] = (self.h_so << 1) & M32
            if self.h_bit == 7:
                if self.h_cnt == 0:
                    self.h_cmd, self.h_cnt = byte, 1
                    code, low = byte >> 4, byte & 15
                    if code == C["RX_POP"]:
                        act["so"] = self._rx_word(low & 3, 0)       # show the head; it is popped once fully read
                    elif code == C["STATUS"]:
                        act["so"] = self.status(low & 3)
                    elif code == C["GSTATUS"]:
                        act["so"] = self.gstatus()
                else:
                    code, low, cnt = self.h_cmd >> 4, self.h_cmd & 15, self.h_cnt
                    acc = ((self.h_acc << 8) | byte) & M32
                    self.h_acc = acc
                    nxt = 1 if cnt == 4 else cnt + 1
                    if code == C["WRITE_MEM"]:
                        if not self.h_got_addr:
                            self.h_addr, self.h_got_addr, nxt = byte & 63, True, 1
                        elif cnt in (2, 4):
                            act["mem"] = (self.h_addr, acc & 0xFFFF)
                            self.h_addr = (self.h_addr + 1) & 63
                    elif code == C["WRITE_CFG"] and cnt == 4:
                        act["cfg"] = (low & 3, low >> 2, acc)
                    elif code == C["WRITE_GLB"] and cnt == 4:
                        act["glb"] = (low, acc)
                    elif code == C["TX_PUSH"] and cnt == 4:
                        act["push"] = (low & 3, acc)
                    elif code == C["RX_POP"] and cnt == 4:
                        act["so"], act["pop"] = self._rx_word(low & 3, 1), low & 3
                    elif code == C["EXEC"] and cnt in (2, 4):
                        act["exec"] = (low & 3, acc & 0xFFFF)
                    elif code == C["CTRL"]:
                        act["ctrl"] = byte
                    elif code == C["FLAGS"]:
                        act["fclr" if cnt in (1, 3) else "fset"] = byte
                    self.h_cnt = nxt
            self.h_bit = (self.h_bit + 1) & 7
        self.sck_q = [ui_in & 1, self.sck_q[0], self.sck_q[1]]
        self.mosi_q = [(ui_in >> 1) & 1, self.mosi_q[0]]
        self.cs_q = [(ui_in >> 2) & 1, self.cs_q[0], self.cs_q[1]]
        return act

    def _rx_word(self, n, i):
        if n >= NENG:
            return 0
        rx = self.eng[n].rx
        return rx[i] if len(rx) > i else 0

    # ---- one engine, one clock ----
    def _engine(self, n, e, pins, host, act, tx_len, rx_len):
        is_exec = host.get("exec", (None,))[0] == n
        running = (self.run >> n) & 1 and not e.fault
        tick = False
        if running:
            if e.div_cnt <= 1:
                tick = True
                f = e.div_frac + e.c("div_frac")
                e.div_frac = f & 0xFF
                e.div_cnt = e.c("div_int") + (f >> 8)
            else:
                e.div_cnt -= 1
        if is_exec:
            if not e.fault:
                self._instr(n, e, host["exec"][1], pins, act, tx_len, rx_len, True)
            return
        if not tick:
            return
        e.t_written = False
        if e.dly:
            e.dly -= 1
        else:
            self._instr(n, e, self.mem[e.pc], pins, act, tx_len, rx_len, False)
        if not e.t_written and e.t:      # the timer counts down unless this tick loaded it
            e.t -= 1

    def _instr(self, n, e, word, pins, act, tx_len, rx_len, is_exec):
        d = SPEC.decode(word)
        if d is None:
            e.fault = True
            if self.cov is not None:
                self.cov.hit("fault", "exec" if is_exec else "run")
            return
        form, v = d
        c = e.c
        side_cnt = min(c("side_cnt"), 4)
        room = 4 - side_cnt
        side, delay = v["sd"] >> room, v["sd"] & mask(room)
        rot = ((pins | (pins << 16)) >> c("in_base")) & 0xFFFF
        in_pins = rot & mask(min(c("in_cnt"), 16))
        push_th, pull_th = c("push_thresh") or 32, c("pull_thresh") or 32
        tx_empty, rx_full = tx_len == 0, rx_len == FIFO_DEPTH
        outcome = "ok"       # for coverage only
        writes = []          # ("out"|"dir"|"tgl", mask, value), applied in order
        new_pc = None
        stall = False
        tap_bit = None
        timeout = False

        def src(name):
            return {"pins": in_pins, "x": e.x, "y": e.y, "null": 0, "ones": M32, "t": e.t,
                    "crc": e.crc, "isr": e.isr, "osr": e.osr}[name]

        if form == "jmp":
            cond = v["cond"]
            taken = {"always": True, "!x": e.x == 0, "x--": e.x != 0, "!y": e.y == 0, "y--": e.y != 0,
                     "x!=y": e.x != e.y, "pin": bool(pins >> c("jmp_pin") & 1), "!pin": not (pins >> c("jmp_pin") & 1),
                     "!osre": e.ocnt < pull_th, "tz": e.t == 0, "!tz": e.t != 0,
                     "run": e.run >= c("run_len"), "txne": not tx_empty}[cond]
            if cond == "x--":
                e.x = (e.x - 1) & M32
            if cond == "y--":
                e.y = (e.y - 1) & M32
            outcome = "taken" if taken else "not"
            if taken:
                new_pc = v["addr"]
        elif form in ("wait_pin", "wait_flag", "wait_change"):
            timeout = bool(v["timed"]) and e.t == 0
            if form == "wait_flag":
                done = (self.flags >> v["index"] & 1) == v["pol"]
            elif form == "wait_pin":
                done = ((pins if v["abs"] else rot) >> v["index"] & 1) == v["pol"]
            else:
                bit = rot >> v["index"] & 1
                done = e.chg_wait and bit != e.chg_ref
                if not e.chg_wait and not timeout and not is_exec:
                    e.chg_wait, e.chg_ref = True, bit
            stall = not (done or timeout)
            outcome = "stall" if stall else "done" if done else "timeout"
        elif form == "in":
            nb = v["count"] or 32
            data = src(v["src"]) & mask(nb)
            isr = ((e.isr >> nb) | (data << (32 - nb))) & M32 if c("in_right") else ((e.isr << nb) | data) & M32
            cnt = min(32, e.icnt + nb)
            if c("autopush") and cnt >= push_th:
                if rx_full:
                    stall, outcome = True, "stall"
                else:
                    e.rx.append(isr)
                    e.isr, e.icnt = 0, 0
                    outcome = "autopush"
            else:
                e.isr, e.icnt = isr, cnt
            if not stall and e.tap == "in":
                tap_bit = data & 1
        elif form == "out":
            nb = v["count"] or 32
            if c("autopull") and e.ocnt >= pull_th:
                stall, outcome = True, "stall"   # OSR is empty: this tick refills it if it can
                if not tx_empty and not is_exec:
                    e.osr, e.ocnt = e.tx.pop(0), 0
            else:
                if c("out_right"):
                    bits, osr = e.osr & mask(nb), e.osr >> nb
                else:
                    bits, osr = e.osr >> (32 - nb), (e.osr << nb) & M32
                e.osr, e.ocnt = osr, min(32, e.ocnt + nb)
                dst = v["dst"]
                if dst == "pins":
                    writes.append(("out",) + place(c("out_base"), min(c("out_cnt"), 16), bits))
                elif dst == "pindirs":
                    writes.append(("dir",) + place(c("out_base"), min(c("out_cnt"), 16), bits))
                elif dst == "x":
                    e.x = bits
                elif dst == "y":
                    e.y = bits
                elif dst == "pc":
                    new_pc = bits & 63
                elif dst == "isr":
                    e.isr, e.icnt = bits, nb
                elif dst == "t":
                    e.t, e.t_written = bits & 0xFFFF, True
                if c("autopull") and e.ocnt >= pull_th and not tx_empty:
                    e.osr, e.ocnt = e.tx.pop(0), 0
                    outcome = "refill"
                if e.tap == "out":
                    tap_bit = bits & 1
        elif form == "push":
            if v["iffull"] and e.icnt < push_th:
                outcome = "skip"
            else:
                if rx_full:
                    if v["block"]:
                        stall, outcome = True, "stall"
                    else:
                        e.rxover, e.isr, e.icnt = True, 0, 0
                        outcome = "drop"
                else:
                    e.rx.append(e.isr)
                    e.isr, e.icnt = 0, 0
        elif form == "pull":
            if v["ifempty"] and e.ocnt < pull_th:
                outcome = "skip"
            else:
                if tx_empty:
                    if v["block"]:
                        stall, outcome = True, "stall"
                    else:
                        e.osr, e.ocnt = e.x, 0
                        outcome = "from_x"
                else:
                    e.osr, e.ocnt = e.tx.pop(0), 0
        elif form == "mov":
            val = src(v["src"])
            val = {"none": val, "inv": ~val & M32, "rev": rev32(val)}[v["op"]]
            dst = v["dst"]
            if dst == "pins":
                writes.append(("out",) + place(c("out_base"), min(c("out_cnt"), 16), val))
            elif dst == "x":
                e.x = val
            elif dst == "y":
                e.y = val
            elif dst == "t":
                e.t, e.t_written = val & 0xFFFF, True
            elif dst == "crc":
                e.crc = val
            elif dst == "pc":
                new_pc = val & 63
            elif dst == "isr":
                e.isr, e.icnt = val, 0
            else:
                e.osr, e.ocnt = val, 0
        elif form == "set":
            dst, val = v["dst"], v["value"]
            if dst in ("pins", "pindirs", "tgl"):
                kind = {"pins": "out", "pindirs": "dir", "tgl": "tgl"}[dst]
                writes.append((kind,) + place(c("set_base"), min(c("set_cnt"), 5), val))
            elif dst == "x":
                e.x = val
            else:
                e.y = val
        elif form == "timer":
            e.t, e.t_written = v["value"], True
        elif form == "flag":
            bit = 1 << v["index"]
            act["flags"] = {"set": act["flags"] | bit, "clr": act["flags"] & ~bit, "tgl": act["flags"] ^ bit}[v["op"]]
        elif form == "alu":
            a, s = (e.x if v["dst"] == "x" else e.y), src(v["src"])
            r = {"add": a + s, "sub": a - s, "and": a & s, "or": a | s, "xor": a ^ s, "shl": s << 1, "shr": s >> 1,
                 "par": bin(s).count("1") & 1}[v["op"]] & M32
            if v["dst"] == "x":
                e.x = r
            else:
                e.y = r
        elif form == "crc":
            e.tap = v["tap"]
            if v["init"]:
                # all ones across the CRC's own width: from bit 31 down to the polynomial's lowest set bit
                e.crc = (M32 & -(c("poly") & -c("poly"))) if c("crc_ones") else 0
        elif form == "run_clr":
            e.run = 0

        if self.cov is not None:
            self.cov.instr(self, n, e, form, v, outcome, is_exec, stall, tap_bit)
        if is_exec and stall:
            e.exec_stall = True
            return
        if tap_bit is not None:
            fb = (e.crc >> 31) ^ tap_bit
            e.crc = ((e.crc << 1) & M32) ^ (c("poly") if fb else 0)
            if c("run_eq"):
                e.run = min(7, e.run + 1) if tap_bit == e.last else 1
            else:
                e.run = min(7, e.run + 1) if tap_bit else 0
            e.last = tap_bit
        if side_cnt:
            writes.append(("out",) + place(c("side_base"), side_cnt, side))
        for kind, m, val in writes:
            if self.cov is not None and kind != "dir":      # did another engine write these pins this clock?
                touched = val if kind == "tgl" else m
                seen = act.setdefault("written", [0] * NENG)
                if any(seen[k] & touched for k in range(NENG) if k != n):
                    self.cov.hit("pin_conflict")
                seen[n] |= touched
            if kind == "tgl":
                act["out"] ^= val
            else:
                key = "out" if kind == "out" else "dir"
                act[key] = (act[key] & ~m) | val
        if stall:
            return
        e.chg_wait = False
        if is_exec:
            e.dly = 0
            if new_pc is not None:
                e.pc = new_pc
            return
        e.dly = delay
        if new_pc is not None:
            e.pc = new_pc
        elif e.pc == c("wrap_top"):
            e.pc = c("wrap_bot")
            if self.cov is not None:
                self.cov.hit("wrap")
        else:
            e.pc = (e.pc + 1) & 63
