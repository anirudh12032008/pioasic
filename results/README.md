# Results by run

One row per run, newest last. "Pre-layout" rows are Yosys 0.71 + ABC cell area against the CMOS5L typical liberty file; they are not Tiny Tapeout flow results. Hardening rows will be added when the flow has run.

| Date | What | Kind | Cell area (µm²) | Cells | Flops | Share of 735,000 placeable | Notes |
|---|---|---|---|---|---|---|---|
| 29 Nov 2026 | Area sketch, 4 engines, 64 instructions (`study/probe.v`) | pre-layout | 472,500 | 29,355 | 3,786 | 64 % | `make area` |
| 29 Nov 2026 | Real RTL, commit "Phase 3: RTL" | pre-layout | 498,100 | 36,102 | 3,752 | 68 % | `make rtl-area`; no latches |
| 29 Nov 2026 | Hardening run 1 (GitHub run 46273285842) | Tiny Tapeout flow | 1,207,100 after synthesis | 72,641 | 3,752 | 81 % utilisation | **Failed in global placement.** ABC used 22 I/O pad cells as buffers and added 34,000 buffers. |
