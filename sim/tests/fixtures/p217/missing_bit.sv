module top(input logic [7:0] a, output logic [7:0] y);
  assign y[7:4] = a[3:0];
endmodule
