#!/bin/sh
# Usage: study/area.sh  -> prints a table of cell area (um^2) per configuration.
# Pre-layout numbers from Yosys + ABC against the CMOS5L typical liberty. Not the Tiny Tapeout flow.
LIB=pdk/sg13cmos5l_stdcell_typ_1p20V_25C.lib
run() { # label, top, chparams
  yosys -q -p "read_verilog study/probe.v; chparam $3 $2; synth -top $2 -flatten; dfflibmap -liberty $LIB; abc -liberty $LIB; opt_clean; tee -o $TMPDIR/stat.txt stat -liberty $LIB" >/dev/null 2>&1
  a=$(grep -E "Chip area" $TMPDIR/stat.txt | tail -1 | awk '{print $NF}')
  c=$(grep -E " cells$" $TMPDIR/stat.txt | tail -1 | awk '{print $1}')
  f=$(grep -E "dfrbp|sdf" $TMPDIR/stat.txt | awk '{s+=$1} END{print s+0}')
  printf "%-34s %10s um2 %7s cells %6s flops\n" "$1" "$a" "$c" "$f"
}
run "imem 32x16, 4 ports"   imem "-set N 32 -set AW 5"
run "imem 64x16, 4 ports"   imem "-set N 64 -set AW 6"
run "imem 64x16, 1 port"    imem "-set N 64 -set AW 6 -set P 1"
run "imem 96x16, 4 ports"   imem "-set N 96 -set AW 7"
run "imem 128x16, 4 ports"  imem "-set N 128 -set AW 7"
run "fifo 4x32"             fifo ""
run "fifo 8x32"             fifo "-set D 8 -set PW 3"
run "engine full"           engine ""
run "engine, 1-bit shifts"  engine "-set BARREL 0"
run "engine, no ALU"        engine "-set ALU 0"
run "engine, no CRC"        engine "-set CRC 0"
run "engine, 8-deep FIFOs"  engine "-set FD 8 -set FPW 3"
run "top: 4 eng, 64 instr"  top ""
run "top: 4 eng, 96 instr"  top "-set N 96 -set AW 7"
run "top: 4 eng, 128 instr" top "-set N 128 -set AW 7"
run "top: 3 eng, 64 instr"  top "-set NE 3"
run "top: 2 eng, 64 instr"  top "-set NE 2"
