module top(input logic [7:0] mem [0:3], input logic [1:0] idx,
           output logic [7:0] y, output logic [7:0] z);
  assign y = mem[idx];
  assign z = mem[1];
endmodule
