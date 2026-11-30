# Results by run

One row per run, newest last. "Pre-layout" rows are Yosys 0.71 + ABC cell area against the CMOS5L typical liberty file; they are not Tiny Tapeout flow results. Hardening rows will be added when the flow has run.

| Date | What | Kind | Cell area (µm²) | Cells | Flops | Share of 735,000 placeable | Notes |
|---|---|---|---|---|---|---|---|
| 29 Nov 2026 | Area sketch, 4 engines, 64 instructions (`study/probe.v`) | pre-layout | 472,500 | 29,355 | 3,786 | 64 % | `make area` |
| 29 Nov 2026 | Real RTL, commit "Phase 3: RTL" | pre-layout | 498,100 | 36,102 | 3,752 | 68 % | `make rtl-area`; no latches |
| 29 Nov 2026 | Hardening run 1 (GitHub run 46273285842) | Tiny Tapeout flow | 1,207,100 after synthesis | 72,641 | 3,752 | 81 % utilisation | **Failed in global placement.** ABC used 22 I/O pad cells as buffers and added 34,000 buffers. |

## Hardening runs on GitHub Actions (Tiny Tapeout flow, LibreLane 3.1.0.dev4, private-repo 2-core runners)

Synthesis area is the flow's own figure. "Metal3" is the share of the only horizontal routing layer in use after global routing. Violations are detailed-routing violations when the run ended. None of these runs produced a GDS.

| Run | Engines | Clock | Density | Synthesis area (um2) | Utilisation | Metal3 | Routing violations at the end | Outcome |
|---|---|---|---|---|---|---|---|---|
| 46273285842 | 4 | 60 MHz | 60 % | 1,207,100 | 81 % | - | - | Failed in placement: pad cells used as buffers |
| 46275270528 | 4 | 60 MHz | 60 % | about 503,000 | 41 % | 92 % | 56,695 | 6-hour limit. Setup slack -10.8 ns before repair, -1.5 ns after |
| 46309256083 | 4 | 30 MHz | 46 % | about 494,000 | 41 % | 97 % | 95,586 | 6-hour limit. Timing met without repair |
| 46309259280 | 4 | 40 MHz | 46 % | about 494,000 | 41 % | 97 % | 97,528 | 6-hour limit. Timing met, slack +0.06 ns before routing |
| 46344339281 | 3 | 40 MHz | 65 % | 395,000 | 33 % | 66 % | 55,848 after the first pass | Stopped at the 150-minute cap during the first routing pass |
| 46344342466 | 2 | 40 MHz | 65 % | 292,200 | 24 % | 46 % | **9**, falling | Stopped at the 150-minute cap in the 16th clean-up pass |
| 46361045754 | 3 | 40 MHz | 65 % | about 395,000 | 33 % | 66 % | not reported | 6-hour limit, still in detailed routing (public 4-core runner) |
| 46361049512 | 2 | 40 MHz | 65 % | about 292,000 | 24 % | 46 % | **0** | **Routed. DRC, LVS and overlap checks clean.** Failed only on setup timing at the slow corner (1.08 V, 125 C); typical and fast corners pass; no hold violations. 4 hours |
| 46389359002 | 1 | 40 MHz | 65 % | about 190,000 | about 15 % | not recorded | **0** | Same as above: routed and clean, slow-corner setup only. 1.6 hours |
