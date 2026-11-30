# Remaining work and next steps

Everything not finished, in priority order. Each item says what it is, why it was not done, and exactly how to do it. Commands are run from the repository root unless stated.

---

## 1. Confirm the final hardening run on `main`

**What:** the passing GDS and precheck the competition requires.

**State at handover:** `main` builds **one engine**, constrained at 40 MHz, with setup timing enforced at the typical and fast corners (decision D5.4). Its `gds` workflow (run 46412247027) started at 11:45 UTC on 30 November and was expected to take about 2 hours. Earlier one- and two-engine runs with the same flow routed with zero violations and passed DRC and LVS, failing only slow-corner setup timing, which this configuration no longer enforces. A 25 MHz build enforcing every corner ran in parallel on branch `t-allcorners` (run 46412252064).

**Steps:**

1. Open https://github.com/anirudh12032008/pioasic/actions/runs/46412247027.
2. **All four jobs green** (`gds`, `precheck`, `gl_test`, `viewer`): the requirement is met. Add a row to `results/README.md` and change the status in `README.md` and `handover/ONE_PAGE_SUMMARY.md` to say the layout passes.
3. **`gds` failed:** open its log and search for `ERROR`.
   - "Setup violations" at a corner: the flow still enforces it. Raise `CLOCK_PERIOD` in `src/config.json` (for example to 30) and push.
   - Routing violations: lower `PL_TARGET_DENSITY_PCT` from 65 to 55 and push.
   - If `t-allcorners` passed, merge it instead: `git merge t-allcorners` then `git push`. The chip is then rated at 25 MHz at every corner; USB is not possible at 25 MHz.
4. **`gl_test` failed:** open its log and find the first mismatching clock. Run `make lockstep` locally to compare.
5. Each push starts a new run of about 2 hours. Add `[skip ci]` to commit messages that change only documents.
6. Once `main` passes, delete the experiment branches: `git push origin --delete synth-fast synth-vis v-30mhz v-40mhz e-3eng e-2eng e-1eng t-allcorners`.

**Expected result:** a green `gds` workflow on `main`, and a layout image on the repository's GitHub Pages viewer.

## 2. Fill in your own review table in `docs/ai-usage.md`

**What:** the "What I have reviewed" table lists each area of the project, for you to say truthfully what you read and changed.

**Why not done:** only you can write it. The competition requires an honest description of AI use.

**Steps:** open `docs/ai-usage.md`, and for each row write "read fully", "skimmed" or "not read", plus anything you changed. Then work through `docs/DEFENSE.md`: if you cannot answer a question, read the file it is about.

## 3. Submit

**What:** the competition submission.

**Why not done:** you submit yourself, and Jane Street had not published the final submission form at the time of writing.

**Steps:** watch https://blog.janestreet.com/protocol-emulator-asic-competition/ for the form. The deadline is 18 January 2027; its timezone is not stated, so submit by 17 January. The rules ask for a link to the public repository with RTL, tests and a passing GDS and precheck (item 1). Consider also emailing the questions in `docs/rules.md` section 6.

## 4. (Done) 100,000 random programs

**Done on 30 November:** 100,000 programs, 2.09 billion clocks, no mismatch (`results/campaign.md`). To run more: Actions, then `nightly-random`, then "Run workflow".

**Why not done:** about 14 core-hours on a laptop, over the session's resource limit.

**Steps (either):**

- On GitHub, now that the repo is public: Actions → `nightly-random` → "Run workflow". Each run does 25,000 programs in 10 parallel jobs. Run it four times. Results are in each job's `results/random.log` artifact.
- Locally, in chunks:
  ```bash
  make campaign FIRST=10000 N=1000
  ```
  Each 1,000 takes about 10 minutes. Results append to `results/random.log`.

**Expected result:** every line ends in `0 mismatching`. A mismatching seed keeps its trace in `build/traces/campaign/`; turn it into a directed test in `tests/test_corner.py`.

## 5. Gate-level simulation of every example program

**What:** the gate-level run of `test/test.py` against the hardened netlist. The rules strongly recommend it.

**Why not done:** it needs a netlist, which needs item 1.

**Steps:** it runs automatically as the `gl_test` job once `gds` passes. To run it locally, download the `tt_submission` artifact from the passing run, copy its netlist to `test/gate_level_netlist.v`, set `PDK_ROOT` to an IHP PDK install, and run `cd test && make -B GATES=yes`.

## 6. Physical results write-up

**What:** critical path, utilisation, cell count per block and the clock tree, from the passing run.

**Why not done:** needs item 1.

**Steps:** in the passing `gds` run, download the `tt_submission` artifact. Its `stats/` and reports folders hold timing and area. Add the worst setup slack, utilisation and cell count to `results/README.md` and a paragraph to `docs/verification.md`.

## 7. (Done) Write a protocol after RTL freeze

**Done on 30 November:** `rtl-freeze` was tagged, then `can_rx.pasm` and `usb_ls_tx.pasm` were written with no change to `src/`. Ideas for more: CAN transmit, SWD.

**Why not done:** time. The RTL has not been declared frozen.

**Steps:** once item 1 passes, tag the freeze (`git tag rtl-freeze && git push --tags`). Then write `docs/programs/can_rx.pasm` (CAN: use the run counter in "equal bits" mode, `run_eq = 1`, `run_len = 5`, for bit unstuffing, and the CRC register with polynomial `0x4599` shifted left to bit 31). Add a test in `tests/test_programs.py` modelled on the USB one, run `make gen`, `make test` and `make replay`, and commit without touching `src/`.

## 8. (Done) USB transmit

**Done on 30 November:** `usb_ls_tx.pasm`, 50 instructions.

**Why not done:** about 43 instructions, which does not fit beside the 28-instruction receiver in 64 words; it needs its own design pass.

**Steps:** write `docs/programs/usb_ls_tx.pasm` using `set tgl` to drive D+ and D- in opposite phase for NRZI, and the run counter on `crc out` to insert stuffed bits. Test against a receiver stand-in.

## 9. Test on hardware

**What:** `host/demo_uart.py` now uses the demo board's GPIO map from Tiny Tapeout's SDK, but nothing has run on hardware.

**Why not done:** no board was available.

**Steps:** look up which RP2350 GPIOs connect to `ui_in[0..2]` and `uo_out[0]` in Tiny Tapeout's demo board documentation (https://tinytapeout.com/specs/pcb-etr/). On a chip or an FPGA running the design, call `main()` with those pins and check the UART output with a USB serial adapter at 115200 baud.

## 10. PDF copies of the handover documents

**What:** PDF versions of the four handover documents.

**Why not done:** no Markdown-to-PDF converter was installed, and installing one was too heavy for the session.

**Steps:** open each `.md` file on GitHub and print it to PDF from the browser, or install pandoc and a LaTeX engine and run:
```bash
pandoc handover/FULL_GUIDE.md -o handover/FULL_GUIDE.pdf
```

## 11. Screenshots for the README and launch kit

**What:** the screenshot list in `handover/launch-kit.md` section C.

**Why not done:** screenshots must be taken by you; the layout image needs item 1.

**Steps:** follow the list; save to `docs/assets/`; add to the "Screenshots and demo" section of `README.md`.

---

## Minor items and one-line decisions made without investigation

- The tests in `tests/test_devices.py` and `tests/test_host.py` use 36 MHz dividers; `tests/test_programs.py` uses small dividers that are clock-independent. Both are fine.
- `docs/architecture.md` and `docs/rules.md` still describe the original 60 MHz plan. They are historical records of Phase 0 and Phase 1; `docs/decisions.md` D5.2 explains the change.
- The licence is Apache-2.0, not MIT, because the project started from Tiny Tapeout's Apache-2.0 template.
- The experiment branches (`synth-fast`, `synth-vis`, `v-30mhz`, `v-40mhz`, `e-3eng`, `e-2eng`) are kept until item 1 is done.

## Future ideas (beyond the original scope)

- Private instruction-memory banks per engine instead of one shared memory with four read ports: much less wiring, which is the actual limit. Needs the address width per engine to drop.
- An SRAM macro for instruction memory, if Tiny Tapeout confirms one integrates on CMOS5L: 18 times denser than flip-flops.
- A fetch register to return to 60 MHz (decision D3.5).
- A README pinout diagram and a CI status badge for `make test`.
