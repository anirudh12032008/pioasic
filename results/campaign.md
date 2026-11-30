# Random lockstep campaign

Each random program is run on the Python model, then replayed into the RTL (Verilator), comparing the pads and every engine register at every clock. Generator: `tests/random_scenarios.py`. Runner: `tools/campaign.py`, on GitHub Actions through `.github/workflows/nightly.yaml`.

| Where | Runs | Programs | Distinct seeds | Clocks compared | Mismatches |
|---|---|---|---|---|---|
| GitHub Actions, `nightly-random`, 30 November 2026 | 46369615313, 46372517241, 46372528360, 46372539659 | 100,000 | 100,000 | 2,090,684,788 | **0** |
| Locally, 29 November 2026 (`results/random.log`) | seeds 0-199 and 1000-3999 | 3,200 | 3,200 | 66,842,523 | **0** |

Each GitHub run is 10 jobs of 2,500 programs. Per-chunk lines are in each job's `results/random.log` artifact on the run's page.
