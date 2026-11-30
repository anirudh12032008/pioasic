# Demo-board example (MicroPython on the RP2350): send text out of the chip's UART at 115200 baud.
# Untested on hardware: no board was available. The same calls are tested against the model
# in tests/test_host.py. Pin numbers for SCK/MOSI/MISO/CS are those of the demo board's
# ui_in[0], ui_in[1], uo_out[0], ui_in[2]; check them against the board's pin map before use.
from machine import SPI, Pin

from pioasic_host import Pioasic, machine_spi_xfer


def main(spi_id, sck, mosi, miso, cs, text=b"pioasic\n"):
    spi = SPI(spi_id, baudrate=4_000_000, polarity=0, phase=0, sck=Pin(sck), mosi=Pin(mosi), miso=Pin(miso))
    chip = Pioasic(machine_spi_xfer(spi, Pin(cs, Pin.OUT, value=1)))
    chip.reset()
    chip.load("uart_tx")
    # 36 MHz / (8 ticks per bit * 115200) = 39.0625 -> 39 + 16/256.  TX is protocol pin 12 = uo_out[4]
    chip.start(0, "uart_tx", clkdiv=dict(div_int=39, div_frac=16),
               pins=dict(set_base=12, set_cnt=1, out_base=12, out_cnt=1), ctrl=dict(out_right=1))
    chip.exec(0, 0xA001)            # set pins, 1: line idles high
    chip.run(0b0001)
    for byte in text:
        while chip.status(0)["tx_level"] == 4:
            pass
        chip.push(0, byte)
