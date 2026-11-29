"""The generated RTL decoder against the Python decoder, for all 65,536 words.

Both come from the spec, but through different code: gen.py's pattern emitter on one side and
Spec.decode on the other. Any disagreement means one of them misreads the spec.
"""
import pathlib
import shutil
import subprocess

import pytest

from pioasic.spec import SPEC

ROOT = pathlib.Path(__file__).resolve().parents[1]
FORMS = list(SPEC.forms)

TB = """
module tb;
  reg [15:0] w;
  wire legal;
  wire [%d:0] hot;
  pio_decode dut (.w(w), .legal(legal), %s);
  integer i;
  initial begin
    for (i = 0; i < 65536; i = i + 1) begin
      w = i[15:0];
      #1 $display("%%b %%b", legal, hot);
    end
  end
endmodule
"""


@pytest.mark.skipif(shutil.which("iverilog") is None, reason="needs Icarus Verilog")
def test_rtl_decoder_matches_spec_for_every_word(tmp_path):
    ports = ", ".join(f".is_{name}(hot[{i}])" for i, name in enumerate(FORMS))
    (tmp_path / "tb.v").write_text(TB % (len(FORMS) - 1, ports))
    out = tmp_path / "tb.vvp"
    subprocess.run(["iverilog", "-g2012", "-o", out, ROOT / "src/pio_isa_pkg.sv", ROOT / "src/pio_decode.sv",
                    tmp_path / "tb.v"], check=True, capture_output=True)
    lines = subprocess.run(["vvp", out], check=True, capture_output=True, text=True).stdout.split("\n")[:65536]
    assert len(lines) == 65536
    for word, line in enumerate(lines):
        legal, hot = line.split()
        d = SPEC.decode(word)
        want = 0 if d is None else 1 << FORMS.index(d[0])
        assert (int(legal), int(hot, 2)) == (int(d is not None), want), f"word 0x{word:04x}"
