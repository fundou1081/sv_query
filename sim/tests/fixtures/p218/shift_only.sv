module top(input logic [7:0] a, output logic [7:0] y);
  assign y[7] = a << 2;
endmodule
