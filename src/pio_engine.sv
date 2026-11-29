// One execution engine. Behaviour is defined by tools/pioasic/model.py (Chip._engine and
// Chip._instr); this file follows it clock for clock. Everything is computed from the
// registers as they are before the clock edge.
`default_nettype none
module pio_engine (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        run_i,          // run bit from the host
  input  logic        eng_rst_i,      // host reset strobe: clears state and FIFOs, keeps configuration
  input  logic [15:0] instr_i,        // instruction memory at pc_o
  input  logic        exec_i,         // host-injected instruction this clock
  input  logic [15:0] exec_instr_i,
  input  logic [15:0] pins_i,         // synchronised, polarity-corrected pins P0..P15
  input  logic [7:0]  flags_i,
  input  logic [3:0]  cfg_we_i,
  input  logic [31:0] cfg_wd_i,
  input  logic        tx_push_i,      // host push request
  input  logic [31:0] tx_data_i,
  input  logic        rx_pop_i,       // host pop request
  output logic [5:0]  pc_o,
  output logic [31:0] rx_word0_o,
  output logic [31:0] rx_word1_o,
  output logic [2:0]  tx_level_o,
  output logic [2:0]  rx_level_o,
  output logic        fault_o,
  output logic        exec_stall_o,
  output logic        txover_o,
  output logic        rxover_o,
  // pin writes requested this clock: main write (value, toggle or direction), then side-set
  output logic [15:0] po_mask_o,
  output logic [15:0] po_val_o,
  output logic [15:0] po_tgl_o,
  output logic [15:0] pd_mask_o,
  output logic [15:0] pd_val_o,
  output logic [15:0] ps_mask_o,
  output logic [15:0] ps_val_o,
  output logic [7:0]  f_set_o,
  output logic [7:0]  f_clr_o,
  output logic [7:0]  f_tgl_o
);
  // ---------------- configuration ----------------
  logic [31:0] c_clkdiv, c_pins, c_ctrl, c_poly;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      c_clkdiv <= pio_isa_pkg::CLKDIV_RESET;
      c_pins   <= pio_isa_pkg::PINS_RESET;
      c_ctrl   <= pio_isa_pkg::CTRL_RESET;
      c_poly   <= pio_isa_pkg::POLY_RESET;
    end else begin
      if (cfg_we_i[pio_isa_pkg::CLKDIV_INDEX]) c_clkdiv <= cfg_wd_i;
      if (cfg_we_i[pio_isa_pkg::PINS_INDEX])   c_pins   <= cfg_wd_i;
      if (cfg_we_i[pio_isa_pkg::CTRL_INDEX])   c_ctrl   <= cfg_wd_i;
      if (cfg_we_i[pio_isa_pkg::POLY_INDEX])   c_poly   <= cfg_wd_i;
    end
  end

  wire [15:0] div_int   = c_clkdiv[pio_isa_pkg::CLKDIV_DIV_INT_HI:pio_isa_pkg::CLKDIV_DIV_INT_LO];
  wire [7:0]  div_fr    = c_clkdiv[pio_isa_pkg::CLKDIV_DIV_FRAC_HI:pio_isa_pkg::CLKDIV_DIV_FRAC_LO];
  wire        crc_ones  = c_clkdiv[pio_isa_pkg::CLKDIV_CRC_ONES_LO];
  wire        run_eq    = c_clkdiv[pio_isa_pkg::CLKDIV_RUN_EQ_LO];
  wire [2:0]  run_len   = c_clkdiv[pio_isa_pkg::CLKDIV_RUN_LEN_HI:pio_isa_pkg::CLKDIV_RUN_LEN_LO];
  wire [2:0]  side_cnt_r = c_pins[pio_isa_pkg::PINS_SIDE_CNT_HI:pio_isa_pkg::PINS_SIDE_CNT_LO];
  wire [3:0]  side_base = c_pins[pio_isa_pkg::PINS_SIDE_BASE_HI:pio_isa_pkg::PINS_SIDE_BASE_LO];
  wire [2:0]  set_cnt_r = c_pins[pio_isa_pkg::PINS_SET_CNT_HI:pio_isa_pkg::PINS_SET_CNT_LO];
  wire [3:0]  set_base  = c_pins[pio_isa_pkg::PINS_SET_BASE_HI:pio_isa_pkg::PINS_SET_BASE_LO];
  wire [4:0]  out_cnt_r = c_pins[pio_isa_pkg::PINS_OUT_CNT_HI:pio_isa_pkg::PINS_OUT_CNT_LO];
  wire [3:0]  out_base  = c_pins[pio_isa_pkg::PINS_OUT_BASE_HI:pio_isa_pkg::PINS_OUT_BASE_LO];
  wire [4:0]  in_cnt_r  = c_pins[pio_isa_pkg::PINS_IN_CNT_HI:pio_isa_pkg::PINS_IN_CNT_LO];
  wire [3:0]  in_base   = c_pins[pio_isa_pkg::PINS_IN_BASE_HI:pio_isa_pkg::PINS_IN_BASE_LO];
  wire        out_right = c_ctrl[pio_isa_pkg::CTRL_OUT_RIGHT_LO];
  wire        in_right  = c_ctrl[pio_isa_pkg::CTRL_IN_RIGHT_LO];
  wire        autopull  = c_ctrl[pio_isa_pkg::CTRL_AUTOPULL_LO];
  wire        autopush  = c_ctrl[pio_isa_pkg::CTRL_AUTOPUSH_LO];
  wire [4:0]  pull_th_r = c_ctrl[pio_isa_pkg::CTRL_PULL_THRESH_HI:pio_isa_pkg::CTRL_PULL_THRESH_LO];
  wire [4:0]  push_th_r = c_ctrl[pio_isa_pkg::CTRL_PUSH_THRESH_HI:pio_isa_pkg::CTRL_PUSH_THRESH_LO];
  wire [3:0]  jmp_pin   = c_ctrl[pio_isa_pkg::CTRL_JMP_PIN_HI:pio_isa_pkg::CTRL_JMP_PIN_LO];
  wire [5:0]  wrap_top  = c_ctrl[pio_isa_pkg::CTRL_WRAP_TOP_HI:pio_isa_pkg::CTRL_WRAP_TOP_LO];
  wire [5:0]  wrap_bot  = c_ctrl[pio_isa_pkg::CTRL_WRAP_BOT_HI:pio_isa_pkg::CTRL_WRAP_BOT_LO];

  // counts are clamped to what the hardware has; thresholds of 0 mean 32
  wire [2:0] side_cnt = (side_cnt_r > 3'd4) ? 3'd4 : side_cnt_r;
  wire [4:0] set_cnt  = (set_cnt_r > 3'd5) ? 5'd5 : {2'd0, set_cnt_r};
  wire [4:0] out_cnt  = (out_cnt_r > 5'd16) ? 5'd16 : out_cnt_r;
  wire [4:0] in_cnt   = (in_cnt_r > 5'd16) ? 5'd16 : in_cnt_r;
  wire [5:0] pull_th  = (pull_th_r == 5'd0) ? 6'd32 : {1'b0, pull_th_r};
  wire [5:0] push_th  = (push_th_r == 5'd0) ? 6'd32 : {1'b0, push_th_r};

  // ---------------- helpers ----------------
  function automatic logic [15:0] cntmask(input logic [4:0] n);   // n ones, n = 0..16
    begin
      cntmask = (16'd1 << n) - 16'd1;          // n = 16 shifts the 1 out, giving all ones
    end
  endfunction
  function automatic logic [15:0] rotl16(input logic [15:0] v, input logic [3:0] s);
    logic [31:0] d;
    begin
      d = {16'd0, v} << s;
      rotl16 = d[15:0] | d[31:16];
    end
  endfunction
  function automatic logic [31:0] mask32(input logic [5:0] n);    // n ones, n = 1..32
    begin
      mask32 = (32'd1 << n) - 32'd1;           // n = 32 shifts the 1 out, giving all ones
    end
  endfunction
  function automatic logic [31:0] rev32(input logic [31:0] v);
    begin
      for (int i = 0; i < 32; i++) rev32[i] = v[31 - i];
    end
  endfunction

  // ---------------- state ----------------
  logic [5:0]  pc, pc_n;
  logic [31:0] x, x_n, y, y_n, isr, isr_n, osr, osr_n, crc, crc_n;
  logic [5:0]  icnt, icnt_n, ocnt, ocnt_n;
  logic [15:0] t, t_n;
  logic [2:0]  run, run_n;
  logic        last, last_n;
  logic [1:0]  tap, tap_n;
  logic [3:0]  dly, dly_n;
  logic        chg_wait, chg_wait_n, chg_ref, chg_ref_n;
  logic        fault, fault_n, exec_stall, exec_stall_n, txover, rxover, rxover_n;
  logic [16:0] div_cnt, div_cnt_n;
  logic [7:0]  div_frac, div_frac_n;

  assign pc_o         = pc;
  assign fault_o      = fault;
  assign exec_stall_o = exec_stall;
  assign txover_o     = txover;
  assign rxover_o     = rxover;

  // ---------------- FIFOs ----------------
  logic [31:0] tx_head, tx_second_unused, rx_data;
  logic        tx_pop, rx_push;
  wire         tx_full  = (tx_level_o == 3'd4);
  wire         tx_empty = (tx_level_o == 3'd0);
  wire         rx_full  = (rx_level_o == 3'd4);
  pio_fifo u_tx (.clk(clk), .rst_n(rst_n), .clr_i(eng_rst_i), .push_i(tx_push_i && !tx_full), .data_i(tx_data_i),
                 .pop_i(tx_pop), .head_o(tx_head), .second_o(tx_second_unused), .level_o(tx_level_o));
  pio_fifo u_rx (.clk(clk), .rst_n(rst_n), .clr_i(eng_rst_i), .push_i(rx_push), .data_i(rx_data),
                 .pop_i(rx_pop_i && (rx_level_o != 3'd0)), .head_o(rx_word0_o), .second_o(rx_word1_o),
                 .level_o(rx_level_o));

  // ---------------- decode ----------------
  wire [15:0] cur = exec_i ? exec_instr_i : instr_i;
  logic        legal;
  logic [3:0]  sd;
  logic        is_jmp, is_wait_pin, is_wait_flag, is_wait_change, is_in, is_out, is_push, is_pull, is_mov, is_set,
               is_timer, is_flag, is_alu, is_crc, is_run_clr;
  logic [3:0]  jmp_cond;
  logic [5:0]  jmp_addr;
  logic        wp_timed, wp_pol, wp_abs, wf_timed, wf_pol, wc_timed;
  logic [3:0]  wp_index, wc_index;
  logic [2:0]  wf_index;
  logic [2:0]  in_src, out_dst, mov_dst, mov_src, set_dst, alu_op, alu_src, flag_index;
  logic [4:0]  in_count, out_count, set_value;
  logic        push_iffull, push_block, pull_ifempty, pull_block, alu_dst, crc_init;
  logic [1:0]  mov_op, flag_op, crc_tap;
  logic [7:0]  timer_value;
  pio_decode u_dec (
    .w(cur), .legal(legal), .sd(sd),
    .is_jmp(is_jmp), .jmp_cond(jmp_cond), .jmp_addr(jmp_addr),
    .is_wait_pin(is_wait_pin), .wait_pin_timed(wp_timed), .wait_pin_pol(wp_pol), .wait_pin_abs(wp_abs),
    .wait_pin_index(wp_index),
    .is_wait_flag(is_wait_flag), .wait_flag_timed(wf_timed), .wait_flag_pol(wf_pol), .wait_flag_index(wf_index),
    .is_wait_change(is_wait_change), .wait_change_timed(wc_timed), .wait_change_index(wc_index),
    .is_in(is_in), .in_src(in_src), .in_count(in_count),
    .is_out(is_out), .out_dst(out_dst), .out_count(out_count),
    .is_push(is_push), .push_iffull(push_iffull), .push_block(push_block),
    .is_pull(is_pull), .pull_ifempty(pull_ifempty), .pull_block(pull_block),
    .is_mov(is_mov), .mov_dst(mov_dst), .mov_op(mov_op), .mov_src(mov_src),
    .is_set(is_set), .set_dst(set_dst), .set_value(set_value),
    .is_timer(is_timer), .timer_value(timer_value),
    .is_flag(is_flag), .flag_op(flag_op), .flag_index(flag_index),
    .is_alu(is_alu), .alu_op(alu_op), .alu_dst(alu_dst), .alu_src(alu_src),
    .is_crc(is_crc), .crc_init(crc_init), .crc_tap(crc_tap),
    .is_run_clr(is_run_clr)
  );

  // ---------------- datapath values ----------------
  wire [4:0]  in_lsh  = 5'd16 - {1'b0, in_base};
  wire [15:0] rot     = (pins_i >> in_base) | (pins_i << in_lsh);   // pins rotated so that in_base is bit 0
  wire [31:0] in_pins = {16'd0, rot & cntmask(in_cnt)};
  wire        pin_j   = pins_i[jmp_pin];

  // side-set / delay split
  wire [2:0] room     = 3'd4 - side_cnt;
  wire [3:0] side_val = sd >> room;
  logic [3:0] dmask;
  assign dmask = 4'hF << room;
  wire [3:0] delay    = sd & ~dmask;

  // shift amounts: an encoded count of 0 means 32
  wire [5:0] in_nb  = (in_count == 5'd0) ? 6'd32 : {1'b0, in_count};
  wire [5:0] out_nb = (out_count == 5'd0) ? 6'd32 : {1'b0, out_count};

  logic [31:0] in_val;      // source of IN
  always_comb begin
    case (in_src)
      pio_isa_pkg::INSRC_PINS: in_val = in_pins;
      pio_isa_pkg::INSRC_X:    in_val = x;
      pio_isa_pkg::INSRC_Y:    in_val = y;
      pio_isa_pkg::INSRC_NULL: in_val = 32'd0;
      pio_isa_pkg::INSRC_ONES: in_val = 32'hFFFF_FFFF;
      pio_isa_pkg::INSRC_CRC:  in_val = crc;
      pio_isa_pkg::INSRC_T:    in_val = {16'd0, t};
      default:                 in_val = osr;
    endcase
  end
  wire [31:0] in_data = in_val & mask32(in_nb);
  wire [5:0]  in_lsh2 = 6'd32 - in_nb;
  wire [31:0] isr_sh  = in_right ? ((isr >> in_nb) | (in_data << in_lsh2)) : ((isr << in_nb) | in_data);
  logic [6:0] icnt_sum, ocnt_sum;
  assign icnt_sum = {1'b0, icnt} + {1'b0, in_nb};
  assign ocnt_sum = {1'b0, ocnt} + {1'b0, out_nb};
  wire [5:0] icnt_sh = (icnt_sum > 7'd32) ? 6'd32 : icnt_sum[5:0];
  wire [5:0] ocnt_sh = (ocnt_sum > 7'd32) ? 6'd32 : ocnt_sum[5:0];

  wire [5:0]  out_lsh  = 6'd32 - out_nb;
  wire [31:0] out_bits = out_right ? (osr & mask32(out_nb)) : (osr >> out_lsh);
  wire [31:0] osr_sh   = out_right ? (osr >> out_nb) : (osr << out_nb);

  wire [2:0] s_sel = is_alu ? alu_src : mov_src;   // MOV and ALU share the source table
  logic [31:0] s_val;
  always_comb begin
    case (s_sel)
      pio_isa_pkg::SRC_PINS: s_val = in_pins;
      pio_isa_pkg::SRC_X:    s_val = x;
      pio_isa_pkg::SRC_Y:    s_val = y;
      pio_isa_pkg::SRC_NULL: s_val = 32'd0;
      pio_isa_pkg::SRC_T:    s_val = {16'd0, t};
      pio_isa_pkg::SRC_CRC:  s_val = crc;
      pio_isa_pkg::SRC_ISR:  s_val = isr;
      default:               s_val = osr;
    endcase
  end
  logic [31:0] mov_val;
  always_comb begin
    case (mov_op)
      pio_isa_pkg::MOVOP_INV: mov_val = ~s_val;
      pio_isa_pkg::MOVOP_REV: mov_val = rev32(s_val);
      default:                mov_val = s_val;
    endcase
  end
  wire [31:0] alu_a = (alu_dst == pio_isa_pkg::ALUDST_X) ? x : y;
  logic [31:0] alu_r;
  always_comb begin
    case (alu_op)
      pio_isa_pkg::ALUOP_ADD: alu_r = alu_a + s_val;
      pio_isa_pkg::ALUOP_SUB: alu_r = alu_a - s_val;
      pio_isa_pkg::ALUOP_AND: alu_r = alu_a & s_val;
      pio_isa_pkg::ALUOP_OR:  alu_r = alu_a | s_val;
      pio_isa_pkg::ALUOP_XOR: alu_r = alu_a ^ s_val;
      pio_isa_pkg::ALUOP_SHL: alu_r = {s_val[30:0], 1'b0};
      pio_isa_pkg::ALUOP_SHR: alu_r = {1'b0, s_val[31:1]};
      default:                alu_r = {31'd0, ^s_val};
    endcase
  end

  logic cond;
  always_comb begin
    case (jmp_cond)
      pio_isa_pkg::COND_ALWAYS: cond = 1'b1;
      pio_isa_pkg::COND_NX:     cond = (x == 32'd0);
      pio_isa_pkg::COND_X_DEC:  cond = (x != 32'd0);
      pio_isa_pkg::COND_NY:     cond = (y == 32'd0);
      pio_isa_pkg::COND_Y_DEC:  cond = (y != 32'd0);
      pio_isa_pkg::COND_X_NE_Y: cond = (x != y);
      pio_isa_pkg::COND_PIN:    cond = pin_j;
      pio_isa_pkg::COND_NPIN:   cond = !pin_j;
      pio_isa_pkg::COND_NOSRE:  cond = (ocnt < pull_th);
      pio_isa_pkg::COND_TZ:     cond = (t == 16'd0);
      pio_isa_pkg::COND_NTZ:    cond = (t != 16'd0);
      pio_isa_pkg::COND_RUN:    cond = (run >= run_len);
      default:                  cond = !tx_empty;      // txne
    endcase
  end

  // CRC init value: ones from bit 31 down to the lowest set bit of the polynomial
  wire [31:0] crc_fill = c_poly | (~c_poly + 32'd1);

  // pin write placement
  wire [15:0] out_m = rotl16(cntmask(out_cnt), out_base);
  wire [15:0] set_m = rotl16(cntmask(set_cnt), set_base);
  wire [15:0] sid_m = rotl16(cntmask({2'd0, side_cnt}), side_base);
  wire [15:0] outv_out = rotl16(out_bits[15:0] & cntmask(out_cnt), out_base);
  wire [15:0] outv_mov = rotl16(mov_val[15:0] & cntmask(out_cnt), out_base);
  wire [15:0] setv     = rotl16({11'd0, set_value} & cntmask(set_cnt), set_base);
  wire [15:0] sidv     = rotl16({12'd0, side_val} & cntmask({2'd0, side_cnt}), side_base);

  // ---------------- one clock ----------------
  logic       running, tick, ev, stall, timeout, t_wr, tap_v, tap_bit, new_pc_v, wbit;
  logic [5:0] new_pc;
  logic [8:0] frac_sum;
  logic       wide_refill;

  always_comb begin
    pc_n = pc; x_n = x; y_n = y; isr_n = isr; osr_n = osr; crc_n = crc; icnt_n = icnt; ocnt_n = ocnt;
    t_n = t; run_n = run; last_n = last; tap_n = tap; dly_n = dly; chg_wait_n = chg_wait; chg_ref_n = chg_ref;
    fault_n = fault; exec_stall_n = exec_stall; rxover_n = rxover; div_cnt_n = div_cnt; div_frac_n = div_frac;
    stall = 1'b0; timeout = 1'b0; t_wr = 1'b0; tap_v = 1'b0; tap_bit = 1'b0; new_pc_v = 1'b0; new_pc = 6'd0;
    wbit = 1'b0; wide_refill = 1'b0;
    tx_pop = 1'b0; rx_push = 1'b0; rx_data = isr;
    po_mask_o = 16'd0; po_val_o = 16'd0; po_tgl_o = 16'd0; pd_mask_o = 16'd0; pd_val_o = 16'd0;
    ps_mask_o = 16'd0; ps_val_o = 16'd0; f_set_o = 8'd0; f_clr_o = 8'd0; f_tgl_o = 8'd0;

    // clock divider
    running  = run_i && !fault;
    tick     = running && (div_cnt <= 17'd1);
    frac_sum = {1'b0, div_frac} + {1'b0, div_fr};
    if (running) begin
      if (tick) begin
        div_frac_n = frac_sum[7:0];
        div_cnt_n  = {1'b0, div_int} + {16'd0, frac_sum[8]};
      end else begin
        div_cnt_n = div_cnt - 17'd1;
      end
    end

    ev = exec_i ? !fault : (tick && (dly == 4'd0));
    if (!exec_i && tick && (dly != 4'd0)) dly_n = dly - 4'd1;

    if (ev && !legal) fault_n = 1'b1;

    if (ev && legal) begin
      if (is_jmp) begin
        if (jmp_cond == pio_isa_pkg::COND_X_DEC) x_n = x - 32'd1;
        if (jmp_cond == pio_isa_pkg::COND_Y_DEC) y_n = y - 32'd1;
        if (cond) begin
          new_pc_v = 1'b1;
          new_pc   = jmp_addr;
        end
      end

      if (is_wait_pin) begin
        timeout = wp_timed && (t == 16'd0);
        wbit    = wp_abs ? pins_i[wp_index] : rot[wp_index];
        stall   = !((wbit == wp_pol) || timeout);
      end
      if (is_wait_flag) begin
        timeout = wf_timed && (t == 16'd0);
        stall   = !((flags_i[wf_index] == wf_pol) || timeout);
      end
      if (is_wait_change) begin
        timeout = wc_timed && (t == 16'd0);
        wbit    = rot[wc_index];
        stall   = !((chg_wait && (wbit != chg_ref)) || timeout);
        if (!chg_wait && !timeout && !exec_i) begin
          chg_wait_n = 1'b1;
          chg_ref_n  = wbit;
        end
      end

      if (is_in) begin
        if (autopush && (icnt_sh >= push_th)) begin
          if (rx_full) begin
            stall = 1'b1;
          end else begin
            rx_push = 1'b1;
            rx_data = isr_sh;
            isr_n   = 32'd0;
            icnt_n  = 6'd0;
          end
        end else begin
          isr_n  = isr_sh;
          icnt_n = icnt_sh;
        end
        if (!stall && (tap == pio_isa_pkg::TAP_IN)) begin
          tap_v   = 1'b1;
          tap_bit = in_data[0];
        end
      end

      if (is_out) begin
        if (autopull && (ocnt >= pull_th)) begin
          stall = 1'b1;                              // OSR empty: refill now if possible, retry next tick
          if (!tx_empty && !exec_i) begin
            tx_pop = 1'b1;
            osr_n  = tx_head;
            ocnt_n = 6'd0;
          end
        end else begin
          osr_n  = osr_sh;
          ocnt_n = ocnt_sh;
          case (out_dst)
            pio_isa_pkg::OUTDST_PINS: begin
              po_mask_o = out_m;
              po_val_o  = outv_out;
            end
            pio_isa_pkg::OUTDST_PINDIRS: begin
              pd_mask_o = out_m;
              pd_val_o  = outv_out;
            end
            pio_isa_pkg::OUTDST_X: x_n = out_bits;
            pio_isa_pkg::OUTDST_Y: y_n = out_bits;
            pio_isa_pkg::OUTDST_PC: begin
              new_pc_v = 1'b1;
              new_pc   = out_bits[5:0];
            end
            pio_isa_pkg::OUTDST_ISR: begin
              isr_n  = out_bits;
              icnt_n = out_nb;
            end
            pio_isa_pkg::OUTDST_T: begin
              t_n  = out_bits[15:0];
              t_wr = 1'b1;
            end
            default: ;                               // null
          endcase
          wide_refill = autopull && (ocnt_sh >= pull_th) && !tx_empty;
          if (wide_refill) begin
            tx_pop = 1'b1;
            osr_n  = tx_head;
            ocnt_n = 6'd0;
          end
          if (tap == pio_isa_pkg::TAP_OUT) begin
            tap_v   = 1'b1;
            tap_bit = out_bits[0];
          end
        end
      end

      if (is_push && !(push_iffull && (icnt < push_th))) begin
        if (rx_full) begin
          if (push_block) begin
            stall = 1'b1;
          end else begin
            rxover_n = 1'b1;
            isr_n    = 32'd0;
            icnt_n   = 6'd0;
          end
        end else begin
          rx_push = 1'b1;
          isr_n   = 32'd0;
          icnt_n  = 6'd0;
        end
      end

      if (is_pull && !(pull_ifempty && (ocnt < pull_th))) begin
        if (tx_empty) begin
          if (pull_block) begin
            stall = 1'b1;
          end else begin
            osr_n  = x;
            ocnt_n = 6'd0;
          end
        end else begin
          tx_pop = 1'b1;
          osr_n  = tx_head;
          ocnt_n = 6'd0;
        end
      end

      if (is_mov) begin
        case (mov_dst)
          pio_isa_pkg::MOVDST_PINS: begin
            po_mask_o = out_m;
            po_val_o  = outv_mov;
          end
          pio_isa_pkg::MOVDST_X: x_n = mov_val;
          pio_isa_pkg::MOVDST_Y: y_n = mov_val;
          pio_isa_pkg::MOVDST_T: begin
            t_n  = mov_val[15:0];
            t_wr = 1'b1;
          end
          pio_isa_pkg::MOVDST_CRC: crc_n = mov_val;
          pio_isa_pkg::MOVDST_PC: begin
            new_pc_v = 1'b1;
            new_pc   = mov_val[5:0];
          end
          pio_isa_pkg::MOVDST_ISR: begin
            isr_n  = mov_val;
            icnt_n = 6'd0;
          end
          default: begin
            osr_n  = mov_val;
            ocnt_n = 6'd0;
          end
        endcase
      end

      if (is_set) begin
        case (set_dst)
          pio_isa_pkg::SETDST_PINS: begin
            po_mask_o = set_m;
            po_val_o  = setv;
          end
          pio_isa_pkg::SETDST_PINDIRS: begin
            pd_mask_o = set_m;
            pd_val_o  = setv;
          end
          pio_isa_pkg::SETDST_TGL: po_tgl_o = setv;
          pio_isa_pkg::SETDST_X:   x_n = {27'd0, set_value};
          default:                 y_n = {27'd0, set_value};
        endcase
      end

      if (is_timer) begin
        t_n  = {8'd0, timer_value};
        t_wr = 1'b1;
      end

      if (is_flag) begin
        case (flag_op)
          pio_isa_pkg::FLAGOP_SET: f_set_o = 8'd1 << flag_index;
          pio_isa_pkg::FLAGOP_CLR: f_clr_o = 8'd1 << flag_index;
          default:                 f_tgl_o = 8'd1 << flag_index;
        endcase
      end

      if (is_alu) begin
        if (alu_dst == pio_isa_pkg::ALUDST_X) x_n = alu_r;
        else                                  y_n = alu_r;
      end

      if (is_crc) begin
        tap_n = crc_tap;
        if (crc_init) crc_n = crc_ones ? crc_fill : 32'd0;
      end

      if (is_run_clr) run_n = 3'd0;

      if (exec_i && stall) begin
        exec_stall_n = 1'b1;                         // dropped: nothing else happened
      end else begin
        if (tap_v) begin
          crc_n = {crc[30:0], 1'b0} ^ ((crc[31] ^ tap_bit) ? c_poly : 32'd0);
          if (run_eq) run_n = (tap_bit == last) ? ((run == 3'd7) ? 3'd7 : run + 3'd1) : 3'd1;
          else        run_n = tap_bit ? ((run == 3'd7) ? 3'd7 : run + 3'd1) : 3'd0;
          last_n = tap_bit;
        end
        if (side_cnt != 3'd0) begin
          ps_mask_o = sid_m;
          ps_val_o  = sidv;
        end
        if (!stall) begin
          chg_wait_n = 1'b0;
          if (exec_i) begin
            dly_n = 4'd0;
            if (new_pc_v) pc_n = new_pc;
          end else begin
            dly_n = delay;
            if (new_pc_v)             pc_n = new_pc;
            else if (pc == wrap_top)  pc_n = wrap_bot;
            else                      pc_n = pc + 6'd1;
          end
        end
      end
    end

    // the timer counts down on every tick unless this tick's instruction loaded it
    if (!exec_i && tick && !t_wr && (t != 16'd0)) t_n = t - 16'd1;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      pc <= 6'd0; x <= 32'd0; y <= 32'd0; isr <= 32'd0; osr <= 32'd0; crc <= 32'd0;
      icnt <= 6'd0; ocnt <= 6'd32; t <= 16'd0; run <= 3'd0; last <= 1'b0; tap <= 2'd0; dly <= 4'd0;
      chg_wait <= 1'b0; chg_ref <= 1'b0; fault <= 1'b0; exec_stall <= 1'b0; txover <= 1'b0; rxover <= 1'b0;
      div_cnt <= 17'd1; div_frac <= 8'd0;
    end else if (eng_rst_i) begin
      pc <= 6'd0; x <= 32'd0; y <= 32'd0; isr <= 32'd0; osr <= 32'd0; crc <= 32'd0;
      icnt <= 6'd0; ocnt <= 6'd32; t <= 16'd0; run <= 3'd0; last <= 1'b0; tap <= 2'd0; dly <= 4'd0;
      chg_wait <= 1'b0; chg_ref <= 1'b0; fault <= 1'b0; exec_stall <= 1'b0; txover <= 1'b0; rxover <= 1'b0;
      div_cnt <= 17'd1; div_frac <= 8'd0;
    end else begin
      pc <= pc_n; x <= x_n; y <= y_n; isr <= isr_n; osr <= osr_n; crc <= crc_n;
      icnt <= icnt_n; ocnt <= ocnt_n; t <= t_n; run <= run_n; last <= last_n; tap <= tap_n; dly <= dly_n;
      chg_wait <= chg_wait_n; chg_ref <= chg_ref_n; fault <= fault_n; exec_stall <= exec_stall_n;
      rxover <= rxover_n; div_cnt <= div_cnt_n; div_frac <= div_frac_n;
      if (tx_push_i && tx_full) txover <= 1'b1;
    end
  end

`ifdef FORMAL
  // Safety properties, proved for every state and every input by induction (formal/engine.sby).
  logic f_past;
  initial f_past = 1'b0;
  initial assume (!rst_n);
  always_ff @(posedge clk) f_past <= 1'b1;
  wire [233:0] f_state = {pc, x, y, isr, osr, crc, icnt, ocnt, t, run, last, tap, dly, chg_wait, chg_ref,
                          div_cnt, div_frac};
  wire f_quiet = fault || (!run_i && !exec_i);      // faulted, or halted with nothing injected
  always_ff @(posedge clk) begin
    if (rst_n) begin
      assert (icnt <= 6'd32);
      assert (ocnt <= 6'd32);
      assert (tx_level_o <= 3'd4);
      assert (rx_level_o <= 3'd4);
      // 1. a halted or faulted engine touches nothing outside itself
      if (f_quiet) begin
        assert ({po_mask_o, po_tgl_o, pd_mask_o, ps_mask_o} == 64'd0);
        assert ({f_set_o, f_clr_o, f_tgl_o} == 24'd0);
        assert (!tx_pop && !rx_push);
      end
      if (f_past && $past(rst_n)) begin
        if ($past(eng_rst_i)) begin
          // 2. the host's reset strobe always wins, whatever the engine was doing
          assert (pc == 6'd0 && !fault && !exec_stall && x == 32'd0 && y == 32'd0 && icnt == 6'd0 &&
                  ocnt == 6'd32 && t == 16'd0 && dly == 4'd0 && tx_level_o == 3'd0 && rx_level_o == 3'd0);
        end else begin
          // 3. an illegal instruction always faults, and a fault is permanent until reset
          if ($past(ev) && !$past(legal)) assert (fault);
          if ($past(fault)) assert (fault);
          // 4. a halted or faulted engine's state does not move
          if ($past(f_quiet)) assert (f_state == $past(f_state));
        end
      end
    end
  end
`endif
endmodule
`default_nettype wire
