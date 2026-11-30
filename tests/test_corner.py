"""Directed corner cases that random programs rarely reach. Each is also a lockstep scenario."""
from pioasic.asm import assemble
from pioasic.bench import Bench
from needs import needs_engines
from pioasic.model import NENG

LAST = NENG - 1       # the highest engine that exists

ECHO = """
.wrap_target
    pull block
    mov isr, osr
    push block     [5]
.wrap
"""


def bench_with(text, engines=(0,), clkdiv=None, pins=None, ctrl=None):
    b = Bench()
    progs = assemble(text)
    b.load(progs)
    for e, p in zip(engines, progs):
        b.cfg(e, "CLKDIV", **(clkdiv or {}))
        b.cfg(e, "PINS", side_cnt=p.side_set, **(pins or {}))
        b.cfg(e, "CTRL", wrap_bot=p.wrap_bot, wrap_top=p.wrap_top, **(ctrl or {}))
        b.exec(e, f"jmp {p.origin}")
    return b


COUNTER = """
.wrap_target
    mov isr, x
    push noblock
    jmp x--, 0     [5]
.wrap
"""


def test_tx_fifo_push_and_pop_in_the_same_clock_keeps_order():
    """The host pushes a word every 256 clocks in one long burst; the engine pops one every 272.
    gcd(256, 272) = 16 and 272 / 16 = 17, so for one of 16 start shifts a push and a pop land on the
    same clock within 17 words."""
    echo_drop = ECHO.replace("push block", "push noblock")
    for offset in range(16):
        b = bench_with(echo_drop, clkdiv=dict(div_int=34))
        b.push(0, 0x1000)
        b.ctrl(run=1)
        b.clk(offset)
        sent = [0xA5000000 | offset << 8 | i for i in range(18)]
        b.push(0, *sent)
        assert b.pop(0, 4) == [0x1000] + sent[:3], offset      # the first four echoed, in order
        assert not b.status(0)["txover"]


def test_rx_fifo_push_and_pop_in_the_same_clock_keeps_order():
    """The engine pushes a falling count every 240 clocks; the host pops one word every 256 in a burst."""
    for offset in range(16):
        b = bench_with(COUNTER, clkdiv=dict(div_int=30))
        b.ctrl(run=1)
        b.clk(300 + offset)
        got = [w for w in b.pop(0, 16) if w]     # an empty FIFO reads as 0; the count never repeats
        signed = [w - (1 << 32) if w >> 31 else w for w in got]
        assert len(got) >= 10 and signed == sorted(signed, reverse=True) and len(set(got)) == len(got), (offset, got)


@needs_engines(2)
def test_highest_engine_wins_a_pin_conflict():
    b = bench_with(".program low\nset pins, 0\n.program high\nset pins, 1\n", engines=(0, LAST),
                   pins=dict(set_base=12, set_cnt=1))
    b.ctrl(run=1 | 1 << LAST)
    b.clk(20)
    assert b.uo >> 4 & 1 == 1                    # both write P12 every clock; the higher engine wins
    b.ctrl(run=0b0001)
    b.clk(20)
    assert b.uo >> 4 & 1 == 0


def test_host_overflow_and_underflow_are_reported_not_fatal():
    b = bench_with(ECHO)
    b.push(0, 1, 2, 3, 4, 5)                     # fifth word does not fit
    assert b.status(0)["txover"] and b.status(0)["tx_level"] == 4
    assert b.pop(0) == [0]                       # reading an empty RX FIFO returns 0
    b.ctrl(run=1)
    b.clk(100)
    assert b.pop(0, 4) == [1, 2, 3, 4]
    b.ctrl(run=1, reset=1)                       # reset clears the sticky bit
    assert not b.status(0)["txover"]


def test_illegal_instruction_faults_and_reset_recovers():
    b = bench_with("set x, 3\n")                 # the next word is unprogrammed memory: illegal
    b.glb("IRQEN", irq_fault=1)
    b.cfg(0, "CTRL", wrap_bot=0, wrap_top=63)
    b.ctrl(run=1)
    b.clk(10)
    st = b.status(0)
    assert st["fault"] and st["pc"] == 1
    assert b.uo >> 1 & 1 == 1                    # interrupt pin
    b.ctrl(run=0, reset=1)
    b.clk(4)
    assert not b.status(0)["fault"] and b.uo >> 1 & 1 == 0


def test_run_counter_saturates_in_both_modes():
    """Ten equal bits in a row: the run counter must stop at 7 and stay there, not wrap."""
    for run_eq in (0, 1):
        b = bench_with("crc in\nloop: in ones, 1\njmp run, hit\njmp loop\nhit: flag set 3\njmp loop\n",
                       clkdiv=dict(run_eq=run_eq, run_len=7))
        b.cfg(0, "CTRL", wrap_bot=0, wrap_top=63)
        b.ctrl(run=1)
        b.clk(80)
        assert b.gstatus()["flags"] == 8
        assert b.chip.eng[0].run == 7
