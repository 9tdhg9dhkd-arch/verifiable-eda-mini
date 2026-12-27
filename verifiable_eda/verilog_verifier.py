"""Two-stage Verilog verification (Verilator static lint + Icarus Verilog simulation).

Provides:
- Fast Stage 1 static check (`verilator --lint-only -Wall`) to reject syntax, width,
  and latch issues before invoking heavier simulation.
- Stage 2 functional testbench verification (`iverilog` + `vvp`) with timeout guards.
- Structured file/line/severity diagnostic parsing suitable for LLM repair loops.
- Pure-Python syntax/structure pre-check fallback (`static_rtl_precheck`) that runs
  even when EDA binaries are unavailable locally.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

_DIAG_RE = re.compile(
    r"(?:%(Warning|Error)(?:-([A-Z0-9_]+))?:\s*)?([^\s:]+\.s?v):(\d+):(?:\d+:)?\s*(.+)"
)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def parse_verilog_diagnostics(log: str) -> list[dict]:
    """Parse Verilator / iverilog compiler logs into structured agent-readable records."""
    items: list[dict] = []
    for line in log.splitlines():
        m = _DIAG_RE.search(line)
        if m:
            severity = (m.group(1) or "Error").lower()
            code = m.group(2) or "SYNTAX_OR_ELAB"
            items.append({
                "severity": severity,
                "code": code,
                "file": m.group(3),
                "line": int(m.group(4)),
                "message": m.group(5).strip(),
            })
    return items


def static_rtl_precheck(rtl_text: str, filename: str = "design.v") -> list[dict]:
    """Lightweight regex pre-check catching common RTL generation bugs without EDA binaries."""
    diags: list[dict] = []
    if not re.search(r"\bmodule\s+[A-Za-z_][A-Za-z0-9_]*", rtl_text):
        diags.append({"severity": "error", "code": "NO_MODULE", "file": filename, "line": 1, "message": "Missing module declaration"})
    if not re.search(r"\bendmodule\b", rtl_text):
        diags.append({"severity": "error", "code": "NO_ENDMODULE", "file": filename, "line": len(rtl_text.splitlines()), "message": "Missing endmodule keyword"})

    # Detect blocking assignment '=' inside sequential always @(posedge ...) blocks (common LLM bug)
    lines = rtl_text.splitlines()
    in_seq_always = False
    depth = 0
    for idx, raw in enumerate(lines, start=1):
        code = raw.split("//", 1)[0]
        if re.search(r"\balways(?:_ff)?\s*@\s*\([^)]*(?:posedge|negedge)", code):
            in_seq_always = True
            depth = 0
        if in_seq_always:
            depth += len(re.findall(r"\bbegin\b", code))
            depth -= len(re.findall(r"\bend\b", code))
            # Strip condition/control prefixes (if (...), else) before checking for blocking '='
            stmt = re.sub(r"\bif\s*\([^)]*\)", "", code)
            stmt = re.sub(r"\belse\b", "", stmt)
            if (
                not re.search(r"\b(?:localparam|parameter|for|case)\b", stmt)
                and re.search(r"(?<![<>=!])=(?![=])", stmt)
            ):
                diags.append({
                    "severity": "warning",
                    "code": "BLKSEQ",
                    "file": filename,
                    "line": idx,
                    "message": "Blocking assignment '=' inside sequential block; prefer non-blocking '<='.",
                })
            if depth <= 0 and re.search(r"\bend\b", code):
                in_seq_always = False
    return diags


def _run_cmd(cmd: list[str], timeout: int = 30) -> dict:
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
        return {
            "returncode": proc.returncode,
            "stdout": proc.stdout.strip(),
            "stderr": proc.stderr.strip(),
            "timed_out": False,
        }
    except subprocess.TimeoutExpired:
        return {"returncode": -1, "stdout": "", "stderr": "TIMEOUT", "timed_out": True}


def verify_verilog(rtl_file: Path, tb_file: Path, timeout: int = 25) -> dict:
    """Run layered static + simulation verification and return a hash-bound JSON report."""
    rtl_text = rtl_file.read_text(encoding="utf-8", errors="replace")
    report: dict = {
        "rtl": str(rtl_file),
        "rtl_sha256": sha256_text(rtl_text),
        "testbench": str(tb_file),
        "stages": {},
        "passed": False,
        "diagnostics": [],
    }

    # Layer 0: fast pure-Python RTL pre-check
    pre_diags = static_rtl_precheck(rtl_text, filename=rtl_file.name)
    report["stages"]["python_precheck"] = {"errors": sum(1 for d in pre_diags if d["severity"] == "error"), "warnings": sum(1 for d in pre_diags if d["severity"] == "warning")}
    report["diagnostics"].extend(pre_diags)
    if any(d["severity"] == "error" for d in pre_diags):
        return report

    # Layer 1: Verilator static lint
    if shutil.which("verilator"):
        lint_res = _run_cmd(["verilator", "--lint-only", "-Wall", str(rtl_file)], timeout=timeout)
        report["stages"]["verilator_lint"] = lint_res
        report["diagnostics"].extend(parse_verilog_diagnostics(lint_res["stderr"]))
        if lint_res["returncode"] != 0:
            return report
    else:
        report["stages"]["verilator_lint"] = {"skipped": True, "reason": "verilator not found on PATH"}

    # Layer 2: iverilog compile + vvp functional simulation
    if not (shutil.which("iverilog") and shutil.which("vvp")):
        report["stages"]["simulation"] = {"skipped": True, "reason": "iverilog/vvp not found on PATH"}
        return report

    with tempfile.TemporaryDirectory() as tmpdir:
        sim_bin = Path(tmpdir) / "sim.out"
        comp = _run_cmd(["iverilog", "-g2012", "-o", str(sim_bin), str(rtl_file), str(tb_file)], timeout=timeout)
        report["stages"]["compile"] = comp
        if comp["returncode"] != 0:
            report["diagnostics"].extend(parse_verilog_diagnostics(comp["stderr"]))
            return report

        sim = _run_cmd(["vvp", str(sim_bin)], timeout=timeout)
        report["stages"]["simulate"] = sim
        if sim["returncode"] == 0 and "PASS:" in sim["stdout"] and "FAIL:" not in sim["stdout"]:
            report["passed"] = True

    return report


def main() -> None:
    if len(sys.argv) != 3:
        print("Usage: python -m verifiable_eda.verilog_verifier <rtl.v> <tb.v>")
        sys.exit(2)
    res = verify_verilog(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    sys.exit(0 if res["passed"] else 1)


if __name__ == "__main__":
    main()
