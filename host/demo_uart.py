# Demo-board example (MicroPython on the RP2350 Tiny Tapeout demo board, with the Tiny Tapeout
# SDK, tt-micropython-firmware): select pioasic, clock it at 36 MHz, and send text out of the chip's
# UART on uo_out[4] at 115200 baud.
#
# Untested on hardware: no board or chip was available. The same library calls are tested against
# the model in tests/test_host.py.
#
# Pin numbers are the demo board's RP2350 GPIOs, from the SDK's src/ttboard/pins/gpio_map_dbv3.py:
#   ui_in[0..7] = GPIO 17-24 (RP2350 outputs), uo_out[0..7] = GPIO 33-40 (RP2350 inputs).
# pioasic's host interface is SCK = ui_in[0], MOSI = ui_in[1], CS = ui_in[2], MISO = uo_out[0].
# Software SPI is used because these pins were not checked against the RP2350's hardware SPI
# functions; it is slow, which this chip does not mind (it samples SPI with its own clock).
from machine import Pin, SoftSPI
from ttboard.demoboard import DemoBoard

from pioasic_host import Pioasic, machine_spi_xfer

SCK, MOSI, CS, MISO = 17, 18, 19, 33
CHIP_CLOCK_HZ = 36_000_000


def main(text=b"pioasic\n"):
    tt = DemoBoard.get()
    tt.shuttle.tt_um_anirudh12032008_pioasic.enable()
    tt.clock_project_PWM(CHIP_CLOCK_HZ)
    tt.reset_project(True)
    tt.reset_project(False)

    spi = SoftSPI(baudrate=500_000, polarity=0, phase=0, sck=Pin(SCK), mosi=Pin(MOSI), miso=Pin(MISO))
    chip = Pioasic(machine_spi_xfer(spi, Pin(CS, Pin.OUT, value=1)))
    chip.reset()
    chip.load("uart_tx")
    # 36 MHz / (8 ticks per bit * 115200) = 39.0625 -> 39 + 16/256.  TX is protocol pin 12 = uo_out[4]
    chip.start(0, "uart_tx", clkdiv=dict(div_int=39, div_frac=16),
               pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1), ctrl=dict(out_right=1))
    chip.exec(0, 0xA001)            # set pins, 1: the line idles high
    chip.run(0b0001)
    for byte in text:
        while chip.status(0)["tx_level"] == 4:
            pass
        chip.push(0, byte)


main()
