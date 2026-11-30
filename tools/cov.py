"""Functional coverage of the scenario suites, measured on the model. Run: make coverage"""
import inspect
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "tools"), str(ROOT / "tests")]

import random_scenarios  # noqa: E402
import test_corner  # noqa: E402
import test_devices  # noqa: E402
import test_programs  # noqa: E402
from pioasic.coverage import Coverage  # noqa: E402
from pioasic.model import NENG  # noqa: E402
from pioasic.model import Chip  # noqa: E402


def measure(run):
    cov = Coverage()
    original = Chip.__init__

    def init(self):
        original(self)
        self.cov = cov
    Chip.__init__ = init
    try:
        run()
    finally:
        Chip.__init__ = original
    return cov


def directed():
    for module in (test_programs, test_devices, test_corner):
        for name, fn in inspect.getmembers(module, inspect.isfunction):
            if name.startswith("test_") and fn.__module__ == module.__name__ \
                    and getattr(fn, "needs_engines", 1) <= NENG:
                fn()


if __name__ == "__main__":
    seeds = int(sys.argv[1]) if len(sys.argv) > 1 else 100
    suites = {"directed (programs, devices, corners)": measure(directed),
              f"random, seeds 0..{seeds - 1}": measure(lambda: [random_scenarios.scenario(s) for s in range(seeds)])}
    total = Coverage()
    for name, cov in suites.items():
        total.hits.update(cov.hits)
        hit, n, _ = cov.report()
        print(f"{name}: {hit}/{n} goals ({100 * hit / n:.1f} %)")
    hit, n, missed = total.report()
    print(f"together: {hit}/{n} goals ({100 * hit / n:.1f} %)")
    for g in missed:
        print("  missed:", " ".join(map(str, g)))
