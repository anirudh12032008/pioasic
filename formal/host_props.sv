// From ANY state of the host interface, a well-formed CTRL command (halt and reset) takes
// effect exactly 68 clocks after the host starts it. Proved by induction, so "any state"
// includes states that no test would ever reach.
//
// The driver below is the host: 3 clocks with CS high, then 16 bits with SCK low for 2 clocks
// and high for 2 clocks (SCK = clk/4, the fastest rate the interface is specified for).
// While the driver is idle the pins are completely unconstrained.
`default_nettype none
module host_props (
  input wire         clk,
  input wire         rst_n,
  input wire         sck,
  input wire         mosi,
  input wire         cs_n,
  input wire         start,
  input wire [127:0] rx_word0,
  input wire [127:0] rx_word1,
  input wire [127:0] status,
  input wire [31:0]  gstatus
);
  (* anyconst *) wire [3:0] low_nibble;
  (* anyconst *) wire [7:0] ctrl_byte;
  wire [15:0] frame = {pio_isa_pkg::CMD_CTRL, low_nibble, ctrl_byte};

  wire [31:0] wdata;
  wire        ctrl_we;
  /* verilator lint_off PINMISSING */
  pio_host_spi dut (.clk(clk), .rst_n(rst_n), .sck_i(sck), .mosi_i(mosi), .cs_n_i(cs_n),
                    .rx_word0_i(rx_word0), .rx_word1_i(rx_word1), .status_i(status), .gstatus_i(gstatus),
                    .wdata_o(wdata), .ctrl_we_o(ctrl_we));
  /* verilator lint_on PINMISSING */

  reg [6:0] c = 7'd0;                       // 0 = idle; 1..68 = clock number within the command
  always @(posedge clk) begin
    if (c == 7'd0) c <= start ? 7'd1 : 7'd0;
    else           c <= (c == 7'd68) ? 7'd0 : c + 7'd1;
  end
  wire [6:0] k   = c - 7'd4;                // clocks since CS went low
  wire [3:0] bit_i = k[5:2];
  always @(posedge clk) begin
    assume (rst_n);
    if (c >= 7'd1 && c <= 7'd3) begin
      assume (cs_n && !sck);
    end else if (c >= 7'd4) begin
      assume (!cs_n);
      assume (sck == k[1]);
      assume (mosi == frame[4'd15 - bit_i]);
    end
    if (c == 7'd68) begin
      assert (ctrl_we);
      assert (wdata[7:0] == ctrl_byte);
    end
    cover (c == 7'd68);
  end
endmodule
`default_nettype wire
