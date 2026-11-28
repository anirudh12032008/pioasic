"""Assembler and disassembler. Syntax lives here; every encoding comes from the spec."""
import ast
import operator
import pathlib
import re
from dataclasses import dataclass, field

from .spec import SPEC

MEM_WORDS = 64


class AsmError(Exception):
    pass


@dataclass
class Program:
    name: str
    origin: int = 0
    engine: int | None = None
    side_set: int = 0
    words: list = field(default_factory=list)
    labels: dict = field(default_factory=dict)
    wrap_bot: int | None = None
    wrap_top: int | None = None

    @property
    def length(self):
        return len(self.words)


_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul, ast.FloorDiv: operator.floordiv,
        ast.Div: operator.floordiv, ast.Mod: operator.mod, ast.LShift: operator.lshift, ast.RShift: operator.rshift,
        ast.BitAnd: operator.and_, ast.BitOr: operator.or_, ast.BitXor: operator.xor,
        ast.USub: operator.neg, ast.Invert: operator.invert, ast.UAdd: operator.pos}


def evaluate(text, names):
    """Integer expression with + - * / % << >> & | ^ ~ and parentheses."""
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, int) and not isinstance(n.value, bool):
            return n.value
        if isinstance(n, ast.Name):
            if n.id not in names:
                raise AsmError(f"unknown name '{n.id}'")
            return names[n.id]
        if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
            try:
                return _OPS[type(n.op)](ev(n.left), ev(n.right))
            except (ZeroDivisionError, ValueError) as e:
                raise AsmError(f"cannot evaluate '{text}': {e}")
        if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
            return _OPS[type(n.op)](ev(n.operand))
        raise AsmError(f"cannot evaluate '{text}'")
    try:
        tree = ast.parse(text.strip(), mode="eval")
    except SyntaxError:
        raise AsmError(f"bad expression '{text}'")
    return ev(tree.body)


def _enum(kind, word, what):
    table = SPEC.enums[kind]
    if word not in table:
        raise AsmError(f"'{word}' is not a valid {what}; expected one of: {', '.join(table)}")
    return word


def _split(args, n, usage):
    parts = [p.strip() for p in args.split(",")] if args.strip() else []
    if len(parts) != n or not all(parts):
        raise AsmError(f"expected: {usage}")
    return parts


def _count(text, names):
    n = evaluate(text, names)
    if not 1 <= n <= 32:
        raise AsmError(f"bit count {n} must be 1 to 32")
    return n & 31


def _parse(mnem, args, names, labels_ready):
    """Returns (form name, field values). Label values are 0 until labels_ready."""
    F = SPEC.forms
    val = lambda t: evaluate(t, names)
    if mnem == "nop":
        mnem, args = "mov", "y, y"
    if mnem == "jmp":
        parts = [p.strip() for p in args.split(",")]
        if len(parts) == 1:
            cond, target = "always", parts[0]
        elif len(parts) == 2:
            cond, target = _enum("cond", parts[0].replace(" ", ""), "jmp condition"), parts[1]
        else:
            raise AsmError("expected: jmp [cond,] label")
        if not labels_ready:
            return "jmp", dict(cond=cond, addr=0)
        return "jmp", dict(cond=cond, addr=val(target))
    if mnem in ("wait", "waitt"):
        timed = int(mnem == "waitt")
        m = re.fullmatch(r"change\s+pin\s+(.+)", args)
        if m:
            return "wait_change", dict(timed=timed, index=val(m[1]))
        m = re.fullmatch(r"(\S+)\s+(pin|gpio|flag)\s+(.+)", args)
        if not m:
            raise AsmError(f"expected: {mnem} 0|1 pin|gpio|flag n   or   {mnem} change pin n")
        pol = val(m[1])
        if pol not in (0, 1):
            raise AsmError("wait polarity must be 0 or 1")
        if m[2] == "flag":
            return "wait_flag", dict(timed=timed, pol=pol, index=val(m[3]))
        return "wait_pin", dict(timed=timed, pol=pol, abs=int(m[2] == "gpio"), index=val(m[3]))
    if mnem == "in":
        s, n = _split(args, 2, "in src, n")
        return "in", dict(src=_enum("insrc", s, "in source"), count=_count(n, names))
    if mnem == "out":
        d, n = _split(args, 2, "out dst, n")
        return "out", dict(dst=_enum("outdst", d, "out destination"), count=_count(n, names))
    if mnem in ("push", "pull"):
        cond_word = "iffull" if mnem == "push" else "ifempty"
        words, cond, block = args.split(), 0, 1
        for w in words:
            if w == cond_word:
                cond = 1
            elif w in ("block", "noblock"):
                block = int(w == "block")
            else:
                raise AsmError(f"expected: {mnem} [{cond_word}] [block|noblock]")
        return mnem, {cond_word: cond, "block": block}
    if mnem == "mov":
        d, s = _split(args, 2, "mov dst, [~|::]src")
        op = "none"
        if s.startswith("~"):
            op, s = "inv", s[1:].strip()
        elif s.startswith("::"):
            op, s = "rev", s[2:].strip()
        return "mov", dict(dst=_enum("movdst", d, "mov destination"), op=op, src=_enum("src", s, "source"))
    if mnem == "set":
        d, v = _split(args, 2, "set dst, value")
        return "set", dict(dst=_enum("setdst", d, "set destination"), value=val(v))
    if mnem == "timer":
        return "timer", dict(value=val(args))
    if mnem == "flag":
        m = re.fullmatch(r"(\S+)\s+(.+)", args)
        if not m:
            raise AsmError("expected: flag set|clr|tgl n")
        return "flag", dict(op=_enum("flagop", m[1], "flag operation"), index=val(m[2]))
    if mnem == "alu":
        m = re.fullmatch(r"(\S+)\s+(\S+)\s*,\s*(\S+)", args)
        if not m:
            raise AsmError("expected: alu op dst, src")
        return "alu", dict(op=_enum("aluop", m[1], "alu operation"), dst=_enum("aludst", m[2], "alu destination"),
                           src=_enum("src", m[3], "source"))
    if mnem == "crc":
        parts = [p.strip() for p in args.split(",")]
        if len(parts) > 2 or (len(parts) == 2 and parts[1] != "init"):
            raise AsmError("expected: crc off|in|out [, init]")
        return "crc", dict(tap=_enum("tap", parts[0], "crc tap"), init=int(len(parts) == 2))
    if mnem == "run":
        if args != "clr":
            raise AsmError("expected: run clr")
        return "run_clr", {}
    raise AsmError(f"unknown instruction '{mnem}'")


def _sd(side, delay, side_set):
    room = 4 - side_set
    if side_set and side is None:
        raise AsmError(f"this program has .side_set {side_set}, so every instruction needs 'side n'")
    if not side_set and side is not None:
        raise AsmError("'side' used but the program has no .side_set")
    side = side or 0
    if not 0 <= side < (1 << side_set):
        raise AsmError(f"side value {side} does not fit in {side_set} bit(s)")
    if not 0 <= delay < (1 << room):
        raise AsmError(f"delay {delay} is too long: the maximum here is {(1 << room) - 1}")
    return (side << room) | delay


def assemble(text, filename="<string>"):
    """Returns a list of Program, placed one after another from address 0."""
    progs, cur, lines = [], None, []
    default_name = pathlib.Path(filename).stem

    def fail(no, msg):
        raise AsmError(f"{filename}:{no}: {msg}")

    # pass 1: split into programs, collect labels and defines
    for no, rawline in enumerate(text.splitlines(), 1):
        line = rawline.split(";", 1)[0].strip()
        if not line:
            continue
        if line.startswith(".program"):
            name = line.split(None, 1)[1].strip() if " " in line else fail(no, ".program needs a name")
            if any(p.name == name for p in progs):
                fail(no, f"program '{name}' is defined twice")
            cur = Program(name, origin=sum(len(p.items) for p in progs))
            cur.defines, cur.items = {}, []
            progs.append(cur)
            continue
        if cur is None:
            cur = Program(default_name)
            cur.defines, cur.items = {}, []
            progs.append(cur)
        try:
            if line.startswith("."):
                d, _, rest = line.partition(" ")
                rest = rest.strip()
                if d == ".define":
                    name, _, expr = rest.partition(" ")
                    if not re.fullmatch(r"[A-Za-z_]\w*", name) or not expr.strip():
                        raise AsmError("expected: .define NAME value")
                    cur.defines[name] = evaluate(expr, cur.defines)
                elif d == ".side_set":
                    cur.side_set = evaluate(rest, cur.defines)
                    if not 0 <= cur.side_set <= 4:
                        raise AsmError(".side_set must be 0 to 4")
                elif d == ".engine":
                    cur.engine = evaluate(rest, cur.defines)
                    if not 0 <= cur.engine <= 3:
                        raise AsmError(".engine must be 0 to 3")
                elif d == ".wrap_target":
                    cur.wrap_bot = cur.origin + len(cur.items)
                elif d == ".wrap":
                    if not cur.items:
                        raise AsmError(".wrap before any instruction")
                    cur.wrap_top = cur.origin + len(cur.items) - 1
                else:
                    raise AsmError(f"unknown directive '{d}'")
                continue
            m = re.match(r"([A-Za-z_]\w*)\s*:\s*(.*)", line)
            if m:
                if m[1] in cur.labels or m[1] in cur.defines:
                    raise AsmError(f"'{m[1]}' is already defined")
                cur.labels[m[1]] = cur.origin + len(cur.items)
                line = m[2]
                if not line:
                    continue
            cur.items.append((no, line))
        except AsmError as e:
            fail(no, e)

    total = sum(len(p.items) for p in progs)
    if total > MEM_WORDS:
        raise AsmError(f"{filename}: {total} instructions do not fit in the {MEM_WORDS}-word memory")

    # pass 2: encode
    for p in progs:
        names = {**p.defines, **p.labels}
        for no, line in p.items:
            try:
                delay, side = 0, None
                m = re.search(r"\[([^\]]*)\]\s*$", line)
                if m:
                    delay, line = evaluate(m[1], names), line[:m.start()].strip()
                m = re.search(r"\bside\s+(\S.*)$", line)
                if m:
                    side, line = evaluate(m[1], names), line[:m.start()].strip()
                mnem, _, args = line.partition(" ")
                form, vals = _parse(mnem, args.strip(), names, True)
                if form == "jmp" and not 0 <= vals["addr"] < MEM_WORDS:
                    raise AsmError(f"jump target {vals['addr']} is outside the memory")
                p.words.append(SPEC.forms[form].encode(sd=_sd(side, delay, p.side_set), **vals))
            except (AsmError, ValueError) as e:
                fail(no, e)
        if p.wrap_bot is None:
            p.wrap_bot = p.origin
        if p.wrap_top is None:
            p.wrap_top = p.origin + p.length - 1
        del p.items
    return progs


def assemble_file(path):
    return assemble(pathlib.Path(path).read_text(), str(path))


def image(progs):
    """The 64-word memory image for a list of programs."""
    mem = [0xF000] * MEM_WORDS  # unused words are illegal instructions: running into one faults
    for p in progs:
        mem[p.origin:p.origin + p.length] = p.words
    return mem


def disassemble(word, side_set=0):
    """Canonical text for one word, or '.word 0x....  ; illegal'."""
    d = SPEC.decode(word)
    if d is None:
        return f".word 0x{word:04x}  ; illegal"
    form, v = d
    if form == "jmp":
        text = f"jmp {v['addr']}" if v["cond"] == "always" else f"jmp {v['cond']}, {v['addr']}"
    elif form == "wait_pin":
        text = f"{'waitt' if v['timed'] else 'wait'} {v['pol']} {'gpio' if v['abs'] else 'pin'} {v['index']}"
    elif form == "wait_flag":
        text = f"{'waitt' if v['timed'] else 'wait'} {v['pol']} flag {v['index']}"
    elif form == "wait_change":
        text = f"{'waitt' if v['timed'] else 'wait'} change pin {v['index']}"
    elif form == "in":
        text = f"in {v['src']}, {v['count'] or 32}"
    elif form == "out":
        text = f"out {v['dst']}, {v['count'] or 32}"
    elif form == "push":
        text = "push" + (" iffull" if v["iffull"] else "") + ("" if v["block"] else " noblock")
    elif form == "pull":
        text = "pull" + (" ifempty" if v["ifempty"] else "") + ("" if v["block"] else " noblock")
    elif form == "mov":
        text = f"mov {v['dst']}, {dict(none='', inv='~', rev='::')[v['op']]}{v['src']}"
    elif form == "set":
        text = f"set {v['dst']}, {v['value']}"
    elif form == "timer":
        text = f"timer {v['value']}"
    elif form == "flag":
        text = f"flag {v['op']} {v['index']}"
    elif form == "alu":
        text = f"alu {v['op']} {v['dst']}, {v['src']}"
    elif form == "crc":
        text = f"crc {v['tap']}" + (", init" if v["init"] else "")
    else:
        text = "run clr"
    room = 4 - side_set
    if side_set:
        text += f" side {v['sd'] >> room}"
    if v["sd"] & ((1 << room) - 1):
        text += f" [{v['sd'] & ((1 << room) - 1)}]"
    return text


if __name__ == "__main__":
    import sys
    try:
        for path in sys.argv[1:]:
            for p in assemble_file(path):
                print(f"; {p.name}: {p.length} instructions at {p.origin}, wrap {p.wrap_bot}..{p.wrap_top}")
                for i, w in enumerate(p.words):
                    print(f"{p.origin + i:2d}: {w:04x}  {disassemble(w, p.side_set)}")
    except AsmError as e:
        sys.exit(f"error: {e}")
