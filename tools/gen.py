"""Generates src/pio_isa_pkg.sv and docs/isa.md from spec/isa.toml. Run: make gen"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from pioasic.spec import SPEC  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]
NOTE = "GENERATED from spec/isa.toml by tools/gen.py. Do not edit."


def sv():
    out = [f"// {NOTE}", "`default_nettype none", "package pio_isa_pkg;", "",
           f"  localparam int NENG = {SPEC.engines};   // engines built", ""]
    out.append("  // Instruction patterns: a word w is this instruction when (w & MASK) == VALUE.")
    for f in SPEC.forms.values():
        n = f.name.upper()
        out.append(f"  localparam logic [15:0] {n}_MASK = 16'h{f.mask:04x}, {n}_VALUE = 16'h{f.value:04x};  // {f.pattern}")
    out.append("")
    for ename, table in SPEC.enums.items():
        width = max(table.values()).bit_length()
        out.append(f"  // enum {ename}")
        for k, v in table.items():
            ident = k.replace("!=", "_NE_").replace("!", "N").replace("--", "_DEC").upper()
            out.append(f"  localparam logic [{width - 1}:0] {ename.upper()}_{ident} = {width}'d{v};")
        out.append("")
    for title, table in (("engine config", SPEC.regs), ("global", SPEC.gregs), ("status", SPEC.sregs)):
        out.append(f"  // {title} registers")
        for r in table.values():
            if "index" in r:
                out.append(f"  localparam int {r['name']}_INDEX = {r['index']};")
            for fld in r["fields"]:
                n, w = f"{r['name']}_{fld['name'].upper()}", fld["hi"] - fld["lo"] + 1
                out.append(f"  localparam int {n}_HI = {fld['hi']}, {n}_LO = {fld['lo']};")
            reset = SPEC.reg_reset(r["name"], table)
            out.append(f"  localparam logic [31:0] {r['name']}_RESET = 32'h{reset:08x};")
        out.append("")
    out.append("  // host commands (high nibble of the first byte)")
    for k, v in SPEC.cmds.items():
        out.append(f"  localparam logic [3:0] CMD_{k} = 4'd{v};")
    out += ["", "endpackage", "`default_nettype wire", ""]
    return "\n".join(out)


def decode_sv():
    """A module that matches every pattern and slices out every field."""
    forms = list(SPEC.forms.values())
    assert all(f.sd_bits == [11, 10, 9, 8] for f in forms)
    ports, body = [], []
    for f in forms:
        ports.append(f"  output logic        is_{f.name}")
        terms = [f"((w & pio_isa_pkg::{f.name.upper()}_MASK) == pio_isa_pkg::{f.name.upper()}_VALUE)"]
        for name, (bits, enum) in f.fields.items():
            sig, width = f"{f.name}_{name}", len(bits)
            ports.append(f"  output logic [{width - 1}:0] {sig}")
            body.append(f"  assign {sig} = {{{', '.join(f'w[{b}]' for b in bits)}}};")
            if enum is not None and len(set(enum.values())) < (1 << width):
                terms.append("(" + " || ".join(f"{sig} == {width}'d{v}" for v in sorted(set(enum.values()))) + ")")
        body.append(f"  assign is_{f.name} = {' && '.join(terms)};")
    out = [f"// {NOTE}", "`default_nettype none", "module pio_decode (",
           "  input  logic [15:0] w,", "  output logic        legal,", "  output logic [3:0]  sd,"]
    out.append(",\n".join(ports))
    out += [");", "  assign sd = w[11:8];"] + body
    out.append("  assign legal = " + " || ".join(f"is_{f.name}" for f in forms) + ";")
    out += ["endmodule", "`default_nettype wire", ""]
    return "\n".join(out)


def host_tables():
    """Constants and assembled programs for the MicroPython host library (it cannot read TOML)."""
    from pioasic.asm import assemble_file
    jmp = SPEC.forms["jmp"]
    out = [f"# {NOTE}", "# Constants for host/pioasic_host.py, plus every example program already assembled.", "",
           f"CMD = {dict(SPEC.cmds)!r}", ""]
    for label, table in (("REGS", SPEC.regs), ("GREGS", SPEC.gregs), ("SREGS", SPEC.sregs)):
        out.append(f"{label} = {{")
        for r in table.values():
            fields = {f["name"]: (f["lo"], f["hi"] - f["lo"] + 1, f["reset"]) for f in r["fields"]}
            out.append(f"    {r['name']!r}: ({r.get('index', 0)}, {fields!r}),")
        out.append("}")
        out.append("")
    out += ["# a word w is a jump when (w & JMP_MASK) == JMP_VALUE; its target is the low JMP_ADDR_BITS bits",
            f"JMP_MASK = 0x{jmp.mask:04x}", f"JMP_VALUE = 0x{jmp.value:04x}",
            f"JMP_ADDR_BITS = {len(jmp.fields['addr'][0])}", "",
            "# name: (words assembled at address 0, wrap_bot, wrap_top, side-set bits)", "PROGRAMS = {"]
    for path in sorted((ROOT / "docs" / "programs").glob("*.pasm")):
        progs = assemble_file(path)
        for p in progs:
            delta = p.origin
            words = [(w - delta) if (w & jmp.mask) == jmp.value else w for w in p.words]
            out.append(f"    {p.name!r}: ({words!r}, {p.wrap_bot - delta}, {p.wrap_top - delta}, {p.side_set}),")
    out += ["}", ""]
    return "\n".join(out)


def md():
    out = ["# Instruction set reference", "", f"*{NOTE}*", "",
           "Each instruction is 16 bits. In the patterns, `s` is the side-set/delay field and the other letters are "
           "the fields listed. A word that matches no pattern, or uses a value that is not listed, is illegal: "
           "the engine halts and sets its fault bit.", "", "## Instructions", "",
           "| Syntax | Pattern (bit 15 first) | Meaning |", "|---|---|---|"]
    for f in SPEC.forms.values():
        out.append(f"| `{f.syntax.replace('|', chr(92) + '|')}` | `{f.pattern}` | {f.doc} |")
    out += ["", "## Operand values", ""]
    for ename, table in SPEC.enums.items():
        out.append(f"- **{ename}**: " + ", ".join(f"`{k}` = {v}" for k, v in table.items()))
    for title, table in (("Engine configuration registers", SPEC.regs), ("Global registers", SPEC.gregs),
                         ("Status words (read only)", SPEC.sregs)):
        out += ["", f"## {title}", ""]
        for r in table.values():
            idx = f" (index {r['index']})" if "index" in r else ""
            out += [f"### {r['name']}{idx}", "", "| Bits | Field | Reset | Meaning |", "|---|---|---|---|"]
            for fld in r["fields"]:
                bits = f"{fld['hi']}:{fld['lo']}" if fld["hi"] != fld["lo"] else str(fld["hi"])
                out.append(f"| {bits} | `{fld['name']}` | {fld['reset']} | {fld['doc']} |")
            out.append("")
    out += ["## Host commands", "", "SPI mode 0, MSB first, one command per chip-select frame. "
            "The first byte is `code << 4 | low nibble`. While it is clocked in, the chip returns `0x50`.", "",
            "| Code | Name | Meaning |", "|---|---|---|"]
    for c in SPEC.raw["cmd"]:
        out.append(f"| {c['code']} | `{c['name']}` | {c['doc']} |")
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    SPEC.check()
    targets = {ROOT / "src" / "pio_isa_pkg.sv": sv(), ROOT / "src" / "pio_decode.sv": decode_sv(),
               ROOT / "docs" / "isa.md": md(), ROOT / "host" / "pioasic_tables.py": host_tables()}
    if "--check" in sys.argv:
        stale = [str(p) for p, text in targets.items() if not p.exists() or p.read_text() != text]
        sys.exit(f"stale generated files: {stale}. Run: make gen" if stale else 0)
    for p, text in targets.items():
        p.write_text(text)
