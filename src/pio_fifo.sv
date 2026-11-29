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

`ifdef FORMAL
  // Reference model: a shift register, which shares no structure with the pointer design above.
  // The proof shows the two agree on level, head and second word for every input sequence in
  // which the caller keeps its side of the contract (no push when full, no pop when empty).
  logic [31:0] ref_q [4];
  logic [2:0]  ref_n;
  wire  [2:0]  ref_after_pop = ref_n - {2'd0, pop_i};
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      ref_n <= 3'd0;
      for (int i = 0; i < 4; i++) ref_q[i] <= 32'd0;
    end else if (clr_i) begin
      ref_n <= 3'd0;
    end else begin
      if (pop_i) begin
        ref_q[0] <= ref_q[1];
        ref_q[1] <= ref_q[2];
        ref_q[2] <= ref_q[3];
      end
      if (push_i) ref_q[ref_after_pop[1:0]] <= data_i;
      ref_n <= ref_after_pop + {2'd0, push_i};
    end
  end
  wire [1:0] f_rp2 = rp + 2'd2;
  wire [1:0] f_rp3 = rp + 2'd3;
  initial assume (!rst_n);
  always_ff @(posedge clk) begin
`ifdef FIFO_IS_TOP
    // proving the FIFO alone: the caller's contract is an assumption
    assume (!(push_i && (level == 3'd4)));
    assume (!(pop_i && (level == 3'd0)));
`else
    // proving a module that contains the FIFO: the same contract must be proved of that module
    if (rst_n) begin
      assert (!(push_i && (level == 3'd4)));
      assert (!(pop_i && (level == 3'd0)));
    end
`endif
    if (rst_n) begin
      assert (level <= 3'd4);
      assert (level == ref_n);
      assert (wp == rp + level[1:0]);
      assert (head_o == ((ref_n != 3'd0) ? ref_q[0] : 32'd0));
      assert (second_o == ((ref_n > 3'd1) ? ref_q[1] : 32'd0));
      // strengthening for induction: every stored word matches the reference
      if (level > 3'd0) assert (mem[rp] == ref_q[0]);
      if (level > 3'd1) assert (mem[rp1] == ref_q[1]);
      if (level > 3'd2) assert (mem[f_rp2] == ref_q[2]);
      if (level > 3'd3) assert (mem[f_rp3] == ref_q[3]);
    end
  end
`endif
endmodule
`default_nettype wire
