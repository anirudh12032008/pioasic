/*
 * Copyright (c) 2026 Anirudh Sahu
 * SPDX-License-Identifier: Apache-2.0
 *
 * pioasic top level: four engines, a shared 64-word instruction memory, the pin registers,
 * the shared flags and the host SPI target. Follows Chip.step in tools/pioasic/model.py.
 *
 * Pins: ui_in[0] = host SCK, ui_in[1] = host MOSI, ui_in[2] = host CS (active low),
 *       uo_out[0] = host MISO, uo_out[1] = interrupt. Protocol pins P0-P7 are uio[7:0];
 *       P8-P15 read ui_in[7:0] and drive uo_out[7:0] (bits 0 and 1 belong to the host).
 */
`default_nettype none
module tt_um_anirudh12032008_pioasic (
    input  wire [7:0] ui_in,
    output wire [7:0] uo_out,
    input  wire [7:0] uio_in,
    output wire [7:0] uio_out,
    output wire [7:0] uio_oe,
    input  wire       ena,
    input  wire       clk,
    input  wire       rst_n
);
  // Number of engines built, 1 to 4. The host interface always has four engine slots; a slot
  // without an engine reads as zero and ignores writes.
  localparam int NENG = pio_isa_pkg::NENG;

  // reset: asserted asynchronously, released on a clock edge
  // verilator lint_off SYNCASYNCNET
  // rst_q[1] is the synchronised reset: a flop output that is used as an asynchronous reset. Intended.
  logic [1:0] rst_q;
  // verilator lint_on SYNCASYNCNET
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) rst_q <= 2'b00;
    else        rst_q <= {rst_q[0], 1'b1};
  end
  wire rn = rst_q[1];

  // ---------------- host interface ----------------
  logic [127:0] rx_word0, rx_word1, status;
  logic [31:0]  gstatus, h_wdata;
  logic [1:0]   h_eng, h_cfg_reg;
  logic [5:0]   h_mem_addr;
  logic [3:0]   h_glb_idx;
  logic [7:0]   h_fclr, h_fset;
  logic         h_miso, h_mem_we, h_cfg_we, h_glb_we, h_push, h_pop, h_exec, h_ctrl_we;
  pio_host_spi u_host (
    .clk(clk), .rst_n(rn), .sck_i(ui_in[0]), .mosi_i(ui_in[1]), .cs_n_i(ui_in[2]), .miso_o(h_miso),
    .rx_word0_i(rx_word0), .rx_word1_i(rx_word1), .status_i(status), .gstatus_i(gstatus),
    .wdata_o(h_wdata), .eng_o(h_eng), .mem_we_o(h_mem_we), .mem_addr_o(h_mem_addr),
    .cfg_we_o(h_cfg_we), .cfg_reg_o(h_cfg_reg), .glb_we_o(h_glb_we), .glb_idx_o(h_glb_idx),
    .push_o(h_push), .pop_o(h_pop), .exec_o(h_exec), .ctrl_we_o(h_ctrl_we), .fclr_o(h_fclr), .fset_o(h_fset)
  );

  // ---------------- instruction memory ----------------
  logic [15:0] mem [64];
  always_ff @(posedge clk or negedge rn) begin
    if (!rn) begin
      for (int i = 0; i < 64; i++) mem[i] <= 16'hF000;   // an illegal instruction: running into it faults
    end else if (h_mem_we) begin
      mem[h_mem_addr] <= h_wdata[15:0];
    end
  end

  // ---------------- shared state ----------------
  logic [7:0]  flags, od, irq_flags;
  logic [15:0] inv, out_r, dir_r, pad_out, s1, s2;
  logic [7:0]  pad_oe;
  logic [3:0]  run, irq_rxne;
  logic        irq_fault, pad_miso, pad_irq;
  wire  [15:0] pins = s2 ^ inv;

  // ---------------- engines ----------------
  logic [5:0]  pc       [NENG];
  logic [2:0]  tx_level [NENG];
  logic [2:0]  rx_level [NENG];
  logic [15:0] po_mask [NENG], po_val [NENG], po_tgl [NENG], pd_mask [NENG], pd_val [NENG],
               ps_mask [NENG], ps_val [NENG];
  logic [7:0]  f_set [NENG], f_clr [NENG], f_tgl [NENG];
  logic [3:0] fault, exec_stall, txover, rxover, rx_ne, tx_full;

  for (genvar g = 0; g < NENG; g++) begin : g_eng
    wire sel = (h_eng == 2'(g));
    logic [31:0] st;
    always_comb begin
      st = 32'd0;
      st[pio_isa_pkg::STATUS_FAULT_LO]      = fault[g];
      st[pio_isa_pkg::STATUS_EXEC_STALL_LO] = exec_stall[g];
      st[pio_isa_pkg::STATUS_TXOVER_LO]     = txover[g];
      st[pio_isa_pkg::STATUS_RXOVER_LO]     = rxover[g];
      st[pio_isa_pkg::STATUS_RUNNING_LO]    = run[g];
      st[pio_isa_pkg::STATUS_PC_HI:pio_isa_pkg::STATUS_PC_LO]             = pc[g];
      st[pio_isa_pkg::STATUS_RX_LEVEL_HI:pio_isa_pkg::STATUS_RX_LEVEL_LO] = rx_level[g];
      st[pio_isa_pkg::STATUS_TX_LEVEL_HI:pio_isa_pkg::STATUS_TX_LEVEL_LO] = tx_level[g];
    end
    assign status[32*g +: 32] = st;
    assign rx_ne[g]   = (rx_level[g] != 3'd0);
    assign tx_full[g] = (tx_level[g] == 3'd4);

    pio_engine u_engine (
      .clk(clk), .rst_n(rn), .run_i(run[g]), .eng_rst_i(h_ctrl_we && h_wdata[4 + g]),
      .instr_i(mem[pc[g]]), .exec_i(h_exec && sel), .exec_instr_i(h_wdata[15:0]),
      .pins_i(pins), .flags_i(flags),
      .cfg_we_i({4{h_cfg_we && sel}} & (4'd1 << h_cfg_reg)), .cfg_wd_i(h_wdata),
      .tx_push_i(h_push && sel), .tx_data_i(h_wdata), .rx_pop_i(h_pop && sel),
      .pc_o(pc[g]), .rx_word0_o(rx_word0[32*g +: 32]), .rx_word1_o(rx_word1[32*g +: 32]),
      .tx_level_o(tx_level[g]), .rx_level_o(rx_level[g]),
      .fault_o(fault[g]), .exec_stall_o(exec_stall[g]), .txover_o(txover[g]), .rxover_o(rxover[g]),
      .po_mask_o(po_mask[g]), .po_val_o(po_val[g]), .po_tgl_o(po_tgl[g]),
      .pd_mask_o(pd_mask[g]), .pd_val_o(pd_val[g]), .ps_mask_o(ps_mask[g]), .ps_val_o(ps_val[g]),
      .f_set_o(f_set[g]), .f_clr_o(f_clr[g]), .f_tgl_o(f_tgl[g])
    );
  end

  for (genvar g = NENG; g < 4; g++) begin : g_none
    assign status[32*g +: 32]   = 32'd0;
    assign rx_word0[32*g +: 32] = 32'd0;
    assign rx_word1[32*g +: 32] = 32'd0;
    assign fault[g]      = 1'b0;
    assign exec_stall[g] = 1'b0;
    assign txover[g]     = 1'b0;
    assign rxover[g]     = 1'b0;
    assign rx_ne[g]      = 1'b0;
    assign tx_full[g]    = 1'b0;
  end

  always_comb begin
    gstatus = 32'd0;
    gstatus[pio_isa_pkg::GSTATUS_FLAGS_HI:pio_isa_pkg::GSTATUS_FLAGS_LO]     = flags;
    gstatus[pio_isa_pkg::GSTATUS_FAULTS_HI:pio_isa_pkg::GSTATUS_FAULTS_LO]   = fault;
    gstatus[pio_isa_pkg::GSTATUS_RUN_HI:pio_isa_pkg::GSTATUS_RUN_LO]         = run;
    gstatus[pio_isa_pkg::GSTATUS_RX_NE_HI:pio_isa_pkg::GSTATUS_RX_NE_LO]     = rx_ne;
    gstatus[pio_isa_pkg::GSTATUS_TX_FULL_HI:pio_isa_pkg::GSTATUS_TX_FULL_LO] = tx_full;
  end

  // pin and flag writes: engine 0 first, engine 3 last, so the highest engine wins;
  // inside one engine the instruction's own write comes first and side-set goes on top
  logic [15:0] out_n, dir_n;
  logic [7:0]  flags_n;
  always_comb begin
    out_n   = out_r;
    dir_n   = dir_r;
    flags_n = flags;
    for (int i = 0; i < NENG; i++) begin
      out_n   = out_n ^ po_tgl[i];
      out_n   = (out_n & ~po_mask[i]) | po_val[i];
      dir_n   = (dir_n & ~pd_mask[i]) | pd_val[i];
      out_n   = (out_n & ~ps_mask[i]) | ps_val[i];
      flags_n = ((flags_n | f_set[i]) & ~f_clr[i]) ^ f_tgl[i];
    end
    flags_n = (flags_n & ~h_fclr) | h_fset;
  end

  wire irq = (|(flags & irq_flags)) || (|(rx_ne & irq_rxne)) || (irq_fault && (|fault));

  always_ff @(posedge clk or negedge rn) begin
    if (!rn) begin
      flags <= 8'd0; od <= 8'd0; irq_flags <= 8'd0; inv <= 16'd0; out_r <= 16'd0; dir_r <= 16'd0;
      pad_out <= 16'd0; pad_oe <= 8'd0; s1 <= 16'd0; s2 <= 16'd0; run <= 4'd0; irq_rxne <= 4'd0;
      irq_fault <= 1'b0; pad_miso <= 1'b0; pad_irq <= 1'b0;
    end else begin
      s1       <= {ui_in, uio_in};
      s2       <= s1;
      out_r    <= out_n;
      dir_r    <= dir_n;
      flags    <= flags_n;
      pad_out  <= out_r ^ inv;
      pad_oe   <= dir_r[7:0] & ~(od & out_r[7:0]);
      pad_irq  <= irq;
      pad_miso <= h_miso;
      if (h_ctrl_we) run <= h_wdata[3:0];
      if (h_glb_we && (h_glb_idx == 4'(pio_isa_pkg::PINOD_INDEX)))
        od <= h_wdata[pio_isa_pkg::PINOD_OD_HI:pio_isa_pkg::PINOD_OD_LO];
      if (h_glb_we && (h_glb_idx == 4'(pio_isa_pkg::PININV_INDEX)))
        inv <= h_wdata[pio_isa_pkg::PININV_INV_HI:pio_isa_pkg::PININV_INV_LO];
      if (h_glb_we && (h_glb_idx == 4'(pio_isa_pkg::IRQEN_INDEX))) begin
        irq_flags <= h_wdata[pio_isa_pkg::IRQEN_IRQ_FLAGS_HI:pio_isa_pkg::IRQEN_IRQ_FLAGS_LO];
        irq_rxne  <= h_wdata[pio_isa_pkg::IRQEN_IRQ_RXNE_HI:pio_isa_pkg::IRQEN_IRQ_RXNE_LO];
        irq_fault <= h_wdata[pio_isa_pkg::IRQEN_IRQ_FAULT_LO];
      end
    end
  end

  assign uo_out  = {pad_out[15:10], pad_irq, pad_miso};
  assign uio_out = pad_out[7:0];
  assign uio_oe  = pad_oe;

  // With fewer than four engines, the sticky bits of the empty slots are read by nothing.
  wire _unused = &{ena, pad_out[9:8], exec_stall, txover, rxover, 1'b0};
endmodule
`default_nettype wire
