# openofdm_tx — currently not a valid sv_query project

The local openwifi-hw snapshot is incomplete: it omits the generated
`openofdm_tx_pre_def.v`, and `dot11_tx.v` uses `bits_enc_fifo_iready` before
its declaration. pyslang v11 rejects both; this is an upstream-corpus issue,
not a filelist path issue.

Do not patch the external RTL. Revisit when the corpus includes the generated
header and passes a Verilog compiler. The P201.1 gate excludes it explicitly.
