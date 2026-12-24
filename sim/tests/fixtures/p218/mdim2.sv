module top(input logic [3:0] d, output logic [3:0] y);
  logic [1:0][3:0] p;
  always_comb begin
    p[0] = d;
    p[1] = d;
  end
  assign y = p[0];
endmodule
