module md2(input logic [3:0] a, input logic [1:0][3:0] p,
           output logic [3:0] y);
  assign y[1] = a[1];
  assign y = p[0];
endmodule
