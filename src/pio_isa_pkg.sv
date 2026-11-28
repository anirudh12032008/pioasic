// GENERATED from spec/isa.toml by tools/gen.py. Do not edit.
`default_nettype none
package pio_isa_pkg;

  // Instruction patterns: a word w is this instruction when (w & MASK) == VALUE.
  localparam logic [15:0] JMP_MASK = 16'hc000, JMP_VALUE = 16'h0000;  // 00ccssssccaaaaaa
  localparam logic [15:0] WAIT_PIN_MASK = 16'he030, WAIT_PIN_VALUE = 16'h4000;  // 010tsssspq00iiii
  localparam logic [15:0] WAIT_FLAG_MASK = 16'he078, WAIT_FLAG_VALUE = 16'h4020;  // 010tssssp0100iii
  localparam logic [15:0] WAIT_CHANGE_MASK = 16'he0f0, WAIT_CHANGE_VALUE = 16'h40b0;  // 010tssss1011iiii
  localparam logic [15:0] IN_MASK = 16'hf000, IN_VALUE = 16'h6000;  // 0110ssssrrrnnnnn
  localparam logic [15:0] OUT_MASK = 16'hf000, OUT_VALUE = 16'h7000;  // 0111ssssdddnnnnn
  localparam logic [15:0] PUSH_MASK = 16'hf09f, PUSH_VALUE = 16'h8000;  // 1000ssss0fb00000
  localparam logic [15:0] PULL_MASK = 16'hf09f, PULL_VALUE = 16'h8080;  // 1000ssss1fb00000
  localparam logic [15:0] MOV_MASK = 16'hf000, MOV_VALUE = 16'h9000;  // 1001ssssdddoorrr
  localparam logic [15:0] SET_MASK = 16'hf000, SET_VALUE = 16'ha000;  // 1010ssssdddvvvvv
  localparam logic [15:0] TIMER_MASK = 16'hf000, TIMER_VALUE = 16'hb000;  // 1011ssssvvvvvvvv
  localparam logic [15:0] FLAG_MASK = 16'hf038, FLAG_VALUE = 16'hc000;  // 1100ssssoo000iii
  localparam logic [15:0] ALU_MASK = 16'hf008, ALU_VALUE = 16'hd000;  // 1101ssssoood0rrr
  localparam logic [15:0] CRC_MASK = 16'hf0f8, CRC_VALUE = 16'he000;  // 1110ssss00000itt
  localparam logic [15:0] RUN_CLR_MASK = 16'hf0ff, RUN_CLR_VALUE = 16'he020;  // 1110ssss00100000

  // enum cond
  localparam logic [3:0] COND_ALWAYS = 4'd0;
  localparam logic [3:0] COND_NX = 4'd1;
  localparam logic [3:0] COND_X_DEC = 4'd2;
  localparam logic [3:0] COND_NY = 4'd3;
  localparam logic [3:0] COND_Y_DEC = 4'd4;
  localparam logic [3:0] COND_X_NE_Y = 4'd5;
  localparam logic [3:0] COND_PIN = 4'd6;
  localparam logic [3:0] COND_NPIN = 4'd7;
  localparam logic [3:0] COND_NOSRE = 4'd8;
  localparam logic [3:0] COND_TZ = 4'd10;
  localparam logic [3:0] COND_NTZ = 4'd11;
  localparam logic [3:0] COND_RUN = 4'd12;
  localparam logic [3:0] COND_TXNE = 4'd13;
  function automatic logic cond_legal(input logic [3:0] v); return v == 4'd0 || v == 4'd1 || v == 4'd2 || v == 4'd3 || v == 4'd4 || v == 4'd5 || v == 4'd6 || v == 4'd7 || v == 4'd8 || v == 4'd10 || v == 4'd11 || v == 4'd12 || v == 4'd13; endfunction

  // enum insrc
  localparam logic [2:0] INSRC_PINS = 3'd0;
  localparam logic [2:0] INSRC_X = 3'd1;
  localparam logic [2:0] INSRC_Y = 3'd2;
  localparam logic [2:0] INSRC_NULL = 3'd3;
  localparam logic [2:0] INSRC_ONES = 3'd4;
  localparam logic [2:0] INSRC_CRC = 3'd5;
  localparam logic [2:0] INSRC_T = 3'd6;
  localparam logic [2:0] INSRC_OSR = 3'd7;
  function automatic logic insrc_legal(input logic [2:0] v); return v == 3'd0 || v == 3'd1 || v == 3'd2 || v == 3'd3 || v == 3'd4 || v == 3'd5 || v == 3'd6 || v == 3'd7; endfunction

  // enum outdst
  localparam logic [2:0] OUTDST_PINS = 3'd0;
  localparam logic [2:0] OUTDST_X = 3'd1;
  localparam logic [2:0] OUTDST_Y = 3'd2;
  localparam logic [2:0] OUTDST_NULL = 3'd3;
  localparam logic [2:0] OUTDST_PINDIRS = 3'd4;
  localparam logic [2:0] OUTDST_PC = 3'd5;
  localparam logic [2:0] OUTDST_ISR = 3'd6;
  localparam logic [2:0] OUTDST_T = 3'd7;
  function automatic logic outdst_legal(input logic [2:0] v); return v == 3'd0 || v == 3'd1 || v == 3'd2 || v == 3'd3 || v == 3'd4 || v == 3'd5 || v == 3'd6 || v == 3'd7; endfunction

  // enum movdst
  localparam logic [2:0] MOVDST_PINS = 3'd0;
  localparam logic [2:0] MOVDST_X = 3'd1;
  localparam logic [2:0] MOVDST_Y = 3'd2;
  localparam logic [2:0] MOVDST_T = 3'd3;
  localparam logic [2:0] MOVDST_CRC = 3'd4;
  localparam logic [2:0] MOVDST_PC = 3'd5;
  localparam logic [2:0] MOVDST_ISR = 3'd6;
  localparam logic [2:0] MOVDST_OSR = 3'd7;
  function automatic logic movdst_legal(input logic [2:0] v); return v == 3'd0 || v == 3'd1 || v == 3'd2 || v == 3'd3 || v == 3'd4 || v == 3'd5 || v == 3'd6 || v == 3'd7; endfunction

  // enum src
  localparam logic [2:0] SRC_PINS = 3'd0;
  localparam logic [2:0] SRC_X = 3'd1;
  localparam logic [2:0] SRC_Y = 3'd2;
  localparam logic [2:0] SRC_NULL = 3'd3;
  localparam logic [2:0] SRC_T = 3'd4;
  localparam logic [2:0] SRC_CRC = 3'd5;
  localparam logic [2:0] SRC_ISR = 3'd6;
  localparam logic [2:0] SRC_OSR = 3'd7;
  function automatic logic src_legal(input logic [2:0] v); return v == 3'd0 || v == 3'd1 || v == 3'd2 || v == 3'd3 || v == 3'd4 || v == 3'd5 || v == 3'd6 || v == 3'd7; endfunction

  // enum movop
  localparam logic [1:0] MOVOP_NONE = 2'd0;
  localparam logic [1:0] MOVOP_INV = 2'd1;
  localparam logic [1:0] MOVOP_REV = 2'd2;
  function automatic logic movop_legal(input logic [1:0] v); return v == 2'd0 || v == 2'd1 || v == 2'd2; endfunction

  // enum setdst
  localparam logic [2:0] SETDST_PINS = 3'd0;
  localparam logic [2:0] SETDST_X = 3'd1;
  localparam logic [2:0] SETDST_Y = 3'd2;
  localparam logic [2:0] SETDST_PINDIRS = 3'd3;
  localparam logic [2:0] SETDST_TGL = 3'd4;
  function automatic logic setdst_legal(input logic [2:0] v); return v == 3'd0 || v == 3'd1 || v == 3'd2 || v == 3'd3 || v == 3'd4; endfunction

  // enum flagop
  localparam logic [1:0] FLAGOP_SET = 2'd0;
  localparam logic [1:0] FLAGOP_CLR = 2'd1;
  localparam logic [1:0] FLAGOP_TGL = 2'd2;
  function automatic logic flagop_legal(input logic [1:0] v); return v == 2'd0 || v == 2'd1 || v == 2'd2; endfunction

  // enum aluop
  localparam logic [2:0] ALUOP_ADD = 3'd0;
  localparam logic [2:0] ALUOP_SUB = 3'd1;
  localparam logic [2:0] ALUOP_AND = 3'd2;
  localparam logic [2:0] ALUOP_OR = 3'd3;
  localparam logic [2:0] ALUOP_XOR = 3'd4;
  localparam logic [2:0] ALUOP_SHL = 3'd5;
  localparam logic [2:0] ALUOP_SHR = 3'd6;
  localparam logic [2:0] ALUOP_PAR = 3'd7;
  function automatic logic aluop_legal(input logic [2:0] v); return v == 3'd0 || v == 3'd1 || v == 3'd2 || v == 3'd3 || v == 3'd4 || v == 3'd5 || v == 3'd6 || v == 3'd7; endfunction

  // enum aludst
  localparam logic [0:0] ALUDST_X = 1'd0;
  localparam logic [0:0] ALUDST_Y = 1'd1;
  function automatic logic aludst_legal(input logic [0:0] v); return v == 1'd0 || v == 1'd1; endfunction

  // enum tap
  localparam logic [1:0] TAP_OFF = 2'd0;
  localparam logic [1:0] TAP_IN = 2'd1;
  localparam logic [1:0] TAP_OUT = 2'd2;
  function automatic logic tap_legal(input logic [1:0] v); return v == 2'd0 || v == 2'd1 || v == 2'd2; endfunction

  // engine config registers
  localparam int CLKDIV_INDEX = 0;
  localparam int CLKDIV_DIV_INT_HI = 31, CLKDIV_DIV_INT_LO = 16;
  localparam int CLKDIV_DIV_FRAC_HI = 15, CLKDIV_DIV_FRAC_LO = 8;
  localparam int CLKDIV_CRC_ONES_HI = 4, CLKDIV_CRC_ONES_LO = 4;
  localparam int CLKDIV_RUN_EQ_HI = 3, CLKDIV_RUN_EQ_LO = 3;
  localparam int CLKDIV_RUN_LEN_HI = 2, CLKDIV_RUN_LEN_LO = 0;
  localparam logic [31:0] CLKDIV_RESET = 32'h00010000;
  localparam int PINS_INDEX = 1;
  localparam int PINS_SIDE_CNT_HI = 31, PINS_SIDE_CNT_LO = 29;
  localparam int PINS_SIDE_BASE_HI = 28, PINS_SIDE_BASE_LO = 25;
  localparam int PINS_SET_CNT_HI = 24, PINS_SET_CNT_LO = 22;
  localparam int PINS_SET_BASE_HI = 21, PINS_SET_BASE_LO = 18;
  localparam int PINS_OUT_CNT_HI = 17, PINS_OUT_CNT_LO = 13;
  localparam int PINS_OUT_BASE_HI = 12, PINS_OUT_BASE_LO = 9;
  localparam int PINS_IN_CNT_HI = 8, PINS_IN_CNT_LO = 4;
  localparam int PINS_IN_BASE_HI = 3, PINS_IN_BASE_LO = 0;
  localparam logic [31:0] PINS_RESET = 32'h00000100;
  localparam int CTRL_INDEX = 2;
  localparam int CTRL_OUT_RIGHT_HI = 29, CTRL_OUT_RIGHT_LO = 29;
  localparam int CTRL_IN_RIGHT_HI = 28, CTRL_IN_RIGHT_LO = 28;
  localparam int CTRL_AUTOPULL_HI = 27, CTRL_AUTOPULL_LO = 27;
  localparam int CTRL_AUTOPUSH_HI = 26, CTRL_AUTOPUSH_LO = 26;
  localparam int CTRL_PULL_THRESH_HI = 25, CTRL_PULL_THRESH_LO = 21;
  localparam int CTRL_PUSH_THRESH_HI = 20, CTRL_PUSH_THRESH_LO = 16;
  localparam int CTRL_JMP_PIN_HI = 15, CTRL_JMP_PIN_LO = 12;
  localparam int CTRL_WRAP_TOP_HI = 11, CTRL_WRAP_TOP_LO = 6;
  localparam int CTRL_WRAP_BOT_HI = 5, CTRL_WRAP_BOT_LO = 0;
  localparam logic [31:0] CTRL_RESET = 32'h00000fc0;
  localparam int POLY_INDEX = 3;
  localparam int POLY_POLY_HI = 31, POLY_POLY_LO = 0;
  localparam logic [31:0] POLY_RESET = 32'h00000000;

  // global registers
  localparam int PINOD_INDEX = 0;
  localparam int PINOD_OD_HI = 7, PINOD_OD_LO = 0;
  localparam logic [31:0] PINOD_RESET = 32'h00000000;
  localparam int PININV_INDEX = 1;
  localparam int PININV_INV_HI = 15, PININV_INV_LO = 0;
  localparam logic [31:0] PININV_RESET = 32'h00000000;
  localparam int IRQEN_INDEX = 2;
  localparam int IRQEN_IRQ_FAULT_HI = 12, IRQEN_IRQ_FAULT_LO = 12;
  localparam int IRQEN_IRQ_RXNE_HI = 11, IRQEN_IRQ_RXNE_LO = 8;
  localparam int IRQEN_IRQ_FLAGS_HI = 7, IRQEN_IRQ_FLAGS_LO = 0;
  localparam logic [31:0] IRQEN_RESET = 32'h00000000;

  // status registers
  localparam int STATUS_FAULT_HI = 31, STATUS_FAULT_LO = 31;
  localparam int STATUS_EXEC_STALL_HI = 30, STATUS_EXEC_STALL_LO = 30;
  localparam int STATUS_TXOVER_HI = 29, STATUS_TXOVER_LO = 29;
  localparam int STATUS_RXOVER_HI = 28, STATUS_RXOVER_LO = 28;
  localparam int STATUS_RUNNING_HI = 27, STATUS_RUNNING_LO = 27;
  localparam int STATUS_PC_HI = 21, STATUS_PC_LO = 16;
  localparam int STATUS_RX_LEVEL_HI = 10, STATUS_RX_LEVEL_LO = 8;
  localparam int STATUS_TX_LEVEL_HI = 2, STATUS_TX_LEVEL_LO = 0;
  localparam logic [31:0] STATUS_RESET = 32'h00000000;
  localparam int GSTATUS_FLAGS_HI = 31, GSTATUS_FLAGS_LO = 24;
  localparam int GSTATUS_FAULTS_HI = 19, GSTATUS_FAULTS_LO = 16;
  localparam int GSTATUS_RUN_HI = 15, GSTATUS_RUN_LO = 12;
  localparam int GSTATUS_RX_NE_HI = 11, GSTATUS_RX_NE_LO = 8;
  localparam int GSTATUS_TX_FULL_HI = 3, GSTATUS_TX_FULL_LO = 0;
  localparam logic [31:0] GSTATUS_RESET = 32'h00000000;

  // host commands (high nibble of the first byte)
  localparam logic [3:0] CMD_WRITE_MEM = 4'd1;
  localparam logic [3:0] CMD_WRITE_CFG = 4'd2;
  localparam logic [3:0] CMD_WRITE_GLB = 4'd3;
  localparam logic [3:0] CMD_TX_PUSH = 4'd4;
  localparam logic [3:0] CMD_RX_POP = 4'd5;
  localparam logic [3:0] CMD_EXEC = 4'd6;
  localparam logic [3:0] CMD_STATUS = 4'd7;
  localparam logic [3:0] CMD_GSTATUS = 4'd8;
  localparam logic [3:0] CMD_CTRL = 4'd9;
  localparam logic [3:0] CMD_FLAGS = 4'd10;

endpackage
`default_nettype wire
