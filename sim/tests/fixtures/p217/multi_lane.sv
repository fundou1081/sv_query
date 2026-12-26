module top(input logic [1:0] a, output logic [3:0] y);
  assign y[1:0] = a;
  assign y[3:2] = a;
endmodule
