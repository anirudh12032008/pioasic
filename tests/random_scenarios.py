"""Random legal programs with random configuration, pin activity and host traffic.

scenario(seed) runs one on the model through the normal bench. With Bench.recording set, the
same run becomes a trace that test/test.py replays into the RTL and compares at every clock.
"""
import random

from pioasic.bench import Bench
from pioasic.spec import SPEC

FORMS = list(SPEC.forms.values())


def random_word(rng, legal=0.97):
    if rng.random() > legal:
        return rng.randrange(65536)
    f = rng.choice(FORMS)
    vals = {name: (rng.choice(list(enum)) if enum else rng.randrange(1 << len(bits)))
            for name, (bits, enum) in f.fields.items()}
    if "count" in vals:                          # shift counts of exactly 1 and 32 (encoded 0) matter most
        vals["count"] = rng.choice([1, 0, vals["count"]])
    return f.encode(sd=rng.choice([0, 0, 0, rng.randrange(16)]), **vals)


def write_cfg(b, rng, eng):
    clk = (rng.choice([1, 1, 1, 2, 3, 5, 300]) << 16) | (rng.choice([0, 0, rng.randrange(256)]) << 8) | rng.randrange(32)
    b.xfer([0x20 | 0 << 2 | eng] + list(clk.to_bytes(4, "big")))
    for reg in (1, 2, 3):
        v = rng.getrandbits(32)
        if reg == 2 and rng.random() < 0.5:      # often a small wrap window, so loops happen
            lo = rng.randrange(60)
            v = (v & ~0xFFF) | lo | (lo + rng.randrange(1, 4)) << 6
        b.xfer([0x20 | reg << 2 | eng] + list(v.to_bytes(4, "big")))


def scenario(seed, steps=40):
    rng = random.Random(seed)
    b = Bench(half=rng.choice([2, 3, 4]))       # host SCK from clk/4 to clk/8
    mem = [random_word(rng) for _ in range(64)]
    b.xfer([0x10, 0] + [x for w in mem for x in (w >> 8, w & 255)])
    for eng in range(4):
        write_cfg(b, rng, eng)
    for reg in range(3):
        if rng.random() < 0.6:
            b.xfer([0x30 | reg] + list(rng.getrandbits(32).to_bytes(4, "big")))

    def wiggle(bench, uo, line):                 # the outside world: pins change now and then
        if rng.random() < 0.08:
            bench.ext ^= 1 << rng.randrange(8)
        if rng.random() < 0.05:
            bench.ui ^= 1 << rng.randrange(3, 8)
    b.wire = wiggle
    b.xfer([0x90, rng.randrange(16)])
    for _ in range(steps):
        op, eng = rng.randrange(12), rng.randrange(4)
        if op < 4:
            b.clk(rng.randrange(1, 120))
        elif op == 4:
            b.xfer([0x40 | eng] + [rng.randrange(256) for _ in range(4 * rng.randrange(1, 3))])
        elif op == 5:
            b.xfer([0x50 | eng], 4 * rng.randrange(1, 3))
        elif op == 6:
            b.xfer([0x70 | eng], 4)
            b.xfer([0x80], 4)
        elif op == 7:
            w = random_word(rng, legal=0.99)
            b.xfer([0x60 | eng, w >> 8, w & 255])
        elif op == 8:
            b.xfer([0xA0, rng.randrange(256), rng.randrange(256)])
        elif op == 9:
            b.xfer([0x90, (rng.randrange(16) if rng.random() < 0.3 else 0) << 4 | rng.randrange(16)])
        elif op == 10:
            write_cfg(b, rng, eng)
        else:
            w = random_word(rng)
            b.xfer([0x10, rng.randrange(64), w >> 8, w & 255])
    return b


def test_random_scenarios_run_on_the_model():
    for seed in range(20):
        scenario(seed)
