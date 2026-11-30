"""The engines talking to stand-in devices (tests/devices.py) that know only their own protocol."""
from devices import I2cSensor, JtagTap, SpiFlash, UartMonitor, Ws2812Strip
from test_programs import i2c_bench, i2c_word, setup


def test_uart_tx_at_115200_baud_from_36mhz():
    """Real divider: 36 MHz / (8 ticks x 115200) = 39.0625, so 39 + 16/256. Checks the fractional divider."""
    b, _ = setup(0, "uart_tx", clkdiv=dict(div_int=39, div_frac=16),
                 pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1), ctrl=dict(out_right=1),
                 extra=["set pins, 1"])
    mon = UartMonitor(clk_per_bit=round(36e6 / 115200))
    b.wire = lambda bench, uo, line: mon.step(uo >> 4 & 1)
    b.ctrl(run=1)
    b.push(0, 0x70, 0x69, 0x6F)
    b.clk(313 * 10 * 3 + 2000)
    assert mon.bytes == [0x70, 0x69, 0x6F] and mon.errors == []


def flash_bench(program):
    flash = SpiFlash(memory=[(7 * i + 3) & 0xFF for i in range(256)])
    b, prog = setup(0, f"spi:{program}", clkdiv=dict(div_int=4),
                    pins=dict(out_base=1, out_cnt=1, in_base=2, side_base=3, set_base=0, set_cnt=4),
                    ctrl=dict(autopull=1, autopush=1, pull_thresh=8, push_thresh=8),
                    extra=["set pindirs, 11 side 0", "set pins, 1 side 0"])
    b.cfg(0, "PINS", side_cnt=1, out_base=1, out_cnt=1, in_base=2, side_base=3, set_base=0, set_cnt=1)

    def wire(bench, uo, line):
        miso = flash.step(line & 1, line >> 3 & 1, line >> 1 & 1)
        bench.ext = (bench.ext & ~4) | miso << 2
    b.wire = wire
    b.ctrl(run=1)
    return b, flash


def spi_transfer(b, tx):
    b.exec(0, "set pins, 0 side 0", 1)          # chip select low
    rx = []
    for byte in tx:
        b.push(0, byte << 24)
        b.clk(8 * 16 + 40)
        rx += b.pop(0)
    b.exec(0, "set pins, 1 side 0", 1)
    return rx


def test_spi_flash_jedec_id_and_read():
    b, flash = flash_bench("spi_cpha0")
    assert spi_transfer(b, [0x9F, 0, 0, 0])[1:] == SpiFlash.JEDEC
    assert spi_transfer(b, [0x03, 0x00, 0x00, 0x10, 0, 0, 0, 0])[4:] == flash.mem[0x10:0x14]


def test_i2c_sensor_register_read_with_stretching():
    sensor = I2cSensor(address=0x48, registers=[0x11, 0x22, 0x33, 0x44], stretch=29)

    def wire(bench, uo, line):
        sda_low, scl_low = sensor.step(line >> 3 & 1, line >> 2 & 1)
        bench.ext = 0xFF & ~(int(sda_low) << 3) & ~(int(scl_low) << 2)
    b = i2c_bench(wire)
    b.push(0, i2c_word(0x90), i2c_word(0x01, restart=1), i2c_word(0x91))
    b.clk(2500)
    b.pop(0, 3)
    b.push(0, i2c_word(0xFF, ack=0), i2c_word(0xFF, ack=1, stop=1))
    b.clk(2500)
    assert [w >> 1 for w in b.pop(0, 2)] == [0x22, 0x33]
    assert sensor.log == ["S", 0x90, "A", 0x01, "A", "S", 0x91, "A", 0x22, "A", 0x33, "N", "P"]
    assert sensor.violations == []


def test_i2c_wrong_address_is_not_acknowledged():
    sensor = I2cSensor(address=0x48, registers=[0])

    def wire(bench, uo, line):
        sda_low, scl_low = sensor.step(line >> 3 & 1, line >> 2 & 1)
        bench.ext = 0xFF & ~(int(sda_low) << 3) & ~(int(scl_low) << 2)
    b = i2c_bench(wire)
    b.push(0, i2c_word(0x20, stop=1))
    b.clk(1500)
    assert b.pop(0)[0] & 1 == 1                 # the ACK slot stayed high: NACK reported to the host
    assert sensor.log == ["S", 0x20, "N", "P"]


def test_ws2812_timing_at_36mhz():
    """Real divider 4.5 (125 ns per tick at 36 MHz). The strip checks every pulse against the datasheet windows."""
    b, _ = setup(0, "ws2812", clkdiv=dict(div_int=4, div_frac=128), pins=dict(side_base=10),
                 ctrl=dict(autopull=1, pull_thresh=24))
    strip = Ws2812Strip(ns_per_clk=1e9 / 36e6)
    b.wire = lambda bench, uo, line: strip.step(uo >> 2 & 1)
    b.ctrl(run=1)
    colours = [0x00FF00, 0xA50F3C, 0xFFFFFF, 0x000001]
    b.push(0, *[c << 8 for c in colours])       # all four at once: the stream must have no gaps
    b.clk(4 * 24 * 75 + 4000)
    assert strip.violations == []
    assert strip.bits == [c >> i & 1 for c in colours for i in range(23, -1, -1)][:len(strip.bits)]
    assert len(strip.bits) >= 95 and strip.pixels()[:3] == colours[:3]


def test_jtag_read_idcode():
    tap = JtagTap(idcode=0x1234ABCD)
    b, _ = setup(0, "jtag", clkdiv=dict(div_int=4),
                 pins=dict(out_base=0, out_cnt=2, in_base=2, side_base=3, set_base=0, set_cnt=4),
                 ctrl=dict(out_right=1), extra=["set pindirs, 11 side 0"])

    def wire(bench, uo, line):
        tdo = tap.step(line >> 3 & 1, line >> 1 & 1, line & 1)
        bench.ext = (bench.ext & ~4) | tdo << 2
    b.wire = wire
    b.ctrl(run=1)
    tms = [1] * 5 + [0, 1, 0, 0] + [0] * 31 + [1] + [1, 0]     # reset, to Shift-DR, 32 bits, back to idle
    tdo = []
    for i in range(0, len(tms), 12):
        chunk = tms[i:i + 12]
        word = len(chunk) - 1
        for k, t in enumerate(chunk):
            word |= (t << 1) << (8 + 2 * k)                    # TDI is always 0
        b.push(0, word)
        b.clk(12 * 20 + 80)
        got = b.pop(0)[0]
        tdo += [got >> (len(chunk) - 1 - k) & 1 for k in range(len(chunk))]
    assert sum(bit << i for i, bit in enumerate(tdo[9:41])) == 0x1234ABCD
    assert tap.visited[-1] == "RTI" and "SDR" in tap.visited and "UDR" in tap.visited
