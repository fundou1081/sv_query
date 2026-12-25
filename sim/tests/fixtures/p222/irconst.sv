module ic(input logic [1:0] a, output logic y0, output logic [1:0] z);
  assign y0 = a[0] & 1'b0;
  assign z[0] = a[0];
endmodule
