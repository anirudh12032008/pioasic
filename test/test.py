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
import test_programs
from pioasic.bench import Bench

ENGINE_REGS = ("pc", "x", "y", "isr", "osr", "t", "crc", "icnt", "ocnt", "dly")


def record(fn):
    Bench.recording = []
    try:
        fn()
    finally:
        traces, Bench.recording = Bench.recording, None
    return traces


async def replay(dut, trace, name):
    top = getattr(dut, "user_project", None)
    engines = None
    if top is not None and hasattr(top, "g_eng"):
        engines = [top.g_eng[i].u_engine for i in range(4)]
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
        if engines is not None:
            got = (int(top.flags.value), int(top.out_r.value), int(top.dir_r.value), int(top.run.value))
            assert got == (flags, out_r, dir_r, run), f"{name} clock {n}: flags/out/dir/run {got} != {(flags, out_r, dir_r, run)}"
            for i, e in enumerate(engines):
                if not (run >> i) & 1 and n % 16:
                    continue                 # idle engines are checked every 16th clock to save time
                got = tuple(int(getattr(e, r).value) for r in ENGINE_REGS)
                want = eng[i][:len(ENGINE_REGS)]
                assert got == want, f"{name} clock {n} engine {i}: {dict(zip(ENGINE_REGS, got))} != {dict(zip(ENGINE_REGS, want))}"
                levels = (int(e.tx_level_o.value), int(e.rx_level_o.value), int(e.fault.value))
                assert levels == eng[i][10:], f"{name} clock {n} engine {i}: fifo levels/fault {levels} != {eng[i][10:]}"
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


for _name, _fn in inspect.getmembers(test_programs, inspect.isfunction):
    if _name.startswith("test_"):
        globals()["lockstep_" + _name[5:]] = make("lockstep_" + _name[5:], _fn)


@cocotb.test()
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
