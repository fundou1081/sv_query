// P211.1 contract-matrix fixture: one module per scoping form.
module m_plain(input logic a, input logic b, output logic y);
  assign y = a;
endmodule

module m_binary(input logic a, input logic b, output logic y);
  assign y = a & b;
endmodule

module m_packed(input logic [7:0] a, output logic [3:0] y);
  assign y = a[3:0];
endmodule

module m_array(input logic [7:0] a, input logic [1:0] i, output logic [7:0] y);
  logic [7:0] mem [0:3];
  assign mem[1] = a;
  assign y = mem[i];
endmodule

module m_syscall(input logic a, output logic y);
  assign y = $signed(a);
endmodule

module m_usercall(input logic a, output logic y);
  function automatic logic f(input logic x);
    return x;
  endfunction
  assign y = f(a);
endmodule

module m_ternary(input logic c, input logic a, input logic b, output logic y);
  assign y = c ? a : b;
endmodule

module m_nested(input logic c0, input logic c1, input logic a, input logic b, input logic d, output logic y);
  assign y = c0 ? (c1 ? a : b) : d;
endmodule

module m_gen_if(input logic a, output logic y);
  if (1) begin : g
    logic loc;
    assign loc = a;
    assign y = loc;
  end
endmodule

module m_gen_for(input logic [1:0] a, output logic [1:0] y);
  for (genvar i = 0; i < 2; i++) begin : g
    assign y[i] = a[i];
  end
endmodule

module m_gen_case(input logic a, output logic y);
  case (1)
    1: begin : g
      logic loc;
      assign loc = a;
      assign y = loc;
    end
    default: assign y = 1'b0;
  endcase
endmodule

module m_same_const(output logic q);
  always_comb begin
    q = 1'b0;
    q = 1'b1;
  end
endmodule

module m_shared_branch(input logic sel, input logic a, input logic b,
                       output logic q);
  always_comb begin
    if (sel) q = a + b;
    else     q = a;
  end
endmodule

module m_same_cond(input logic a, input logic b, input logic c, output logic q);
  always_comb begin
    q = a + b;
    q = c;
  end
endmodule

module m_multi_branch(input logic sel, input logic a, input logic b,
                      input logic c, output logic q);
  always_comb begin
    if (sel) q = a + b;
    else     q = c;
  end
endmodule

module m_always_comb(input logic en, input logic d, output logic q);
  if (1) begin : g
    logic loc;
    assign loc = d;
    always_comb q = en ? loc : 1'b0;
  end
endmodule

module m_always_ff(input clk, input logic en, input logic d, output logic q);
  if (1) begin : g
    logic loc;
    assign loc = d;
    always_ff @(posedge clk) q <= en ? loc : 1'b0;
  end
endmodule

module m_tern_shadow(input logic c, input logic a, input logic b, output logic y);
  if (1) begin : g
    logic c;
    logic loc;
    assign c = 1'b1;
    assign loc = c ? a : b;
    assign y = loc;
  end
endmodule

module m_tern_nested(input logic a, input logic b, output logic y);
  if (1) begin : g1
    logic c;
    assign c = 1'b1;
    if (1) begin : g2
      logic loc;
      assign loc = c ? a : b;
      assign y = loc;
    end
  end
endmodule

module m_tern_gen(input logic c, input logic a, input logic b, output logic y);
  if (1) begin : g
    logic loc;
    assign loc = c ? a : b;
    assign y = loc;
  end
endmodule

module m_func_ctx(input logic clk, input logic rst_n, input logic en,
                  input logic a, output logic q, output logic q2);
  function automatic logic f(input logic x);
    return x;
  endfunction
  always_ff @(posedge clk) begin
    if (!rst_n) q <= 1'b0;
    else if (en) q <= f(a);
  end
  always_comb begin
    if (en) q2 = f(a);
  end
endmodule

module m_gen_func(input logic a, output logic q);
  function automatic logic f(input logic x);
    return x;
  endfunction
  if (1) begin : g
    logic loc;
    always_comb loc = f(a);
    always_comb q = loc;
  end
endmodule

module m_nested_gen(input logic a, output logic q);
  if (1) begin : g1
    logic loc;
    always_comb loc = a;
    if (1) begin : g2
      always_comb q = loc;
    end
  end
endmodule

module m_child(input logic a, input logic b, output logic y);
  assign y = a;
endmodule


module m_runtime(input logic a, output logic [7:0] y);
  assign y = $random;
endmodule

module m_param(output logic y);
  parameter P = 1'b1;
  assign y = P;
endmodule


module m_bit(input logic [7:0] a, output logic [3:0] y);
  assign y = a[7:4];
endmodule

module m_concat(input logic a, input logic b, output logic [1:0] y);
  assign y = {a, b};
endmodule

module m_repl(input logic a, output logic [2:0] y);
  assign y = {3{a}};
endmodule

module m_const(output logic [3:0] y);
  assign y = 4'b1010;
endmodule


interface bus_if;
  logic [7:0] data;
  modport sink(input data);
endinterface

module m_if(bus_if.sink bus, output logic [7:0] y);
  assign y = bus.data;
endmodule

module m_hier(input logic a, output logic y);
  logic u_y;
  m_child u_plain(.a(a), .b(a), .y(u_y));
  assign y = u_y;
endmodule
