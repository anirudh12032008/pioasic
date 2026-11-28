"""Property tests: the assembler and disassembler agree on every word, and nothing crashes the model."""
from hypothesis import given, settings, strategies as st

from pioasic.asm import AsmError, assemble, disassemble
from pioasic.model import FIFO_DEPTH, Chip
from pioasic.spec import SPEC

LEGAL = [w for w in range(65536) if SPEC.decode(w) is not None]


def test_spec_patterns_do_not_overlap():
    SPEC.check()


def test_every_legal_word_round_trips_for_every_side_set_width():
    for side_set in range(5):
        src = f".side_set {side_set}\n"
        for chunk in range(0, len(LEGAL), 64):
            words = LEGAL[chunk:chunk + 64]
            text = src + "\n".join(disassemble(w, side_set) for w in words)
            assert assemble(text)[0].words == words


def test_illegal_words_disassemble_as_data():
    illegal = [w for w in range(65536) if SPEC.decode(w) is None]
    assert illegal and all(disassemble(w).startswith(".word") for w in illegal)


@given(st.lists(st.sampled_from(LEGAL), min_size=1, max_size=64), st.integers(0, 4))
def test_random_programs_round_trip(words, side_set):
    text = f".side_set {side_set}\n" + "\n".join(disassemble(w, side_set) for w in words)
    assert assemble(text)[0].words == words


@given(st.text(max_size=200))
def test_assembler_rejects_garbage_cleanly(text):
    try:
        assemble(text)
    except AsmError:
        pass                                   # a clear error is fine; any other exception is a bug


def test_error_messages_name_file_and_line():
    for bad, needle in (("jmp nowhere", "unknown name 'nowhere'"), ("in pins, 33", "must be 1 to 32"),
                        ("mov q, x", "not a valid mov destination"), (".side_set 1\nnop", "needs 'side n'"),
                        ("nop [16]", "too long"), ("frob x", "unknown instruction")):
        try:
            assemble(bad, "t.pasm")
        except AsmError as e:
            assert "t.pasm:" in str(e) and needle in str(e), str(e)
        else:
            raise AssertionError(bad)


words32 = st.integers(0, 0xFFFFFFFF)


@settings(max_examples=150, deadline=None)
@given(mem=st.lists(st.one_of(st.sampled_from(LEGAL), st.integers(0, 0xFFFF)), min_size=64, max_size=64),
       cfgs=st.lists(st.tuples(words32, words32, words32, words32), min_size=4, max_size=4),
       glbs=st.tuples(words32, words32, words32),
       stim=st.lists(st.tuples(st.integers(0, 255), st.integers(0, 255)), min_size=50, max_size=400),
       tx=st.lists(words32, max_size=8), run=st.integers(0, 15))
def test_random_programs_never_crash_the_model(mem, cfgs, glbs, stim, tx, run):
    """Any memory image, any configuration and any pin activity: the model keeps its invariants."""
    chip = Chip()
    chip.mem = list(mem)
    for e, regs in zip(chip.eng, cfgs):
        for name, value in zip(SPEC.regs, regs):
            e.cfg[name] = SPEC.reg_fields(name, value)
        e.tx = list(tx[:FIFO_DEPTH])
    for name, value in zip(SPEC.gregs, glbs):
        chip.glb[name] = SPEC.reg_fields(name, value, SPEC.gregs)
    chip.run = run
    for ui, uio in stim:                       # ui also wiggles the host SPI pins with random bytes
        chip.step(ui, uio)
        uo, out, oe = chip.outputs()
        assert 0 <= uo < 256 and 0 <= out < 256 and 0 <= oe < 256
        assert 0 <= chip.flags < 256
        for e in chip.eng:
            assert len(e.tx) <= FIFO_DEPTH and len(e.rx) <= FIFO_DEPTH
            assert 0 <= e.pc < 64 and 0 <= e.icnt <= 32 and 0 <= e.ocnt <= 32
            assert all(0 <= r <= 0xFFFFFFFF for r in (e.x, e.y, e.isr, e.osr, e.crc)) and 0 <= e.t <= 0xFFFF
            assert 0 <= e.run <= 7 and 0 <= e.dly <= 15
        chip.gstatus(), [chip.status(n) for n in range(4)]
