# Week-one flow proof test: decode the fixed UART transmitter on uo_out[4].
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles

CLKS_PER_BIT = 521


@cocotb.test()
async def test_uart_sends_pioasic(dut):
    cocotb.start_soon(Clock(dut.clk, 16666, unit="ps").start())
    dut.ena.value = 1
    dut.ui_in.value = 0
    dut.uio_in.value = 0
    dut.rst_n.value = 0
    await ClockCycles(dut.clk, 5)
    dut.rst_n.value = 1

    async def tx():
        await ClockCycles(dut.clk, 1)
        return (int(dut.uo_out.value) >> 4) & 1

    got = []
    for _ in range(8):
        while await tx() == 1:          # wait for the start bit
            pass
        await ClockCycles(dut.clk, CLKS_PER_BIT // 2)
        byte = 0
        for i in range(8):
            await ClockCycles(dut.clk, CLKS_PER_BIT - 1)
            byte |= await tx() << i
        await ClockCycles(dut.clk, CLKS_PER_BIT - 1)
        assert await tx() == 1, "stop bit"
        got.append(byte)
    assert bytes(got) == b"pioasic\n", bytes(got)
