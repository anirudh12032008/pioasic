"""Loads spec/isa.toml. Everything that knows an encoding gets it from here."""
import functools
import pathlib
import tomllib

SPEC_PATH = pathlib.Path(__file__).resolve().parents[2] / "spec" / "isa.toml"


class Form:
    """One instruction pattern."""

    def __init__(self, d, enums):
        self.name, self.pattern, self.syntax, self.doc = d["name"], d["pattern"], d["syntax"], d["doc"]
        if len(self.pattern) != 16:
            raise ValueError(f"{self.name}: pattern must be 16 characters")
        self.mask = self.value = 0
        pos = {}
        for i, ch in enumerate(self.pattern):
            bit = 15 - i
            if ch in "01":
                self.mask |= 1 << bit
                self.value |= int(ch) << bit
            else:
                pos.setdefault(ch, []).append(bit)
        self.sd_bits = pos.pop("s")
        self.fields = {}  # name -> (bits msb first, enum dict or None)
        for letter, desc in d["fields"].items():
            name, _, enum = desc.partition(":")
            self.fields[name] = (pos.pop(letter), enums[enum.removeprefix("enum.")] if enum else None)
        if pos:
            raise ValueError(f"{self.name}: letters {sorted(pos)} have no field")

    def encode(self, sd=0, **vals):
        word = self.value | _put(self.sd_bits, sd, "sd")
        for name, (bits, enum) in self.fields.items():
            v = vals[name]
            word |= _put(bits, enum[v] if enum else v, name)
        return word


def _put(bits, v, name):
    if not 0 <= v < (1 << len(bits)):
        raise ValueError(f"{name} = {v} does not fit in {len(bits)} bits")
    return sum(((v >> (len(bits) - 1 - k)) & 1) << b for k, b in enumerate(bits))


def _get(bits, word):
    v = 0
    for b in bits:
        v = (v << 1) | ((word >> b) & 1)
    return v


class Spec:
    def __init__(self, path=SPEC_PATH):
        raw = tomllib.loads(pathlib.Path(path).read_text())
        self.raw = raw
        self.engines = raw["chip"]["engines"]
        self.enums = raw["enum"]
        self.forms = {f["name"]: Form(f, self.enums) for f in raw["insn"]}
        self.regs = {r["name"]: r for r in raw["reg"]}
        self.gregs = {r["name"]: r for r in raw["greg"]}
        self.sregs = {r["name"]: r for r in raw["sreg"]}
        self.cmds = {c["name"]: c["code"] for c in raw["cmd"]}
        self._rev = {id(e): {v: k for k, v in e.items()} for e in self.enums.values()}

    @functools.lru_cache(maxsize=None)
    def decode(self, word):
        """Returns (form name, {field: value, 'sd': n}) or None if the word is illegal."""
        for f in self.forms.values():
            if word & f.mask != f.value:
                continue
            vals = {"sd": _get(f.sd_bits, word)}
            for name, (bits, enum) in f.fields.items():
                v = _get(bits, word)
                if enum is not None:
                    v = self._rev[id(enum)].get(v)
                    if v is None:
                        return None
                vals[name] = v
            return f.name, vals
        return None

    def reg_pack(self, reg, table=None, **vals):
        """Build a 32-bit register value from field names; unnamed fields take their reset value."""
        r = (table or self.regs)[reg]
        out = 0
        for f in r["fields"]:
            v = vals.pop(f["name"], f["reset"])
            if not 0 <= v < (1 << (f["hi"] - f["lo"] + 1)):
                raise ValueError(f"{reg}.{f['name']} = {v} out of range")
            out |= v << f["lo"]
        if vals:
            raise ValueError(f"{reg} has no field {sorted(vals)}")
        return out

    def reg_reset(self, reg, table=None):
        return self.reg_pack(reg, table)

    def reg_fields(self, reg, value, table=None):
        return {f["name"]: (value >> f["lo"]) & ((1 << (f["hi"] - f["lo"] + 1)) - 1) for f in (table or self.regs)[reg]["fields"]}

    def check(self):
        """Every 16-bit word must match at most one pattern."""
        fs = list(self.forms.values())
        for i, a in enumerate(fs):
            for b in fs[i + 1:]:
                common = a.mask & b.mask
                if a.value & common == b.value & common:
                    raise ValueError(f"patterns {a.name} and {b.name} overlap")


SPEC = Spec() if SPEC_PATH.exists() else None
