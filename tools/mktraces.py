"""Runs scenarios on the model and writes one trace file per bench for test/replay.cpp.

  python tools/mktraces.py OUTDIR directed          every program, device and corner scenario
  python tools/mktraces.py OUTDIR random FIRST N    random scenarios, seeds FIRST .. FIRST+N-1
"""
import inspect
import pathlib
import struct
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]

import random_scenarios  # noqa: E402
import test_corner  # noqa: E402
import test_devices  # noqa: E402
import test_programs  # noqa: E402
from pioasic.bench import Bench  # noqa: E402
from pioasic.model import NENG  # noqa: E402

# widths of the fields in vtop.dbg_engN, most significant first (the model records them in this order)
ENGINE_WIDTHS = (6, 32, 32, 32, 32, 16, 32, 6, 6, 4, 3, 3, 1, 3, 1, 2, 1, 1, 1, 1, 1, 17, 8)
TOP_WIDTHS = (8, 16, 16, 4)


def pack(values, widths):
    word = 0
    for v, w in zip(values, widths):
        word = (word << w) | v
    return word


def write(path, trace):
    out = bytearray(b"PIOT" + struct.pack("<I", len(trace)))
    for ui, line, uo, pad_out, oe, flags, out_r, dir_r, run, eng in trace:
        state = b"".join(pack(e, ENGINE_WIDTHS).to_bytes(32, "little") for e in eng)
        state += pack((flags, out_r, dir_r, run), TOP_WIDTHS).to_bytes(8, "little")
        out += struct.pack("<5BI", ui, line, uo, pad_out, oe, zlib.crc32(state))
    path.write_bytes(out)


def record(fn):
    Bench.recording = []
    try:
        fn()
    finally:
        traces, Bench.recording = Bench.recording, None
    return traces


if __name__ == "__main__":
    outdir = pathlib.Path(sys.argv[1])
    outdir.mkdir(parents=True, exist_ok=True)
    for old in outdir.glob("*.bin"):      # stale traces from renamed tests or another engine count
        old.unlink()
    clocks = 0
    if sys.argv[2] == "directed":
        for module in (test_programs, test_devices, test_corner):
            for name, fn in inspect.getmembers(module, inspect.isfunction):
                if name.startswith("test_") and fn.__module__ == module.__name__ \
                    and getattr(fn, "needs_engines", 1) <= NENG:
                    for k, trace in enumerate(record(fn)):
                        write(outdir / f"{name[5:]}.{k}.bin", trace)
                        clocks += len(trace)
    else:
        first, count = int(sys.argv[3]), int(sys.argv[4])
        for seed in range(first, first + count):
            trace = record(lambda: random_scenarios.scenario(seed))[0]
            write(outdir / f"random.{seed}.bin", trace)
            clocks += len(trace)
    print(f"{sys.argv[2]}: {clocks} clocks written to {outdir}")
