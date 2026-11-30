# Lockstep test: every scenario in tests/test_programs.py is first run on the Python model, which
# records its inputs, its pads and its internal state at every clock. The same inputs are then
# replayed into the design, and the pads (and, in RTL simulation, the internal registers) are
# compared at every clock. Works unchanged on the gate-level netlist, where only pads are compared.
import inspect
import os

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

import random_scenarios
import test_corner
import test_devices
import test_programs
from pioasic.bench import Bench
from pioasic.model import NENG

# (name, width) of the fields packed into tb.dbg_engN, most significant first; the model records them in this order
ENGINE_FIELDS = (("pc", 6), ("x", 32), ("y", 32), ("isr", 32), ("osr", 32), ("t", 16), ("crc", 32), ("icnt", 6),
                 ("ocnt", 6), ("dly", 4), ("tx_level", 3), ("rx_level", 3), ("fault", 1), ("run", 3), ("last", 1),
                 ("tap", 2), ("chg_wait", 1), ("chg_ref", 1), ("exec_stall", 1), ("txover", 1), ("rxover", 1),
                 ("div_cnt", 17), ("div_frac", 8))


def pack(values, fields):
    word = 0
    for v, (_, width) in zip(values, fields):
        word = (word << width) | v
    return word


def unpack(word, fields):
    out = {}
    for name, width in reversed(fields):
        out[name] = word & ((1 << width) - 1)
        word >>= width
    return {name: out[name] for name, _ in fields}


def record(fn):
    Bench.recording = []
    try:
        fn()
    finally:
        traces, Bench.recording = Bench.recording, None
    return traces


async def replay(dut, trace, name):
    dbg = [getattr(dut, f"dbg_eng{i}") for i in range(4)] if hasattr(dut, "dbg_eng0") else None
    dut.ena.value = 1
    dut.ui_in.value = 0b100
    dut.uio_in.value = 0xFF
    dut.rst_n.value = 0
    for _ in range(4):
        await FallingEdge(dut.clk)
    dut.rst_n.value = 1
    await FallingEdge(dut.clk)          # the reset synchroniser releases the design after two clocks
    await FallingEdge(dut.clk)
    for n, (ui, line, uo, out, oe, flags, out_r, dir_r, run, eng) in enumerate(trace):
        got = (int(dut.uo_out.value), int(dut.uio_out.value), int(dut.uio_oe.value))
        assert got == (uo, out, oe), f"{name} clock {n}: pads {got} != model {(uo, out, oe)}"
        if dbg is not None:
            got = int(dut.dbg_top.value)
            want = pack((flags, out_r, dir_r, run), (("flags", 8), ("out", 16), ("dir", 16), ("run", 4)))
            assert got == want, f"{name} clock {n}: flags/out/dir/run 0x{got:x} != model 0x{want:x}"
            for i in range(4):
                got, want = int(dbg[i].value), pack(eng[i], ENGINE_FIELDS)
                if got != want:
                    g, w = unpack(got, ENGINE_FIELDS), unpack(want, ENGINE_FIELDS)
                    diff = {k: (g[k], w[k]) for k in g if g[k] != w[k]}
                    raise AssertionError(f"{name} clock {n} engine {i}: (rtl, model) differ in {diff}")
        dut.ui_in.value = ui
        dut.uio_in.value = line
        await FallingEdge(dut.clk)


def make(name, fn):
    @cocotb.test(name=name)
    async def run(dut):
        cocotb.start_soon(Clock(dut.clk, 16666, unit="ps").start())
        traces = record(fn)
        total = 0
        for k, trace in enumerate(traces):
            await replay(dut, trace, f"{name}[{k}]")
            total += len(trace)
        dut._log.info(f"{name}: {len(traces)} run(s), {total} clocks compared")
    return run


# Gate-level simulation is far slower, so there it runs every example program and device scenario
# but leaves the alignment sweeps and the random programs to the RTL runs.
GATE_LEVEL = os.environ.get("GATES") == "yes"
for _module in (test_programs, test_devices) if GATE_LEVEL else (test_programs, test_devices, test_corner):
    for _name, _fn in inspect.getmembers(_module, inspect.isfunction):
        if _name.startswith("test_") and _fn.__module__ == _module.__name__ \
                and getattr(_fn, "needs_engines", 1) <= NENG:
            globals()["lockstep_" + _name[5:]] = make("lockstep_" + _name[5:], _fn)


@cocotb.test(skip=GATE_LEVEL)
async def lockstep_random(dut):
    """Random programs, configuration, pins and host traffic. SEEDS=first:count picks the seeds."""
    cocotb.start_soon(Clock(dut.clk, 16666, unit="ps").start())
    first, count = (int(v) for v in os.environ.get("SEEDS", "0:10").split(":"))
    total = 0
    for seed in range(first, first + count):
        trace = record(lambda: random_scenarios.scenario(seed))[0]
        await replay(dut, trace, f"random seed {seed}")
        total += len(trace)
    dut._log.info(f"random: seeds {first}..{first + count - 1}, {total} clocks compared")
