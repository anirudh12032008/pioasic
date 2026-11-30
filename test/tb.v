`default_nettype none
`timescale 1ns / 1ps

/* This testbench just instantiates the module and makes some convenient wires
   that can be driven / tested by the cocotb test.py.
*/
module tb ();

  // Dump the signals to a FST file. You can view it with gtkwave or surfer.
  // Waveforms are off by default because dumping every signal makes long lockstep runs
  // several times slower. Build with -DWAVES to get them.
`ifdef WAVES
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end
`endif

  // Wire up the inputs and outputs:
  reg clk;
  reg rst_n;
  reg ena;
  reg [7:0] ui_in;
  reg [7:0] uio_in;
  wire [7:0] uo_out;
  wire [7:0] uio_out;
  wire [7:0] uio_oe;

  // Replace tt_um_anirudh12032008_pioasic with your module name:
  tt_um_anirudh12032008_pioasic user_project (
      .ui_in  (ui_in),    // Dedicated inputs
      .uo_out (uo_out),   // Dedicated outputs
      .uio_in (uio_in),   // IOs: Input path
      .uio_out(uio_out),  // IOs: Output path
      .uio_oe (uio_oe),   // IOs: Enable path (active high: 0=input, 1=output)
      .ena    (ena),      // enable - goes high when design is selected
      .clk    (clk),      // clock
      .rst_n  (rst_n)     // not reset
  );

`ifndef GL_TEST
  // One wide bus per engine holding its registers, so the lockstep test reads a single value
  // per engine per clock. RTL simulation only: these names do not exist in the netlist.
  `define ENG_DBG(n) {user_project.g_eng[n].u_engine.pc, user_project.g_eng[n].u_engine.x, \
      user_project.g_eng[n].u_engine.y, user_project.g_eng[n].u_engine.isr, user_project.g_eng[n].u_engine.osr, \
      user_project.g_eng[n].u_engine.t, user_project.g_eng[n].u_engine.crc, user_project.g_eng[n].u_engine.icnt, \
      user_project.g_eng[n].u_engine.ocnt, user_project.g_eng[n].u_engine.dly, \
      user_project.g_eng[n].u_engine.tx_level_o, user_project.g_eng[n].u_engine.rx_level_o, \
      user_project.g_eng[n].u_engine.fault, \
      user_project.g_eng[n].u_engine.run, user_project.g_eng[n].u_engine.last, user_project.g_eng[n].u_engine.tap, \
      user_project.g_eng[n].u_engine.chg_wait, user_project.g_eng[n].u_engine.chg_ref, \
      user_project.g_eng[n].u_engine.exec_stall, user_project.g_eng[n].u_engine.txover, \
      user_project.g_eng[n].u_engine.rxover, user_project.g_eng[n].u_engine.div_cnt, \
      user_project.g_eng[n].u_engine.div_frac}
  wire [240:0] dbg_eng0;
  generate if (pio_isa_pkg::NENG > 0) begin : g_dbg0
    assign dbg_eng0 = `ENG_DBG(0);
  end else begin : g_nodbg0
    assign dbg_eng0 = 241'd0;
  end endgenerate
  wire [240:0] dbg_eng1;
  generate if (pio_isa_pkg::NENG > 1) begin : g_dbg1
    assign dbg_eng1 = `ENG_DBG(1);
  end else begin : g_nodbg1
    assign dbg_eng1 = 241'd0;
  end endgenerate
  wire [240:0] dbg_eng2;
  generate if (pio_isa_pkg::NENG > 2) begin : g_dbg2
    assign dbg_eng2 = `ENG_DBG(2);
  end else begin : g_nodbg2
    assign dbg_eng2 = 241'd0;
  end endgenerate
  wire [240:0] dbg_eng3;
  generate if (pio_isa_pkg::NENG > 3) begin : g_dbg3
    assign dbg_eng3 = `ENG_DBG(3);
  end else begin : g_nodbg3
    assign dbg_eng3 = 241'd0;
  end endgenerate
  wire [43:0]  dbg_top  = {user_project.flags, user_project.out_r, user_project.dir_r, user_project.run};
`endif

endmodule
