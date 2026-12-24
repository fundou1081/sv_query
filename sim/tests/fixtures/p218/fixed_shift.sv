module top(input logic [3:0] a, output logic [3:0] y);
  assign y = a << 2;
endmodule
