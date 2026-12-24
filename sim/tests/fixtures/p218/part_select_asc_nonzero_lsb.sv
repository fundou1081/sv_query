module top(input logic [0:7] a, output logic [0:1] y);
  assign y = a[4:7];
endmodule
