module top(input logic en, input logic a, input logic b, output logic y);
  always_comb begin
    if (en) y = a & b;
    else    y = a | b;
  end
endmodule
