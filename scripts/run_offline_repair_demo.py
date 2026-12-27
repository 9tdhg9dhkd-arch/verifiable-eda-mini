"""Offline runnable demo of the multi-turn Verilog verify-and-repair harness (no API key needed)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from verifiable_eda.repair_loop import run_repair_loop
from verifiable_eda.verilog_verifier import static_rtl_precheck

# Turn 1: intentional bugs (missing endmodule + blocking assignment in posedge block)
BUGGY_TURN_1 = """module counter(input wire clk, input wire rst_n, output reg [3:0] count);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) count = 4'd0;
        else count = count + 1'b1;
    end
"""

# Turn 2: fixed endmodule, still has blocking assignment warning
BUGGY_TURN_2 = """module counter(input wire clk, input wire rst_n, output reg [3:0] count);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) count = 4'd0;
        else count <= count + 1'b1;
    end
endmodule
"""

# Turn 3: clean RTL passing strict precheck with zero errors and zero warnings
FIXED_TURN_3 = """module counter(input wire clk, input wire rst_n, output reg [3:0] count);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) count <= 4'd0;
        else count <= count + 1'b1;
    end
endmodule
"""


def mock_agent(spec: str, feedback: str | None, turn: int) -> str:
    return [BUGGY_TURN_1, BUGGY_TURN_2, FIXED_TURN_3][min(turn - 1, 2)]


def strict_rtl_verifier(code: str) -> tuple[bool, list[dict]]:
    diags = static_rtl_precheck(code, filename="counter.v")
    return len(diags) == 0, diags


def main() -> None:
    res = run_repair_loop(
        task_id="rtl-counter-demo",
        spec="Implement a 4-bit synchronous counter with active-low async reset.",
        generator=mock_agent,
        verifier=strict_rtl_verifier,
        max_turns=4,
    )
    print(json.dumps(res.to_dict(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
