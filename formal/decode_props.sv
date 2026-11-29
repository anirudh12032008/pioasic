// Every 16-bit word is exactly one instruction or is illegal; nothing in between.
`default_nettype none
module decode_props (input wire [15:0] w);
  wire legal, is_jmp, is_wait_pin, is_wait_flag, is_wait_change, is_in, is_out, is_push, is_pull, is_mov, is_set,
       is_timer, is_flag, is_alu, is_crc, is_run_clr;
  /* verilator lint_off PINMISSING */
  pio_decode dut (.w(w), .legal(legal), .is_jmp(is_jmp), .is_wait_pin(is_wait_pin), .is_wait_flag(is_wait_flag),
                  .is_wait_change(is_wait_change), .is_in(is_in), .is_out(is_out), .is_push(is_push),
                  .is_pull(is_pull), .is_mov(is_mov), .is_set(is_set), .is_timer(is_timer), .is_flag(is_flag),
                  .is_alu(is_alu), .is_crc(is_crc), .is_run_clr(is_run_clr));
  /* verilator lint_on PINMISSING */
  wire [14:0] hot = {is_jmp, is_wait_pin, is_wait_flag, is_wait_change, is_in, is_out, is_push, is_pull, is_mov,
                     is_set, is_timer, is_flag, is_alu, is_crc, is_run_clr};
  always @* begin
    assert ((hot & (hot - 15'd1)) == 15'd0);     // at most one
    assert (legal == (hot != 15'd0));
  end
endmodule
`default_nettype wire
