// GENERATED from spec/isa.toml by tools/gen.py. Do not edit.
`default_nettype none
module pio_decode (
  input  logic [15:0] w,
  output logic        legal,
  output logic [3:0]  sd,
  output logic        is_jmp,
  output logic [3:0] jmp_cond,
  output logic [5:0] jmp_addr,
  output logic        is_wait_pin,
  output logic [0:0] wait_pin_timed,
  output logic [0:0] wait_pin_pol,
  output logic [0:0] wait_pin_abs,
  output logic [3:0] wait_pin_index,
  output logic        is_wait_flag,
  output logic [0:0] wait_flag_timed,
  output logic [0:0] wait_flag_pol,
  output logic [2:0] wait_flag_index,
  output logic        is_wait_change,
  output logic [0:0] wait_change_timed,
  output logic [3:0] wait_change_index,
  output logic        is_in,
  output logic [2:0] in_src,
  output logic [4:0] in_count,
  output logic        is_out,
  output logic [2:0] out_dst,
  output logic [4:0] out_count,
  output logic        is_push,
  output logic [0:0] push_iffull,
  output logic [0:0] push_block,
  output logic        is_pull,
  output logic [0:0] pull_ifempty,
  output logic [0:0] pull_block,
  output logic        is_mov,
  output logic [2:0] mov_dst,
  output logic [1:0] mov_op,
  output logic [2:0] mov_src,
  output logic        is_set,
  output logic [2:0] set_dst,
  output logic [4:0] set_value,
  output logic        is_timer,
  output logic [7:0] timer_value,
  output logic        is_flag,
  output logic [1:0] flag_op,
  output logic [2:0] flag_index,
  output logic        is_alu,
  output logic [2:0] alu_op,
  output logic [0:0] alu_dst,
  output logic [2:0] alu_src,
  output logic        is_crc,
  output logic [0:0] crc_init,
  output logic [1:0] crc_tap,
  output logic        is_run_clr
);
  assign sd = w[11:8];
  assign jmp_cond = {w[13], w[12], w[7], w[6]};
  assign jmp_addr = {w[5], w[4], w[3], w[2], w[1], w[0]};
  assign is_jmp = ((w & pio_isa_pkg::JMP_MASK) == pio_isa_pkg::JMP_VALUE) && (jmp_cond == 4'd0 || jmp_cond == 4'd1 || jmp_cond == 4'd2 || jmp_cond == 4'd3 || jmp_cond == 4'd4 || jmp_cond == 4'd5 || jmp_cond == 4'd6 || jmp_cond == 4'd7 || jmp_cond == 4'd8 || jmp_cond == 4'd10 || jmp_cond == 4'd11 || jmp_cond == 4'd12 || jmp_cond == 4'd13);
  assign wait_pin_timed = {w[12]};
  assign wait_pin_pol = {w[7]};
  assign wait_pin_abs = {w[6]};
  assign wait_pin_index = {w[3], w[2], w[1], w[0]};
  assign is_wait_pin = ((w & pio_isa_pkg::WAIT_PIN_MASK) == pio_isa_pkg::WAIT_PIN_VALUE);
  assign wait_flag_timed = {w[12]};
  assign wait_flag_pol = {w[7]};
  assign wait_flag_index = {w[2], w[1], w[0]};
  assign is_wait_flag = ((w & pio_isa_pkg::WAIT_FLAG_MASK) == pio_isa_pkg::WAIT_FLAG_VALUE);
  assign wait_change_timed = {w[12]};
  assign wait_change_index = {w[3], w[2], w[1], w[0]};
  assign is_wait_change = ((w & pio_isa_pkg::WAIT_CHANGE_MASK) == pio_isa_pkg::WAIT_CHANGE_VALUE);
  assign in_src = {w[7], w[6], w[5]};
  assign in_count = {w[4], w[3], w[2], w[1], w[0]};
  assign is_in = ((w & pio_isa_pkg::IN_MASK) == pio_isa_pkg::IN_VALUE);
  assign out_dst = {w[7], w[6], w[5]};
  assign out_count = {w[4], w[3], w[2], w[1], w[0]};
  assign is_out = ((w & pio_isa_pkg::OUT_MASK) == pio_isa_pkg::OUT_VALUE);
  assign push_iffull = {w[6]};
  assign push_block = {w[5]};
  assign is_push = ((w & pio_isa_pkg::PUSH_MASK) == pio_isa_pkg::PUSH_VALUE);
  assign pull_ifempty = {w[6]};
  assign pull_block = {w[5]};
  assign is_pull = ((w & pio_isa_pkg::PULL_MASK) == pio_isa_pkg::PULL_VALUE);
  assign mov_dst = {w[7], w[6], w[5]};
  assign mov_op = {w[4], w[3]};
  assign mov_src = {w[2], w[1], w[0]};
  assign is_mov = ((w & pio_isa_pkg::MOV_MASK) == pio_isa_pkg::MOV_VALUE) && (mov_op == 2'd0 || mov_op == 2'd1 || mov_op == 2'd2);
  assign set_dst = {w[7], w[6], w[5]};
  assign set_value = {w[4], w[3], w[2], w[1], w[0]};
  assign is_set = ((w & pio_isa_pkg::SET_MASK) == pio_isa_pkg::SET_VALUE) && (set_dst == 3'd0 || set_dst == 3'd1 || set_dst == 3'd2 || set_dst == 3'd3 || set_dst == 3'd4);
  assign timer_value = {w[7], w[6], w[5], w[4], w[3], w[2], w[1], w[0]};
  assign is_timer = ((w & pio_isa_pkg::TIMER_MASK) == pio_isa_pkg::TIMER_VALUE);
  assign flag_op = {w[7], w[6]};
  assign flag_index = {w[2], w[1], w[0]};
  assign is_flag = ((w & pio_isa_pkg::FLAG_MASK) == pio_isa_pkg::FLAG_VALUE) && (flag_op == 2'd0 || flag_op == 2'd1 || flag_op == 2'd2);
  assign alu_op = {w[7], w[6], w[5]};
  assign alu_dst = {w[4]};
  assign alu_src = {w[2], w[1], w[0]};
  assign is_alu = ((w & pio_isa_pkg::ALU_MASK) == pio_isa_pkg::ALU_VALUE);
  assign crc_init = {w[2]};
  assign crc_tap = {w[1], w[0]};
  assign is_crc = ((w & pio_isa_pkg::CRC_MASK) == pio_isa_pkg::CRC_VALUE) && (crc_tap == 2'd0 || crc_tap == 2'd1 || crc_tap == 2'd2);
  assign is_run_clr = ((w & pio_isa_pkg::RUN_CLR_MASK) == pio_isa_pkg::RUN_CLR_VALUE);
  assign legal = is_jmp || is_wait_pin || is_wait_flag || is_wait_change || is_in || is_out || is_push || is_pull || is_mov || is_set || is_timer || is_flag || is_alu || is_crc || is_run_clr;
endmodule
`default_nettype wire
