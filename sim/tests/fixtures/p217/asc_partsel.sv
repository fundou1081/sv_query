module top(input logic [0:7] a, output logic [0:1] y0);
  assign y0 = a[2:5];
endmodule
