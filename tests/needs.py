"""Marks tests that need more engines than a smaller build has; they skip, in pytest and in cocotb."""
import pytest

from pioasic.model import NENG


def needs_engines(n):
    def mark(fn):
        fn.needs_engines = n
        return pytest.mark.skipif(NENG < n, reason=f"needs {n} engines; this build has {NENG}")(fn)
    return mark
