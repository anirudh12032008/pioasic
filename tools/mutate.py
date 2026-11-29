"""Mutation testing of the RTL: inject one small bug at a time and see which technique notices.

  python tools/mutate.py COUNT [SEED]

Techniques, each run on every mutant:
  lint      verilator --lint-only -Wall reports something new
  directed  replay of the program, device and corner scenarios, pads and internal state compared
  d-pads    the same scenarios comparing pads only (what a gate-level run can see)
  random    replay of random scenarios (the seeds already in build/traces/random)
  r-pads    the same comparing pads only
  formal    any of the fifo / engine / host proofs fails

Needs: make replay (for the traces) first. Writes results/mutation.md and results/mutation.json.
"""
import json
import pathlib
import random
import re
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
FILES = (SRC / "files.txt").read_text().split()
TARGETS = [f for f in FILES if f not in ("pio_isa_pkg.sv", "pio_decode.sv")]   # hand-written files only
WORK = ROOT / "build" / "mut"
TOP = "tt_um_anirudh12032008_pioasic"

# (name, pattern, replacement)
OPERATORS = [
    ("and->or", r" && ", " || "), ("or->and", r" \|\| ", " && "),
    ("eq->ne", r" == ", " != "), ("ne->eq", r" != ", " == "),
    ("add->sub", r" \+ ", " - "), ("sub->add", r" - ", " + "),
    ("lt->ge", r" < ", " >= "), ("gt->le", r" > ", " <= "), ("ge->lt", r" >= ", " < "),
    ("bitand->or", r" & ", " | "), ("bitor->and", r" \| ", " & "), ("xor->and", r" \^ ", " & "),
    ("0->1", r"1'b0", "1'b1"), ("1->0", r"1'b1", "1'b0"),
    ("drop-not", r"\(!", "("), ("drop-inv", r"~", ""),
    ("const+1", r"(\d+)'d(\d+)", None),
]


def sites():
    out = []
    for name in TARGETS:
        formal = False
        for no, line in enumerate((SRC / name).read_text().split("\n")):
            stripped = line.strip()
            if stripped.startswith("`ifdef FORMAL"):
                formal = True
            if formal or stripped.startswith("//") or stripped.startswith("`") or "localparam" in line:
                if stripped.startswith("`endif"):
                    formal = False
                continue
            code = line.split("//")[0]
            for op, pattern, repl in OPERATORS:
                for m in re.finditer(pattern, code):
                    if op == "const+1":
                        width, value = int(m[1]), int(m[2])
                        new = f"{width}'d{(value + 1) % (1 << width)}"
                        if width > 6:
                            continue
                    else:
                        new = repl
                    out.append((name, no, m.start(), m.end(), op, new))
    return out


def run(cmd, timeout=600):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    except subprocess.TimeoutExpired:
        return None


def lint_count(src):
    r = run(["verilator", "--lint-only", "-Wall", "-Wno-UNUSEDPARAM", "--top-module", TOP] + [str(src / f) for f in FILES])
    return len(re.findall(r"^%(Warning|Error)", r.stderr, re.M))


def formal_fails(src):
    failed = []
    for proof in ("fifo", "engine", "host"):
        text = (ROOT / "formal" / f"{proof}.sby").read_text().replace("src/", f"{src.relative_to(ROOT)}/")
        sby = WORK / f"{proof}.sby"
        sby.write_text(text)
        r = run(["sby", "-f", "-d", str(WORK / f"sby_{proof}"), str(sby)], timeout=900)
        if r is None or "DONE (PASS" not in r.stdout:
            failed.append(proof)
    return failed


def main():
    count = int(sys.argv[1])
    rng = random.Random(int(sys.argv[2]) if len(sys.argv) > 2 else 1)
    all_sites = sites()
    chosen = rng.sample(all_sites, min(count, len(all_sites)))
    directed = sorted(str(p) for p in (ROOT / "build/traces/directed").glob("*.bin"))
    rand = sorted(str(p) for p in (ROOT / "build/traces/random").glob("*.bin"))[:100]
    assert directed and rand, "run `make replay` first"
    base_lint = lint_count(SRC)
    results = []
    for i, (name, no, a, b, op, new) in enumerate(chosen):
        msrc = WORK / "src"
        shutil.rmtree(msrc, ignore_errors=True)
        shutil.copytree(SRC, msrc)
        lines = (SRC / name).read_text().split("\n")
        old = lines[no]
        lines[no] = old[:a] + new + old[b:]
        (msrc / name).write_text("\n".join(lines))
        res = {"file": name, "line": no + 1, "op": op, "before": old.strip(), "after": lines[no].strip()}
        obj = WORK / "obj"
        shutil.rmtree(obj, ignore_errors=True)
        obj.mkdir(parents=True)
        build = run(["verilator", "--cc", "--exe", "--build", "-O1", "-Wno-fatal", "-Wno-UNUSEDPARAM", "--top-module",
                     "vtop", "-Mdir", str(obj), "-LDFLAGS", "-lz"] + [str(msrc / f) for f in FILES]
                    + ["test/vtop.sv", "test/replay.cpp"])
        if build is None or build.returncode != 0:
            res["stillborn"] = True                 # does not compile: not a bug anyone could ship
        else:
            exe = str(obj / "Vvtop")
            res["lint"] = lint_count(msrc) > base_lint
            for key, traces, extra in (("directed", directed, []), ("d-pads", directed, ["--pads-only"]),
                                       ("random", rand, []), ("r-pads", rand, ["--pads-only"])):
                r = run([exe] + extra + traces)
                res[key] = r is None or r.returncode != 0
            failed = formal_fails(msrc)
            res["formal"], res["formal_proofs"] = bool(failed), failed
        results.append(res)
        tags = "stillborn" if res.get("stillborn") else " ".join(k for k in ("lint", "directed", "d-pads", "random", "r-pads", "formal") if res[k]) or "SURVIVED"
        print(f"[{i + 1}/{len(chosen)}] {name}:{no + 1} {op}: {tags}", flush=True)
        (ROOT / "results" / "mutation.json").write_text(json.dumps(results, indent=1))
    report(results, len(all_sites))


def report(results, nsites):
    live = [r for r in results if not r.get("stillborn")]
    keys = ("lint", "directed", "d-pads", "random", "r-pads", "formal")
    killed_any = [r for r in live if any(r[k] for k in keys)]
    sim = [r for r in live if r["directed"] or r["random"]]
    out = ["# Mutation testing of the RTL", "",
           f"Generated by `make mutation`. {len(results)} mutants sampled from {nsites} possible sites in the "
           f"hand-written RTL; {len(results) - len(live)} did not compile and are left out.", "",
           "| Technique | Mutants caught | Share |", "|---|---|---|"]
    names = {"lint": "Verilator lint", "directed": "Directed scenarios, pads + internal state",
             "d-pads": "Directed scenarios, pads only", "random": "Random scenarios (100 seeds), pads + internal state",
             "r-pads": "Random scenarios, pads only", "formal": "Formal proofs (fifo, engine, host)"}
    for k in keys:
        n = sum(r[k] for r in live)
        out.append(f"| {names[k]} | {n} / {len(live)} | {100 * n / len(live):.0f} % |")
    out.append(f"| Directed or random simulation | {len(sim)} / {len(live)} | {100 * len(sim) / len(live):.0f} % |")
    out.append(f"| **Any technique** | **{len(killed_any)} / {len(live)}** | **{100 * len(killed_any) / len(live):.0f} %** |")
    only_formal = [r for r in live if r["formal"] and not (r["directed"] or r["random"])]
    out += ["", f"Caught by formal but by no simulation: {len(only_formal)}.", "", "## Survivors", ""]
    survivors = [r for r in live if not any(r[k] for k in keys)]
    if not survivors:
        out.append("None.")
    for r in survivors:
        out += [f"- `{r['file']}:{r['line']}` ({r['op']}): `{r['before']}` became `{r['after']}`"]
    (ROOT / "results" / "mutation.md").write_text("\n".join(out) + "\n")
    print("\n".join(out[4:14]))


if __name__ == "__main__":
    if sys.argv[1] == "report":
        report(json.loads((ROOT / "results" / "mutation.json").read_text()), len(sites()))
    else:
        main()
