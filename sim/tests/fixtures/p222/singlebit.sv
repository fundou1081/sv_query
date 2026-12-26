module s(input logic [15:0] a, output logic y, output logic z);
  assign y = a[8]; assign z = a[9];
endmodule
