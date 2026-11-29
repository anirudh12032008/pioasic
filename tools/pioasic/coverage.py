"""Functional coverage, collected from the model while any scenario runs.

Because lockstep shows the RTL equal to the model at every clock of the same scenarios,
what the model covered is what the RTL covered. goals() lists every point we want hit.
"""
from collections import Counter

from .model import FIFO_DEPTH
from .spec import SPEC

E = SPEC.enums


def count_class(n):
    return "1" if n == 1 else "32" if n == 0 else "2-31"


def goals():
    g = []
    g += [("jmp", c, o) for c in E["cond"] for o in ("taken", "not") if not (c == "always" and o == "not")]
    for form in ("wait_pin", "wait_flag", "wait_change"):
        g += [(form, "plain", o) for o in ("stall", "done")]
        g += [(form, "timed", o) for o in ("stall", "done", "timeout")]
    g += [("wait_pin", "gpio"), ("wait_pin", "pin")]
    g += [("in", s, n) for s in E["insrc"] for n in ("1", "2-31", "32")]
    g += [("in", o) for o in ("ok", "autopush", "stall")]
    g += [("out", d, n) for d in E["outdst"] for n in ("1", "2-31", "32")]
    g += [("out", o) for o in ("ok", "refill", "stall")]
    g += [("push", o) for o in ("ok", "skip", "stall", "drop")]
    g += [("pull", o) for o in ("ok", "skip", "stall", "from_x")]
    g += [("mov.dst", d) for d in E["movdst"]] + [("mov.src", s) for s in E["src"]] + [("mov.op", o) for o in E["movop"]]
    g += [("set", d) for d in E["setdst"]] + [("timer",)] + [("flag", o) for o in E["flagop"]]
    g += [("alu", o, d) for o in E["aluop"] for d in E["aludst"]] + [("alu.src", s) for s in E["src"]]
    g += [("crc", t) for t in E["tap"]] + [("crc", "init")] + [("run_clr",)]
    g += [("tap", k, b) for k in ("in", "out") for b in (0, 1)] + [("run_hit", m) for m in ("ones", "equal")]
    g += [("exec", "ok"), ("exec", "stall"), ("fault", "run"), ("fault", "exec"), ("wrap",)]
    g += [("side_cnt", n) for n in range(5)] + [("delay", "0"), ("delay", "1+")]
    g += [("div", d) for d in ("1", "2-15", "16+", "frac")]
    g += [("fifo", f, ev) for f in ("tx", "rx") for ev in ("to_full", "to_empty", "push_and_pop")]
    g += [("fifo", "txover"), ("fifo", "rxover")]
    g += [("flag_handoff",)]                    # engine B's wait ends on a flag that engine A set
    g += [("host_while_running", a) for a in ("mem", "cfg", "push", "pop", "exec", "ctrl", "fset", "fclr")]
    g += [("pin_conflict",)]                    # two engines write the same pin in one clock
    return g


class Coverage:
    def __init__(self):
        self.hits = Counter()
        self.flag_setter = {}

    def hit(self, *key):
        self.hits[key] += 1

    def instr(self, chip, n, e, form, v, outcome, is_exec, stall, tap_bit):
        h = self.hit
        if is_exec:
            h("exec", "stall" if stall else "ok")
        if form == "jmp":
            h("jmp", v["cond"], outcome)
        elif form.startswith("wait"):
            h(form, "timed" if v["timed"] else "plain", outcome)
            if form == "wait_pin":
                h("wait_pin", "gpio" if v["abs"] else "pin")
            if form == "wait_flag" and outcome == "done" and v["pol"] == 1 and \
                    self.flag_setter.get(v["index"], n) != n:
                h("flag_handoff")
        elif form == "in":
            h("in", outcome)
            if not stall:
                h("in", v["src"], count_class(v["count"]))
        elif form == "out":
            h("out", outcome)
            if not stall:
                h("out", v["dst"], count_class(v["count"]))
        elif form in ("push", "pull"):
            h(form, outcome)
        elif form == "mov":
            h("mov.dst", v["dst"]), h("mov.src", v["src"]), h("mov.op", v["op"])
        elif form == "set":
            h("set", v["dst"])
        elif form == "timer":
            h("timer")
        elif form == "flag":
            h("flag", v["op"])
            if v["op"] != "clr":
                self.flag_setter[v["index"]] = n
        elif form == "alu":
            h("alu", v["op"], v["dst"]), h("alu.src", v["src"])
        elif form == "crc":
            h("crc", v["tap"])
            if v["init"]:
                h("crc", "init")
        elif form == "run_clr":
            h("run_clr")
        if tap_bit is not None and not (is_exec and stall):
            h("tap", e.tap, tap_bit)
            nxt = (min(7, e.run + 1) if tap_bit == e.last else 1) if e.c("run_eq") else (min(7, e.run + 1) if tap_bit else 0)
            if nxt >= e.c("run_len") > 0:
                h("run_hit", "equal" if e.c("run_eq") else "ones")
        if not is_exec:
            sc = min(e.c("side_cnt"), 4)
            h("side_cnt", sc)
            if not stall:
                h("delay", "1+" if v["sd"] & ((1 << (4 - sc)) - 1) else "0")
            d = e.c("div_int")
            h("div", "1" if d <= 1 else "2-15" if d < 16 else "16+")
            if e.c("div_frac"):
                h("div", "frac")

    def clock(self, chip, host, tx_before, rx_before):
        """Called once per clock after the engines ran and before host FIFO access is applied."""
        for n, e in enumerate(chip.eng):
            tx_after = len(e.tx) + (host.get("push", (None,))[0] == n and tx_before[n] < FIFO_DEPTH)
            rx_after = len(e.rx) - (host.get("pop") == n and rx_before[n] > 0)
            for name, before, after, pushed, popped in (
                    ("tx", tx_before[n], tx_after, host.get("push", (None,))[0] == n, len(e.tx) < tx_before[n]),
                    ("rx", rx_before[n], rx_after, len(e.rx) > rx_before[n], host.get("pop") == n and rx_before[n] > 0)):
                if before < FIFO_DEPTH == after:
                    self.hit("fifo", name, "to_full")
                if before > 0 == after:
                    self.hit("fifo", name, "to_empty")
                if pushed and popped:
                    self.hit("fifo", name, "push_and_pop")
            if host.get("push", (None,))[0] == n and tx_before[n] == FIFO_DEPTH:
                self.hit("fifo", "txover")
            if e.rxover:
                self.hit("fifo", "rxover")
        target = {"cfg": host.get("cfg", (None,))[0], "push": host.get("push", (None,))[0], "pop": host.get("pop"),
                  "exec": host.get("exec", (None,))[0]}
        for action, n in target.items():
            if n is not None and chip.run >> n & 1:
                self.hit("host_while_running", action)
        for action in ("mem", "ctrl", "fset", "fclr"):
            if action in host and chip.run and (action not in ("fset", "fclr") or host[action]):
                self.hit("host_while_running", action)

    def report(self):
        all_goals = goals()
        missed = [g for g in all_goals if not self.hits[g]]
        return len(all_goals) - len(missed), len(all_goals), missed
