"""The MicroPython host library (host/) driving the model through its SPI pins."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "host"))

from devices import UartMonitor  # noqa: E402
from needs import needs_engines  # noqa: E402
from pioasic.asm import assemble  # noqa: E402
from pioasic.bench import Bench  # noqa: E402
from pioasic_host import Pioasic  # noqa: E402


def chip_on_bench():
    b = Bench()
    return b, Pioasic(lambda tx, nread: bytes(b.xfer(list(tx), nread)[0]))


def test_host_library_sends_uart_text():
    b, chip = chip_on_bench()
    chip.reset()
    chip.load("ws2812")                       # something else first, so uart_tx is relocated
    assert chip.load("uart_tx") == 4
    chip.start(0, "uart_tx", clkdiv=dict(div_int=39, div_frac=16),
               pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1), ctrl=dict(out_right=1))
    chip.exec(0, assemble("set pins, 1")[0].words[0])
    # The TX pad is low from reset until the line above runs, which a receiver sees as a break.
    # The monitor is attached after that, as a real receiver would be enabled after setup.
    mon = UartMonitor(clk_per_bit=round(36e6 / 115200))
    b.wire = lambda bench, uo, line: mon.step(uo >> 4 & 1)
    b.clk(600)
    chip.run(0b0001)
    for byte in b"pio":
        chip.push(0, byte)
    b.clk(313 * 10 * 3 + 2000)
    assert bytes(mon.bytes) == b"pio" and mon.errors == []
    assert chip.gstatus()["run"] == 1 and chip.status(0)["fault"] == 0


@needs_engines(2)
def test_host_library_echo_and_reset():
    b, chip = chip_on_bench()
    chip.reset()
    chip.load("echo", assemble("loop: pull block\nmov isr, osr\npush block\njmp loop")[0].words)
    chip.load("echo2", assemble("loop: pull block\nmov isr, ~osr\npush block\njmp loop")[0].words)
    chip.cfg(0, "CTRL", wrap_bot=0, wrap_top=63)
    chip.cfg(1, "CTRL", wrap_bot=0, wrap_top=63)
    chip.exec(1, assemble("jmp 4")[0].words[0])
    chip.run(0b0011)
    chip.push(0, 0xDEADBEEF)
    chip.push(1, 0x0000FFFF)
    assert chip.read(0) == [0xDEADBEEF]
    assert chip.read(1) == [0xFFFF0000]       # the relocated jump in the second copy works
    chip.reset()
    assert chip.gstatus()["run"] == 0 and chip.status(0)["pc"] == 0
