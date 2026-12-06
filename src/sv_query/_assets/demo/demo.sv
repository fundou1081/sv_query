// Minimal read-only demo used by `sv_query demo`.
module demo(
    input  logic [7:0] a,
    input  logic [7:0] b,
    output logic [7:0] y,
    output logic [7:0] z
);
    assign y = a + b;
    assign z = y;
endmodule
