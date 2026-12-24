typedef struct packed { logic [3:0] f; logic g; } s_t;
module top(input logic [3:0] a, output logic [3:0] y,
           output logic [4:0] w, output logic g);
  s_t s;
  assign s = {a, 1'b1};
  assign y = s.f;
  assign w = s;
  assign g = s.g;
endmodule
