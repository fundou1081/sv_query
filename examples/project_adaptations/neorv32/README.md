# neorv32

The upstream `neorv32` RTL is VHDL (`.vhd`), not SystemVerilog. pyslang v11
cannot compile it; `file_list_cpu.f` contains VHDL placeholders and is not a
valid sv_query project. This adaptation is intentionally not a filelist.

Use a Verilog/SV design for real-project closure; the other adaptations cover
CVA6, openofdm_tx and SERV.
