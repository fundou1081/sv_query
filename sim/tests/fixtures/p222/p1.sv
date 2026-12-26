module top #(parameter P=2, Q=4)(input logic [7:0] a, output logic [7:0] y);
  assign y[P] = a[Q];
endmodule
