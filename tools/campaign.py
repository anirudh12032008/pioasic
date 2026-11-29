"""Random lockstep campaign in chunks: python tools/campaign.py FIRST COUNT

Each chunk of 100 seeds is run on the model, replayed into the compiled RTL (build/replay/Vvtop)
and then its trace files are deleted. One line per chunk is appended to results/random.log.
A mismatch keeps its trace file and is logged with the seed, to be turned into a directed test.
"""
import pathlib
import subprocess
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]

import mktraces  # noqa: E402
import random_scenarios  # noqa: E402

if __name__ == "__main__":
    first, count = int(sys.argv[1]), int(sys.argv[2])
    work = ROOT / "build" / "traces" / "campaign"
    work.mkdir(parents=True, exist_ok=True)
    log = ROOT / "results" / "random.log"
    for start in range(first, first + count, 100):
        seeds = range(start, min(start + 100, first + count))
        files, clocks = [], 0
        for seed in seeds:
            trace = mktraces.record(lambda: random_scenarios.scenario(seed))[0]
            path = work / f"random.{seed}.bin"
            mktraces.write(path, trace)
            files.append(path)
            clocks += len(trace)
        r = subprocess.run([str(ROOT / "build/replay/Vvtop")] + [str(f) for f in files], capture_output=True, text=True)
        bad = [line for line in r.stdout.split("\n") if "MISMATCH" in line]
        line = f"{time.strftime('%Y-%m-%d %H:%M')} seeds {seeds[0]}..{seeds[-1]}: {clocks} clocks, {len(bad)} mismatching"
        with log.open("a") as f:
            f.write(line + "\n" + "".join(b + "\n" for b in bad))
        print(line, flush=True)
        for path in files:
            if not any(path.name in b for b in bad):
                path.unlink()
