module top(input logic [1:0] idx, output logic [7:0] y);
  logic [7:0] mem [0:3];
  assign y = mem[idx];
endmodule
