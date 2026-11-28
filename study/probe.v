// AREA PROBE ONLY. Not the real RTL: a structurally faithful sketch of the
// proposed engine, used to get cell-area numbers for docs/architecture.md.
// Behaviour is approximate and untested. Phase 3 replaces all of this.
`default_nettype none
module imem #(parameter N=64, AW=6, P=4)(input wire clk, input wire we, input wire [AW-1:0] wa,
  input wire [15:0] wd, input wire [P*AW-1:0] ra, output reg [P*16-1:0] rd);
  reg [15:0] m [0:N-1];
  integer i;
  always @(posedge clk) begin
    if (we) m[wa] <= wd;
    for (i=0;i<P;i=i+1) rd[16*i +: 16] <= m[ra[AW*i +: AW]];
  end
endmodule

module fifo #(parameter D=4, PW=2)(input wire clk, input wire rst_n, input wire push, input wire pop,
  input wire [31:0] din, output wire [31:0] dout, output wire full, output wire empty);
  reg [31:0] m [0:D-1]; reg [PW:0] wp, rp;
  assign empty = wp==rp;
  assign full  = (wp[PW]!=rp[PW]) && (wp[PW-1:0]==rp[PW-1:0]);
  assign dout  = m[rp[PW-1:0]];
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin wp<=0; rp<=0; end
    else begin if (push && !full) wp<=wp+1'b1; if (pop && !empty) rp<=rp+1'b1; end
  always @(posedge clk) if (push && !full) m[wp[PW-1:0]] <= din;
endmodule

module engine #(parameter AW=6, FD=4, FPW=2, BARREL=1, ALU=1, CRC=1)(
  input wire clk, input wire rst_n, input wire [15:0] instr, output wire [AW-1:0] pc_next,
  input wire [15:0] pins_in, input wire [7:0] flags, output reg [7:0] flag_set, output reg [7:0] flag_clr,
  output reg [15:0] po_val, output reg [15:0] po_mask, output reg [15:0] pd_val, output reg [15:0] pd_mask,
  output reg po_tgl,
  input wire [3:0] cfg_we, input wire [31:0] cfg_wd,
  input wire tx_push, input wire [31:0] tx_din, output wire tx_full,
  input wire rx_pop, output wire [31:0] rx_dout, output wire rx_empty,
  output wire [31:0] dbg);
  // ---- config (host written) ----
  reg [31:0] c_clk, c_pin, c_sh, c_poly;
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin c_clk<=32'h00010000; c_pin<=0; c_sh<=0; c_poly<=0; end
    else begin if (cfg_we[0]) c_clk<=cfg_wd; if (cfg_we[1]) c_pin<=cfg_wd;
               if (cfg_we[2]) c_sh<=cfg_wd;  if (cfg_we[3]) c_poly<=cfg_wd; end
  wire [15:0] div_i = c_clk[31:16]; wire [7:0] div_f = c_clk[15:8];
  wire en_run = c_clk[0];
  wire [3:0] in_base=c_pin[3:0], out_base=c_pin[7:4], set_base=c_pin[11:8], side_base=c_pin[15:12], jmp_pin=c_pin[19:16];
  wire [4:0] in_cnt=c_pin[24:20]; wire [1:0] side_cnt=c_pin[26:25];
  wire [4:0] push_th=c_sh[4:0], pull_th=c_sh[9:5];
  wire autopush=c_sh[10], autopull=c_sh[11], in_right=c_sh[12], out_right=c_sh[13];
  wire [AW-1:0] wrap_top=c_sh[14+:AW], wrap_bot=c_sh[22+:AW];
  wire [2:0] run_th=c_sh[30:28]; wire run_eq=c_sh[31];
  // ---- clock divider 16.8 ----
  reg [15:0] dcnt; reg [8:0] dfr;
  wire tick = en_run && (dcnt==0);
  wire [8:0] fr_n = {1'b0,dfr[7:0]} + {1'b0,div_f};
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin dcnt<=0; dfr<=0; end
    else if (tick) begin dcnt <= div_i - 16'd1 + {15'b0,fr_n[8]}; dfr<=fr_n; end
    else dcnt<=dcnt-16'd1;
  // ---- state ----
  reg [AW-1:0] pc; reg [31:0] x, y, isr, osr, crc; reg [5:0] icnt, ocnt; reg [15:0] tmr;
  reg [3:0] dly; reg [2:0] run; reg lastbit; reg [1:0] tap; reg [15:0] chg_ref; reg waiting;
  wire [3:0] op = instr[15:12]; wire [3:0] sd = instr[11:8]; wire [7:0] arg = instr[7:0];
  wire [4:0] n5 = arg[4:0]; wire [5:0] n = (n5==0) ? 6'd32 : {1'b0,n5};
  wire [2:0] sel = arg[7:5];
  wire [31:0] nmask = n[5] ? 32'hffffffff : ((32'd1 << n[4:0]) - 32'd1);
  // pins in: rotate by in_base, mask
  wire [31:0] pin_rot = {16'b0, ({pins_in,pins_in} >> in_base)};
  wire [31:0] pin_msk = pin_rot & ((in_cnt==0)? 32'h0000ffff : ((32'd1<<in_cnt)-32'd1));
  wire pin_j = pins_in[jmp_pin]; wire pin_w = pin_rot[arg[3:0]];
  // TX/RX fifos
  wire tx_empty, rx_full; wire [31:0] tx_dout; reg tx_pop, rx_push;
  fifo #(FD,FPW) txf(clk,rst_n,tx_push,tx_pop,tx_din,tx_dout,tx_full,tx_empty);
  fifo #(FD,FPW) rxf(clk,rst_n,rx_push,rx_pop,isr,rx_dout,rx_full,rx_empty);
  // sources
  reg [31:0] src;
  always @* case (op==4'h9 ? arg[2:0] : sel)
    3'd0: src=pin_msk; 3'd1: src=x; 3'd2: src=y; 3'd3: src=32'd0;
    3'd4: src={16'b0,tmr}; 3'd5: src=crc; 3'd6: src=isr; default: src=osr; endcase
  // ALU
  wire [31:0] aa = arg[4] ? y : x; reg [31:0] alu;
  generate if (ALU) begin : g_alu
    always @* case (arg[7:5])
      3'd0: alu=aa+src; 3'd1: alu=aa-src; 3'd2: alu=aa&src; 3'd3: alu=aa|src; 3'd4: alu=aa^src;
      3'd5: alu={src[30:0],1'b0}; 3'd6: alu={1'b0,src[31:1]}; default: alu={31'b0,^src}; endcase
  end else begin : g_noalu always @* alu=32'd0; end endgenerate
  // shifters
  wire [31:0] in_bits = (BARREL ? src : {31'b0,src[0]}) & nmask;
  wire [5:0] sn = BARREL ? n : 6'd1;
  wire [31:0] isr_sh = in_right ? ((isr >> sn) | (in_bits << (6'd32-sn))) : ((isr << sn) | in_bits);
  wire [31:0] out_bits = out_right ? (osr & nmask) : (osr >> (6'd32-sn));
  wire [31:0] osr_sh = out_right ? (osr >> sn) : (osr << sn);
  wire in_bit0 = in_bits[0]; wire out_bit0 = out_bits[0];
  // conditions
  wire [3:0] cc = {instr[13:12], instr[7:6]};
  reg cond;
  always @* case (cc)
    4'd0: cond=1'b1; 4'd1: cond=(x==0); 4'd2: cond=(x!=0); 4'd3: cond=(y==0); 4'd4: cond=(y!=0);
    4'd5: cond=(x!=y); 4'd6: cond=pin_j; 4'd7: cond=!pin_j; 4'd8: cond=(ocnt<{1'b0,pull_th});
    4'd9: cond=(icnt>={1'b0,push_th}); 4'd10: cond=(tmr==0); 4'd11: cond=(tmr!=0);
    4'd12: cond=(run>=run_th); 4'd13: cond=!tx_empty; 4'd14: cond=flags[arg[2:0]]; default: cond=rx_full; endcase
  wire is_jmp = (op[3:2]==2'b00);
  wire wsrc = (arg[6:5]==2'd0) ? pin_w : (arg[6:5]==2'd1) ? pins_in[arg[3:0]] :
              (arg[6:5]==2'd2) ? flags[arg[2:0]] : (pin_rot[15:0]!=chg_ref);
  wire wait_ok = (wsrc==arg[7]) || (op==4'h5 && tmr==0);
  wire stall = ((op==4'h4||op==4'h5) && !wait_ok) || (op==4'h8 && arg[5] && (arg[7] ? tx_empty : rx_full));
  wire adv = tick && (dly==0) && !stall;
  wire [AW-1:0] pc_inc = (pc==wrap_top) ? wrap_bot : pc+1'b1;
  assign pc_next = !adv ? pc : (is_jmp && cond) ? instr[AW-1:0] :
                   (op==4'h7 && sel==3'd5) ? out_bits[AW-1:0] : (op==4'h9 && arg[7:5]==3'd5) ? src[AW-1:0] : pc_inc;
  // crc step (one bit per shift)
  wire tapbit = (tap==2'd1) ? in_bit0 : out_bit0;
  wire fb = crc[31] ^ tapbit;
  wire [31:0] crc_n = CRC ? ({crc[30:0],1'b0} ^ (fb ? c_poly : 32'd0)) : crc;
  wire [15:0] v16 = (op==4'h7) ? out_bits[15:0] : (op==4'h9) ? src[15:0] : {11'b0,arg[4:0]};
  wire [15:0] cmask = (op==4'ha) ? 16'h001f : (n[5]|n[4]) ? 16'hffff : nmask[15:0];
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin pc<=0; x<=0; y<=0; isr<=0; osr<=0; crc<=0; icnt<=0; ocnt<=0; tmr<=0; dly<=0;
      run<=0; lastbit<=0; tap<=0; chg_ref<=0; waiting<=0; end
    else if (tick) begin
      if (tmr!=0) tmr<=tmr-16'd1;
      if (dly!=0) dly<=dly-4'd1;
      else begin
        waiting <= stall; if (!waiting) chg_ref<=pin_rot[15:0];
        if (!stall) begin
          pc<=pc_next; dly<= sd >> side_cnt;
          case (op)
            4'h6: begin isr<=isr_sh; icnt<=icnt+sn; if (tap==2'd1) begin crc<=crc_n; lastbit<=in_bit0;
                    run <= ((run_eq ? in_bit0==lastbit : in_bit0) ? run+3'd1 : 3'd0); end end
            4'h7: begin osr<=osr_sh; ocnt<=ocnt+sn; if (tap==2'd2) crc<=crc_n;
                    case (sel) 3'd1: x<=out_bits; 3'd2: y<=out_bits; 3'd6: isr<=out_bits; 3'd7: tmr<=out_bits[15:0]; default:; endcase end
            4'h8: if (arg[7]) begin if (!tx_empty) begin osr<=tx_dout; ocnt<=0; end end else begin isr<=0; icnt<=0; end
            4'h9: case (arg[7:5]) 3'd1: x<= arg[3] ? ~src : src; 3'd2: y<= arg[3] ? ~src : src; 3'd3: tmr<=src[15:0];
                    3'd4: crc<=src; 3'd6: begin isr<=src; icnt<=0; end 3'd7: begin osr<=src; ocnt<=0; end default:; endcase
            4'ha: case (sel) 3'd1: x<={27'b0,arg[4:0]}; 3'd2: y<={27'b0,arg[4:0]}; default:; endcase
            4'hb: tmr<={8'b0,arg};
            4'hd: if (arg[4]) y<=alu; else x<=alu;
            4'he: begin tap<=arg[1:0]; if (arg[2]) crc<={32{arg[3]}}; if (arg[4]) run<=0; end
            default:;
          endcase
          if (is_jmp && cc==4'd2) x<=x-32'd1;
          if (is_jmp && cc==4'd4) y<=y-32'd1;
        end
      end
    end
  // fifo strobes and pin writes (combinational, applied by top)
  wire [3:0] wbase = (op==4'ha) ? set_base : out_base;
  wire [31:0] v_rot = {16'b0,v16} << wbase; wire [31:0] m_rot = {16'b0,cmask} << wbase;
  wire [31:0] s_rot = {28'b0,sd} >> (3'd4 - {1'b0,side_cnt});
  wire [31:0] sv = s_rot << side_base; wire [31:0] sm = ((32'd1<<side_cnt)-32'd1) << side_base;
  always @* begin
    tx_pop=0; rx_push=0; po_val=0; po_mask=0; pd_val=0; pd_mask=0; po_tgl=0; flag_set=0; flag_clr=0;
    if (adv) begin
      if (op==4'h8 && arg[7]) tx_pop=1;
      if (op==4'h8 && !arg[7]) rx_push=1;
      if ((op==4'h7 && sel==3'd0) || (op==4'h9 && arg[7:5]==3'd0) || (op==4'ha && (sel==3'd0 || sel==3'd4)))
        begin po_val=v_rot[15:0]|v_rot[31:16]; po_mask=m_rot[15:0]|m_rot[31:16]; po_tgl=(op==4'ha && sel==3'd4); end
      if ((op==4'h7 && sel==3'd4) || (op==4'ha && sel==3'd3))
        begin pd_val=v_rot[15:0]|v_rot[31:16]; pd_mask=m_rot[15:0]|m_rot[31:16]; end
      po_val = po_val | sv[15:0] | sv[31:16]; po_mask = po_mask | sm[15:0] | sm[31:16];
      if (op==4'hc) begin if (arg[7:6]==2'd1) flag_clr = 8'd1<<arg[2:0]; else flag_set = 8'd1<<arg[2:0]; end
      if (op==4'h4 && arg[6:5]==2'd2 && arg[4]) flag_clr = 8'd1<<arg[2:0];
    end
  end
  assign dbg = {pc, 2'b0, icnt, ocnt, tx_empty, rx_full, waiting, lastbit} ^ x ^ y ^ crc ^ osr;
endmodule

module top #(parameter N=64, AW=6, NE=4, FD=4, FPW=2, BARREL=1, ALU=1, CRC=1)(
  input wire clk, input wire rst_n, input wire [7:0] ui_in, input wire [7:0] uio_in,
  output reg [7:0] uo_out, output reg [7:0] uio_out, output reg [7:0] uio_oe);
  // host SPI target (sketch): 8-bit command, 32-bit data, oversampled
  reg [2:0] sck_s, cs_s; reg [1:0] mosi_s; reg [39:0] sh; reg [5:0] bc; reg [31:0] rd_data;
  wire sck_r = sck_s[2:1]==2'b01, sck_f = sck_s[2:1]==2'b10, cs_act = !cs_s[1];
  wire wr = cs_act && sck_r && bc==6'd39; wire [7:0] cmd = sh[38:31]; wire [31:0] wdat = {sh[30:0],mosi_s[1]};
  reg [7:0] flags, irq_en; reg [15:0] in_s1, in_s2, od, inv; reg [15:0] out_r, dir_r; reg [NE-1:0] run_r;
  wire [NE*AW-1:0] ra; wire [NE*16-1:0] rd;
  imem #(N,AW,NE) mem(clk, wr && cmd[7:6]==2'b01, wdat[16+:AW], wdat[15:0], ra, rd);
  wire [NE*8-1:0] fs, fc; wire [NE*16-1:0] pv, pm, dv, dm; wire [NE-1:0] pt, txf, rxe; wire [NE*32-1:0] rxd, dbg;
  genvar g; generate for (g=0; g<NE; g=g+1) begin : e
    engine #(AW,FD,FPW,BARREL,ALU,CRC) u(clk, rst_n, rd[16*g+:16], ra[AW*g+:AW], in_s2 ^ inv, flags, fs[8*g+:8], fc[8*g+:8],
      pv[16*g+:16], pm[16*g+:16], dv[16*g+:16], dm[16*g+:16], pt[g],
      {4{wr && cmd[7:6]==2'b10 && cmd[5:4]==g}} & (4'd1<<cmd[1:0]), wdat,
      wr && cmd[7:6]==2'b11 && cmd[5:4]==g, wdat, txf[g],
      cs_act && sck_r && bc==6'd7 && sh[6:5]==2'b00 && {sh[0],mosi_s[1]}==g, rxd[32*g+:32], rxe[g], dbg[32*g+:32]);
  end endgenerate
  integer i; reg [15:0] o_n, d_n; reg [7:0] f_n;
  always @* begin o_n=out_r; d_n=dir_r; f_n=flags;
    for (i=0;i<NE;i=i+1) begin
      o_n = pt[i] ? (o_n ^ (pv[16*i+:16] & pm[16*i+:16])) : ((o_n & ~pm[16*i+:16]) | (pv[16*i+:16] & pm[16*i+:16]));
      d_n = (d_n & ~dm[16*i+:16]) | (dv[16*i+:16] & dm[16*i+:16]);
      f_n = (f_n | fs[8*i+:8]) & ~fc[8*i+:8]; end end
  always @(posedge clk or negedge rst_n)
    if (!rst_n) begin sck_s<=0; cs_s<=3'b111; mosi_s<=0; sh<=0; bc<=0; flags<=0; irq_en<=0; in_s1<=0; in_s2<=0;
      od<=0; inv<=0; out_r<=0; dir_r<=0; run_r<=0; uo_out<=0; uio_out<=0; uio_oe<=0; rd_data<=0; end
    else begin
      sck_s<={sck_s[1:0],ui_in[0]}; cs_s<={cs_s[1:0],ui_in[2]}; mosi_s<={mosi_s[0],ui_in[1]};
      in_s1<={ui_in,uio_in}; in_s2<=in_s1; out_r<=o_n; dir_r<=d_n; flags<=f_n;
      if (!cs_act) bc<=0; else if (sck_r) begin sh<={sh[38:0],mosi_s[1]}; bc<=bc+6'd1; end
      if (cs_act && sck_r && bc==6'd7) rd_data <= sh[6] ? {flags,irq_en,txf,rxe,8'b0} ^ dbg[32*sh[1:0]+:32] : rxd[32*sh[1:0]+:32];
      else if (cs_act && sck_f) rd_data<={rd_data[30:0],1'b0};
      if (wr && cmd[7:6]==2'b00) case (cmd[1:0]) 2'd0: od<=wdat[15:0]; 2'd1: inv<=wdat[15:0];
        2'd2: irq_en<=wdat[7:0]; default: run_r<=wdat[NE-1:0]; endcase
      uio_out <= out_r[7:0]; uio_oe <= dir_r[7:0] & ~(od[7:0] & out_r[7:0]);
      uo_out <= {out_r[15:10], |(flags & irq_en), rd_data[31]};
    end
endmodule
