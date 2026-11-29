# How AI was used

The competition allows AI tools and asks for an honest description. This is that description as of 29 November 2026. It will be updated before submission.

## The short version

Almost everything in this repository so far was written by an AI assistant (Claude, running as a coding agent on my laptop) over one long session on 28 and 29 November 2026. I set the goals, the phases, the constraints and the stopping points, and I made the decisions listed below.

## What the AI wrote

- All documents in `docs/`, including the rules check, the architecture study and the decision log
- The instruction set and its spec file
- The assembler, disassembler, Python model, coverage collector and generators in `tools/`
- All eight protocol programs in `docs/programs/`
- All RTL in `src/`
- All tests, device stand-ins, formal properties and the mutation tool
- The MicroPython host library

## What I decided

- The brief: phases, deliverables, schedule, and the rule that no claim may lack a make target
- The starting architecture proposal (four engines, shared memory, helper units), which the AI then argued against in places; see `docs/architecture.md` section 3
- No FPGA demonstration, because I own no board
- Hardening on GitHub Actions
- To reuse the verification style of my earlier RISC-V core (lockstep against a model, formal, mutation testing)

## What I have reviewed

*To be written by me, truthfully, before submission. For each area: read fully / skimmed / not yet read, and what I changed.*

| Area | My review | What I changed |
|---|---|---|
| `docs/rules.md` | | |
| `docs/architecture.md` and the decision log | | |
| `spec/isa.toml` and `docs/isa.md` | | |
| Protocol programs | | |
| RTL | | |
| Model and assembler | | |
| Tests, formal properties, mutation tool | | |

## How the AI's work was checked

The AI did not grade its own work by assertion. The checks are mechanical and anyone can rerun them:

- The RTL and the model were written separately and are compared at every clock.
- The device stand-ins in `tests/devices.py` import nothing from the model or assembler.
- Formal proofs do not depend on any test.
- Mutation testing measures whether the tests notice injected bugs.

Known limits of that: the model, the RTL and most tests came from the same author, so a misunderstanding of a protocol could be shared by all of them. The device stand-ins reduce that risk but do not remove it. No real hardware has been involved.

## Mistakes the AI made

Listed in `docs/verification.md` under "Bugs found so far". The table includes bugs in the AI's own first versions of the spec, assembler, model and programs.
