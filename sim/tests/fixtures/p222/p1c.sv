module top(input logic [7:0] a, output logic [7:0] y);
  assign y[2] = a[4];
endmodule
