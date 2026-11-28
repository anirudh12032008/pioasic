/*
 * Copyright (c) 2026 Anirudh Sahu
 * SPDX-License-Identifier: Apache-2.0
 *
 * Week-one flow proof: a fixed UART transmitter on uo_out[4] (115200 8N1 at 60 MHz)
 * that sends "pioasic\n" forever. It exists to prove the Tiny Tapeout flow end to end
 * before the programmable design replaces it.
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
  localparam [9:0] CLKS_PER_BIT = 10'd521;   // 60 MHz / 115200 = 520.8

  reg [9:0] div;
  reg [3:0] bit_idx;                          // 0 = start, 1-8 = data, 9 = stop
  reg [2:0] char_idx;
  reg       tx;

  reg [7:0] ch;
  always @* begin
    case (char_idx)
      3'd0: ch = "p";
      3'd1: ch = "i";
      3'd2: ch = "o";
      3'd3: ch = "a";
      3'd4: ch = "s";
      3'd5: ch = "i";
      3'd6: ch = "c";
      default: ch = 8'h0a;
    endcase
  end
  wire [9:0] frame = {1'b1, ch, 1'b0};

  always @(posedge clk) begin
    if (!rst_n) begin
      div      <= 10'd0;
      bit_idx  <= 4'd0;
      char_idx <= 3'd0;
      tx       <= 1'b1;
    end else if (div == CLKS_PER_BIT - 10'd1) begin
      div <= 10'd0;
      tx  <= frame[bit_idx];
      if (bit_idx == 4'd9) begin
        bit_idx  <= 4'd0;
        char_idx <= char_idx + 3'd1;
      end else begin
        bit_idx <= bit_idx + 4'd1;
      end
    end else begin
      div <= div + 10'd1;
    end
  end

  assign uo_out  = {3'b000, tx, 4'b0000};
  assign uio_out = 8'h00;
  assign uio_oe  = 8'h00;

  wire _unused = &{ena, ui_in, uio_in, 1'b0};
endmodule
