module top #(parameter P=2)(input logic [7:0] a, output logic [7:0] y);
  assign y[P+1:P] = a[5:4];
endmodule
