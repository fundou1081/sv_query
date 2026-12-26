module top(input logic [1:0] a, input logic s, input logic t, output logic [1:0] y);
  assign y[0] = s ? a[0] : 1'b0;
  assign y[1] = t ? a[1] : 1'b1;
endmodule
