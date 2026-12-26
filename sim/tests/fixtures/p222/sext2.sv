module top(input logic [3:0] a, output logic [7:0] q);
  assign q = {{4{a[3]}}, a};
endmodule
