// 4-deep, 32-bit FIFO. `head_o` and `second_o` read as 0 beyond the fill level.
// Callers only push when not full and only pop when not empty.
`default_nettype none
module pio_fifo (
  input  logic        clk,
  input  logic        rst_n,
  input  logic        clr_i,
  input  logic        push_i,
  input  logic [31:0] data_i,
  input  logic        pop_i,
  output logic [31:0] head_o,
  output logic [31:0] second_o,
  output logic [2:0]  level_o
);
  logic [31:0] mem [4];
  logic [1:0]  rp, wp;
  logic [2:0]  level;
  logic [1:0]  rp1;

  assign rp1      = rp + 2'd1;
  assign level_o  = level;
  assign head_o   = (level != 3'd0) ? mem[rp] : 32'd0;
  assign second_o = (level > 3'd1) ? mem[rp1] : 32'd0;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      rp    <= 2'd0;
      wp    <= 2'd0;
      level <= 3'd0;
      for (int i = 0; i < 4; i++) mem[i] <= 32'd0;
    end else if (clr_i) begin
      rp    <= 2'd0;
      wp    <= 2'd0;
      level <= 3'd0;
    end else begin
      if (push_i) begin
        mem[wp] <= data_i;
        wp      <= wp + 2'd1;
      end
      if (pop_i) rp <= rp + 2'd1;
      if (push_i && !pop_i) level <= level + 3'd1;
      if (pop_i && !push_i) level <= level - 3'd1;
    end
  end
endmodule
`default_nettype wire
