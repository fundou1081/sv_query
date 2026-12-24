module top(input logic [3:0] a, input logic [3:0] b, output logic [1:0] y);
  assign y = {a[1], b[0]} & 2'b11;
endmodule
