// SPI target for the host (mode 0, MSB first), sampled by the system clock.
// Follows Chip._host in tools/pioasic/model.py. Outputs are one-clock strobes that take
// effect at the same clock edge as the receiver's own state update.
`default_nettype none
module pio_host_spi (
  input  logic         clk,
  input  logic         rst_n,
  input  logic         sck_i,
  input  logic         mosi_i,
  input  logic         cs_n_i,
  output logic         miso_o,          // next value of the MISO pad register
  input  logic [127:0] rx_word0_i,      // head of each engine's RX FIFO
  input  logic [127:0] rx_word1_i,      // the word behind it
  input  logic [127:0] status_i,
  input  logic [31:0]  gstatus_i,
  output logic [31:0]  wdata_o,         // last 4 bytes received
  output logic [1:0]   eng_o,           // engine addressed by the command
  output logic         mem_we_o,
  output logic [5:0]   mem_addr_o,
  output logic         cfg_we_o,
  output logic [1:0]   cfg_reg_o,
  output logic         glb_we_o,
  output logic [3:0]   glb_idx_o,
  output logic         push_o,
  output logic         pop_o,
  output logic         exec_o,
  output logic         ctrl_we_o,
  output logic [7:0]   fclr_o,
  output logic [7:0]   fset_o
);
  localparam logic [7:0] ID_BYTE = 8'h50;

  logic [2:0]  sck_q;
  logic [1:0]  cs_q, mosi_q;
  logic [6:0]  h_sh;
  logic [7:0]  h_cmd;
  logic [2:0]  h_bit, h_cnt;
  logic [5:0]  h_addr;
  logic [23:0] h_acc;
  logic [31:0] h_so;
  logic        h_got_addr;

  wire        rise      = sck_q[1] && !sck_q[2];
  wire        cs_active = !cs_q[1];
  wire [7:0]  byte_in   = {h_sh, mosi_q[1]};
  wire [31:0] acc       = {h_acc, byte_in};
  wire        byte_done = cs_active && rise && (h_bit == 3'd7);
  wire        first     = (h_cnt == 3'd0);
  wire        data_byte = byte_done && !first;
  wire [3:0]  code      = h_cmd[7:4];
  wire [3:0]  low       = h_cmd[3:0];
  wire        even      = (h_cnt == 3'd2) || (h_cnt == 3'd4);
  wire        fourth    = (h_cnt == 3'd4);

  assign miso_o     = h_so[31];
  assign wdata_o    = acc;
  assign eng_o      = low[1:0];
  assign mem_addr_o = h_addr;
  assign cfg_reg_o  = low[3:2];
  assign glb_idx_o  = low;
  assign mem_we_o   = data_byte && (code == pio_isa_pkg::CMD_WRITE_MEM) && h_got_addr && even;
  assign cfg_we_o   = data_byte && (code == pio_isa_pkg::CMD_WRITE_CFG) && fourth;
  assign glb_we_o   = data_byte && (code == pio_isa_pkg::CMD_WRITE_GLB) && fourth;
  assign push_o     = data_byte && (code == pio_isa_pkg::CMD_TX_PUSH) && fourth;
  assign pop_o      = data_byte && (code == pio_isa_pkg::CMD_RX_POP) && fourth;
  assign exec_o     = data_byte && (code == pio_isa_pkg::CMD_EXEC) && even;
  assign ctrl_we_o  = data_byte && (code == pio_isa_pkg::CMD_CTRL);
  assign fclr_o     = (data_byte && (code == pio_isa_pkg::CMD_FLAGS) && !even) ? byte_in : 8'd0;
  assign fset_o     = (data_byte && (code == pio_isa_pkg::CMD_FLAGS) && even) ? byte_in : 8'd0;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      sck_q <= 3'b000; cs_q <= 2'b11; mosi_q <= 2'b00;
      h_sh <= 7'd0; h_cmd <= 8'd0; h_bit <= 3'd0; h_cnt <= 3'd0; h_addr <= 6'd0; h_acc <= 24'd0;
      h_got_addr <= 1'b0;
      h_so <= {ID_BYTE, 24'd0};
    end else begin
      sck_q  <= {sck_q[1:0], sck_i};
      cs_q   <= {cs_q[0], cs_n_i};
      mosi_q <= {mosi_q[0], mosi_i};
      if (!cs_active) begin
        h_bit <= 3'd0; h_cnt <= 3'd0; h_cmd <= 8'd0;
        h_got_addr <= 1'b0;
        h_so <= {ID_BYTE, 24'd0};
      end else if (rise) begin
        h_sh  <= byte_in[6:0];
        h_so  <= {h_so[30:0], 1'b0};
        h_bit <= h_bit + 3'd1;
        if (h_bit == 3'd7) begin
          if (first) begin
            h_cmd <= byte_in;
            h_cnt <= 3'd1;
            case (byte_in[7:4])
              pio_isa_pkg::CMD_RX_POP:  h_so <= rx_word0_i[32*byte_in[1:0] +: 32];
              pio_isa_pkg::CMD_STATUS:  h_so <= status_i[32*byte_in[1:0] +: 32];
              pio_isa_pkg::CMD_GSTATUS: h_so <= gstatus_i;
              default: ;
            endcase
          end else begin
            h_acc <= acc[23:0];
            h_cnt <= fourth ? 3'd1 : h_cnt + 3'd1;
            if (code == pio_isa_pkg::CMD_WRITE_MEM) begin
              if (!h_got_addr) begin
                h_addr     <= byte_in[5:0];
                h_got_addr <= 1'b1;
                h_cnt      <= 3'd1;
              end else if (even) begin
                h_addr <= h_addr + 6'd1;
              end
            end
            if ((code == pio_isa_pkg::CMD_RX_POP) && fourth) h_so <= rx_word1_i[32*low[1:0] +: 32];
          end
        end
      end
    end
  end
endmodule
`default_nettype wire
