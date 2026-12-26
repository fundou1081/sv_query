module top(input logic [1:0][3:0] p, output logic [3:0] y);
  logic [3:0] a;
  logic [3:0] b;
  assign a = p[0];
  assign b = a;
  assign y = b;
endmodule
