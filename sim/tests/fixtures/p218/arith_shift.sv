module top(input logic signed [3:0] a, output logic [3:0] y);
  assign y = a >>> 1;
endmodule
