module o(input logic [15:0] a, output logic [7:0] y, output logic [7:0] z);
  assign y = a[15:8]; assign z = a[11:4];
endmodule
