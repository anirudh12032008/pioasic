// Wrapper for the compiled replay harness (test/replay.cpp): the design plus one bus per engine
// that carries its registers, so the harness can hash the whole state every clock.
`default_nettype none
module vtop (
  input  wire         clk,
  input  wire         rst_n,
  input  wire [7:0]   ui_in,
  input  wire [7:0]   uio_in,
  output wire [7:0]   uo_out,
  output wire [7:0]   uio_out,
  output wire [7:0]   uio_oe,
  output wire [255:0] dbg_eng0,
  output wire [255:0] dbg_eng1,
  output wire [255:0] dbg_eng2,
  output wire [255:0] dbg_eng3,
  output wire [63:0]  dbg_top
);
  tt_um_anirudh12032008_pioasic user_project (
    .ui_in(ui_in), .uo_out(uo_out), .uio_in(uio_in), .uio_out(uio_out), .uio_oe(uio_oe),
    .ena(1'b1), .clk(clk), .rst_n(rst_n)
  );
  `define ENG_DBG(n) {15'd0, user_project.g_eng[n].u_engine.pc, user_project.g_eng[n].u_engine.x, \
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
  generate if (pio_isa_pkg::NENG > 0) begin : g_dbg0
    assign dbg_eng0 = `ENG_DBG(0);
  end else begin : g_nodbg0
    assign dbg_eng0 = 256'd0;
  end endgenerate
  generate if (pio_isa_pkg::NENG > 1) begin : g_dbg1
    assign dbg_eng1 = `ENG_DBG(1);
  end else begin : g_nodbg1
    assign dbg_eng1 = 256'd0;
  end endgenerate
  generate if (pio_isa_pkg::NENG > 2) begin : g_dbg2
    assign dbg_eng2 = `ENG_DBG(2);
  end else begin : g_nodbg2
    assign dbg_eng2 = 256'd0;
  end endgenerate
  generate if (pio_isa_pkg::NENG > 3) begin : g_dbg3
    assign dbg_eng3 = `ENG_DBG(3);
  end else begin : g_nodbg3
    assign dbg_eng3 = 256'd0;
  end endgenerate
  assign dbg_top  = {20'd0, user_project.flags, user_project.out_r, user_project.dir_r, user_project.run};
endmodule
`default_nettype wire
