# Competition rules and hard constraints

I read these sources on **29 November 2026** and pinned them where possible. Wherever a fact matters for the design, the source is quoted in paraphrase.

| Tag | Source | Version read |
|---|---|---|
| **[JS]** | Jane Street, *Protocol emulator ASIC competition*, https://blog.janestreet.com/protocol-emulator-asic-competition/ (rules and FAQ are on this page) | Post of 10 Sep 2026 with its "Update November 9th" note |
| **[TTC]** | Tiny Tapeout competition page, https://tinytapeout.com/competitions/jane-street-tt-protocol-emulator/ | 29 Nov 2026 |
| **[TPL]** | https://github.com/TinyTapeout/ttihp-verilog-template, branch `main` | commit `1b6c4c7` (25 Nov 2026) |
| **[GDSA]** | https://github.com/TinyTapeout/tt-gds-action, tag `ttihp27a` | commit `df73a1e` (24 Nov 2026) |
| **[TST]** | https://github.com/TinyTapeout/tt-support-tools, `main` (precheck and tech data) | commit `21568ef` (25 Nov 2026) |
| **[PDK]** | https://github.com/IHP-GmbH/IHP-Open-PDK at the commit precheck pins for CMOS5L | `89d42ee` |
| **[TT-x]** | Tiny Tapeout docs pages, each named where it is used | 29 Nov 2026 |

Status key: **Confirmed** means your 28 Nov fact matches the source. **Corrected** means the source says something different or more precise. **Open** means the source is silent, or sources conflict.

---

## 1. Check of the facts you collected on 28 Nov

| # | Your fact | Status | What the sources actually say | Source |
|---|---|---|---|---|
| 1 | Deadline 18 January 2027 | **Confirmed, timezone Open** | The deadline is 18 January 2027, but no timezone is given. Until Jane Street answers, treat it as 17 Jan 23:59 UTC-12. The final submission form has not been published yet. | [JS] |
| 2 | Public open-source repo | **Corrected** | The repo must be public and open source **at submission**. You may develop privately or in public. **No licence is specified.** The template ships Apache-2.0. | [JS] FAQ, [TPL] `LICENSE` |
| 3 | Winners early February | **Confirmed (target)** | They are "aiming" for early February. That is a goal, not a commitment. They plan to tape out about four designs. | [JS] |
| 4 | Tapeout on March 2027 IHP CMOS5L shuttle | **Confirmed, with caveat** | The target is the March 2027 CMOS5L shuttle, subject to the foundry schedule. The runs page lists `TTIHP27a | March 2027 | Q1 2028`; I have not interpreted the third column. The template's GDS action is tagged `@ttihp27a`. | [JS], [TT-runs] https://tinytapeout.com/runs/, [TPL] |
| 5 | Area: 8x4 tiles in info.yaml | **Confirmed** | The maximum is 8x4. Tiny Tapeout confirmed it for the March 2027 shuttle on 9 Nov, and pin positions, power grid and floorplan will not change. | [JS] update, [TPL] `info.yaml` |
| 6 | About 1.0 mm² | **Corrected** | 1.0 mm² is 32 × the nominal 202 × 155 µm tile. The precheck boundary for 8x4 on CMOS5L is **1724.16 × 710.64 µm = 1.225 mm²**, because the inter-tile gaps belong to the macro. Phase 1 budgets against the real boundary, minus the margins in `config.json`. | [JS], [TST] `tech/ihp-sg13cmos5l/tile_sizes.yaml` |
| 7 | About 1K logic cells per tile | **Corrected (provenance)** | This is Jane Street's rule of thumb for budgeting. It is not a Tiny Tapeout specification. Phase 1 replaces it with real synthesis numbers. | [JS] |
| 8 | 8 in, 8 out, 8 bidir, clk, rst_n | **Confirmed, plus `ena`** | The ports are `ui_in[7:0]`, `uo_out[7:0]`, `uio_in/uio_out/uio_oe[7:0]` (`uio_oe` is active high: 1 = output), `clk`, `rst_n`, and `ena`. The template says `ena` is always 1 while powered and can be ignored. Every output must be driven. | [JS], [TPL] `src/project.v` |
| 9 | 3.3 V I/O | **Corrected (scope)** | The 3.3 V figure is the I/O level on the **demo board**. I found no IHP pad datasheet figure. Pull-ups, transceivers and level shifting belong on a Pmod. | [JS], [TT-etr] https://tinytapeout.com/guides/get-started-demoboard-etr/ |
| 10 | No analog pads | **Confirmed, with addition** | There are no analog pads. Analog or mixed-signal circuits *inside* the design, such as a PLL, are allowed if they pass precheck. | [JS] |
| 11 | Clock from the RP2350 | **Confirmed** | The RP2350 on the demo board generates the clock. An older clock-spec page still says RP2040, but the competition and ETR pages say RP2350(B). | [JS], [TT-clock] https://tinytapeout.com/specs/clock/ |
| 12 | 60 MHz confirmed acceptable | **Confirmed** | There is no target frequency: pick one that closes timing. Tiny Tapeout confirmed that 60 MHz is fine. The template defaults to `CLOCK_PERIOD: 20` (50 MHz), so we must change it. | [JS], [TPL] `src/config.json` |
| 13 | Pad round trip about 10 ns | **Confirmed as estimate** | About 10 ns round trip through pads and mux, with a maximum output of about 66 MHz. These are estimates, **not measurements**, because no CMOS5L silicon is back yet. As a worst case only (not IHP data): sky130 TT3.5 silicon measured about 20 ns round trip and 33 MHz maximum output. | [JS], [TT-gpio] https://tinytapeout.com/specs/gpio/ |
| 14 | State lost when deselected | **Confirmed, with addition** | A deselected design is powered down and loses its state, so programs must be reloaded. Also, flops do not power up at 0, so `rst_n` must bring every needed flop to a known state. | [JS] |
| 15 | SRAM macros allowed if they fit and pass precheck | **Confirmed by rule; Open in practice** | The contest allows IHP SRAM macros, more than one if you like. **On CMOS5L, though:** the PDK's `sg13cmos5l_sram` is a symlink to the SG13G2 SRAM macros. The 256x8 macro LEF uses only Metal1–Metal4, which CMOS5L does have, and `SRAM.drawing` is a valid CMOS5L layer in precheck. Tiny Tapeout has not confirmed CMOS5L SRAM, no silicon exists, and the memory page says integration "is not trivial". The only CMOS5L recipe is a third-party write-up. | [JS], [PDK], [TST] `precheck/tech_data.py`, [TT-mem] https://tinytapeout.com/specs/memory/, https://kdp1965.github.io/ihp-um-janestreet-prism/ihp_sram_macro.html |
| 16 | Required UART, SPI, I2C. Stretch USB LS, 10 Mbit Ethernet. Suggested JTAG, SWD, PS/2, CAN | **Corrected (wording)** | Jane Street says *start with* UART, SPI and I2C. Stretch goals are low-speed USB and 10 Mbit Ethernet. JTAG, SWD, PS/2 and CAN are suggestions. There are **no fixed speed requirements**. Good targets are standard baud rates, SPI modes 0–3, and I2C at 100 and 400 kHz. Running protocols at the same time, or supporting both controller and target roles, counts as a plus. For USB and Ethernet, more line coding, CRC and clock recovery done on the chip is better. | [JS] |
| 17 | Deliverables | **Confirmed, with detail** | Submit a public repo link with RTL, tests and a **passing GDS and precheck from the Tiny Tapeout flow**, plus architecture and ISA docs, an assembler or toolchain (a bitstream flow also counts) with example programs, and a verification write-up. Gate-level simulation is strongly recommended. A video or demo is optional, but they will look at it. No sign-off is expected beyond the flow and precheck. | [JS] |
| 18 | AI tools permitted, must be described | **Confirmed** | AI tools are allowed. Describe how you used them in the write-up. | [JS] FAQ |
| 19 | Judging order | **Corrected** | **There is no fixed weighting.** Flexibility is "the main thing": can the chip be reprogrammed for protocols it was not designed for? After that they look at protocols demonstrated, unique capabilities, design and verification, in no ranked order. The write-up counts heavily, both readability and how clearly it explains new techniques. Fewer protocols with strong architecture and verification can still win. | [JS] FAQ |

## 2. Rules you did not list

| Rule | Source |
|---|---|
| The design must be reprogrammable after fabrication. That is the point of the contest. | [JS] |
| Use the Tiny Tapeout flow, not your own GDS flow. If GitHub Actions hits its 6-hour limit, harden locally and submit through the custom GDS action, which still runs precheck. | [JS], [GDSA] `custom_gds/` |
| Jane Street will not review designs before the deadline, but you may email specific questions to asic-competition@janestreet.com. | [JS] |
| After the deadline, winners may make small non-functional fixes, such as re-hardening for a newer flow. | [JS] |
| Solo and team entries are both allowed, one entry per team. Jane Street recommends teams. | [JS] |
| Program loading is part of your design. The demo-board MCU is the natural host, but any documented host works. | [JS] |
| Top module must be named `tt_um_*`. Every source file lives in `src/` and is listed one per line in `info.yaml` and in `PROJECT_SOURCES` in `test/Makefile`. Do not add or delete pinout entries. `yaml_version: 6`. | [TPL] `info.yaml` |
| Valid tile sizes: 1x1, 1x2, 2x2, 3x2, 4x2, 6x2, 8x2, 3x4, 4x4, 5x4, 6x4, 8x4. | [TPL] `info.yaml` |

## 3. The flow as pinned today

| Item | Value | Source |
|---|---|---|
| PDK | `ihp-sg13cmos5l`. The template also names `ihp-sg13g2`, which is the wrong process for this shuttle. | [TPL] `gds.yaml` |
| PDK commit used by precheck | `89d42ee6d2fd9b50b86a1aada6fee6673c3e6008` | [GDSA] `precheck/action.yml` |
| LibreLane | 3.1.0.dev4 or newer is needed for CMOS5L | [TPL] `.devcontainer/Dockerfile` |
| Routing metals | **Metal1–Metal4 only.** TopMetal1 is reserved for the chip power grid, and Metal5 and TopMetal2 do not exist in CMOS5L. Expect the design to be routing-limited, not cell-limited. | [TST] `precheck/tech_data.py` |
| Workflows | `gds` (build, then `precheck`, `gl_test`, `viewer`), `test` (Icarus + cocotb 2.0.1), `docs`, `fpga` (ICE40UP5K "TT ASIC Sim", off by default) | [TPL] `.github/workflows/` |
| Gate-level sim | `make -B GATES=yes` with `-DGL_TEST -DFUNCTIONAL -DSIM` and the CMOS5L stdcell and IO Verilog models. On IHP, use the `nl` netlist, not `pnl`. | [TPL] `test/Makefile`, [TT-lh] https://tinytapeout.com/guides/local-hardening/ |
| Language | The template is plain Verilog on Icarus. **Whether the flow accepts SystemVerilog is Open** until Phase 3 tests the flow's own Yosys on our files. | [TPL] |
| Linter | `RUN_LINTER: 1` (Verilator, with PDK models), and the template says not to disable it | [TPL] `src/config.json` |

### What precheck checks on CMOS5L

Read from `precheck.py` at [TST] `21568ef`. Checks for other PDKs are excluded.

1. KLayout pin-label/drawing overlap
2. KLayout SG13CMOS5L DRC (the PDK's full rule deck)
3. KLayout zero-area shapes
4. KLayout checks: no forbidden layers, and the boundary layer is present
5. Pin check against `tt_block_8x4_pgvdd.def` (positions and names)
6. Boundary check: the boundary covers the project area
7. Layer check: only CMOS5L-valid layers, so no TopMetal1 drawing and no Metal5
8. Cell name check
9. Analog pin check (passes trivially for a digital design)
10. Verilog syntax check of the final netlist

Precheck does **not** check timing. Closing timing is our job (Phase 5).

## 4. Recommended Pmod pinouts (for the Phase 1 pin plan)

From https://tinytapeout.com/specs/pinouts/. Each Pmod uses the top row (`uio[3:0]`) or the bottom row (`uio[7:4]`) in the same order.

| Pmod | Pins |
|---|---|
| UART to the RP2350 USB bridge | `ui_in[3]` = RX, `uo_out[4]` = TX |
| SPI | `uio[0]` CS, `[1]` MOSI, `[2]` MISO, `[3]` SCK |
| UART with flow control | `uio[0]` CTS, `[1]` TXD, `[2]` RXD, `[3]` RTS |
| I2C | `uio[0]` INT, `[1]` RESET, `[2]` SCL, `[3]` SDA |
| QSPI flash/PSRAM | `uio[0]` CS0, `[1]` SD0, `[2]` SD1, `[3]` SCK, `[4]` SD2, `[5]` SD3, `[6]` CS1, `[7]` CS2 |

## 5. What these rules force on the design

- **Host SPI must be oversampled.** SCK from the RP2350 is synchronised and edge-detected in the `clk` domain. Writes work up to `clk/4` (proved in `formal/host.sby`). Reads need `clk/6` or slower, because the reply bit takes 4 clocks to reach the pad after the SCK edge that asks for it (found in simulation, see `docs/verification.md`). With pad delay on top, the host library recommends `clk/8`: 7.5 MHz at 60 MHz.
- **Outputs stay well below 30 MHz.** With outputs registered at the pads, the highest pin toggle rate is `clk/2`, which is 30 MHz. That is at or below the 33–66 MHz pad estimate. 10BASE-T Manchester needs 20 MHz edges (10 Mbit, two half-bits per bit), and 60 MHz gives only 3 clocks per half-bit. Phase 1 must show whether that is enough or cut Ethernet.
- **Every program reloads after reselect.** The host library must treat power-up and reselect the same way: reset, load, configure, run.
- **The area budget is about 1.2 mm², routed in four metals.** Instruction memory as flip-flops or SRAM is the biggest area decision, and the SRAM route has integration risk (row 15).

## 6. Questions to email Jane Street yourself (I will not send anything)

1. What timezone is the 18 January 2027 deadline in?
2. Do you require a particular open-source licence?
3. Is an IHP SRAM macro on the CMOS5L shuttle known to integrate and pass precheck, or should entrants assume flip-flop memory?
4. Is the sign-up form needed for a valid entry, or only the final submission form?

## 7. Schedule against the rules

As of 29 Nov 2026: **50 days** to the deadline, **35 days** to your own RTL freeze on 3 January, and 42 days to final hardening on 10 January.

My early read, which Phase 1 settles with numbers: **10 Mbit Ethernet is the stretch goal most likely to be cut.** The 3-clock half-bit margin is thin, it needs external magnetics or a PHY Pmod, and it adds a second clock-recovery mode. Low-speed USB (1.5 Mbit, 40 clocks per bit at 60 MHz) is comfortably in reach. The other big schedule risk is the ECP5 demo, which depends on which ECP5 board and devices you actually have. Your Phase 1 answer settles that.
