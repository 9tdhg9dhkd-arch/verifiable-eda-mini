# verifiable-eda-mini

A lightweight, zero-dependency Python toolkit demonstrating **verifiable execution loops for Hardware / EDA Coding Agents**:

1. **Two-Stage Verilog Verification (`verilog_verifier.py`)**: Fast static lint (`verilator --lint-only`) followed by functional testbench simulation (`iverilog` + `vvp`), with structured file/line diagnostic parsing so an LLM agent receives clean, actionable error feedback instead of raw logs.
2. **KiCad DRC/ERC & Schematic Inspection (`kicad_drc.py`)**: Parses `kicad-cli pcb drc --format json` reports into severity-grouped agent feedback, binds every check to SHA-256 artifact hashes to prevent stale-result grading, and inspects `.kicad_sch` S-expression schematics directly without heavy EDA bindings.
3. **Closed-Loop Agent Repair Harness (`repair_loop.py`)**: Provider-agnostic `Generate -> Verify -> Structured Feedback -> Repair` loop with full trajectory logging, turn budgets, and an offline runnable demo.

## Architecture

```text
User Spec / Task Contract
         │
         ▼
  ┌──────────────┐      structured diagnostics       ┌──────────────────────────┐
  │  LLM / Agent │ ◀──────────────────────────────── │  Independent Verifier    │
  │  (Candidate) │ ────────────────────────────────▶ │  • Verilog lint + sim    │
  └──────────────┘     candidate RTL / PCB artifact  │  • KiCad DRC + SHA-256   │
                                                     └──────────────────────────┘
                                                                  │
                                                         PASS (hash-bound)
                                                                  ▼
                                                        Verified Trajectory
```

## Quick Start

```bash
# 1. Run all unit tests (zero external dependencies required — Python 3.10+ stdlib only)
python -m unittest discover -s tests -v

# 2. Parse a sample KiCad DRC report into structured Agent feedback
python -m verifiable_eda.kicad_drc --json examples/kicad/sample_drc_report.json

# 3. Inspect a KiCad .kicad_sch S-expression schematic
python -m verifiable_eda.kicad_drc --inspect-sch examples/kicad/minimal_demo.kicad_sch

# 4. Run the offline multi-turn repair loop demo
python scripts/run_offline_repair_demo.py
```

### Using With Real EDA Simulators

If `verilator`, `iverilog` / `vvp`, or `kicad-cli` are installed on your `PATH` (e.g. `sudo apt install verilator iverilog` on Linux/WSL):

```bash
python -m verifiable_eda.verilog_verifier examples/verilog/counter.v examples/verilog/tb_counter.v
python -m verifiable_eda.kicad_drc --pcb path/to/your_board.kicad_pcb
```

## Project Structure

```text
verifiable-eda-mini/
├── verifiable_eda/
│   ├── __init__.py
│   ├── verilog_verifier.py   # Two-stage Verilator lint + iverilog simulation + log parser
│   ├── kicad_drc.py          # KiCad DRC JSON aggregator, SHA-256 binding, .kicad_sch parser
│   └── repair_loop.py        # Multi-turn verify-and-repair harness with trajectory capture
├── examples/
│   ├── verilog/              # counter, 1011 overlapping FSM, sync FIFO + testbenches
│   └── kicad/                # sample DRC JSON report & minimal .kicad_sch schematic
├── scripts/
│   └── run_offline_repair_demo.py
├── tests/
│   └── test_verifiable_eda.py
├── pyproject.toml
├── LICENSE
└── README.md
```

## License

MIT License. See [LICENSE](LICENSE).
