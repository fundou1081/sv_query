module staticsel(input logic [15:0] a, output logic [7:0] y, output logic [3:0] z);
  assign y = a[15:8]; assign z = a[3:0];
endmodule
