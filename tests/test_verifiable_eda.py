"""Unit tests for Verilog log parsing, RTL precheck, KiCad DRC/schematic inspection, and repair loop."""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from verifiable_eda.kicad_drc import inspect_kicad_sch, summarize_drc
from verifiable_eda.repair_loop import run_repair_loop
from verifiable_eda.verilog_verifier import parse_verilog_diagnostics, static_rtl_precheck

ROOT = Path(__file__).resolve().parents[1]


class TestVerilogVerifier(unittest.TestCase):
    def test_parse_verilator_and_iverilog_logs(self):
        sample_log = (
            "%Warning-WIDTH: counter.v:12:25: Operator ADD expects 4 bits on RHS, but RHS has 1 bits.\n"
            "%Error: fsm.v:28:5: syntax error, unexpected END\n"
            "sync_fifo.v:41: error: Unable to bind wire/reg `rd_ptr_bad'\n"
        )
        diags = parse_verilog_diagnostics(sample_log)
        self.assertEqual(len(diags), 3)
        self.assertEqual(diags[0]["code"], "WIDTH")
        self.assertEqual(diags[0]["line"], 12)
        self.assertEqual(diags[1]["severity"], "error")
        self.assertEqual(diags[2]["file"], "sync_fifo.v")

    def test_static_rtl_precheck_flags_blocking_in_sequential(self):
        bad_rtl = "module m(input clk, output reg q);\nalways @(posedge clk) begin\n  q = 1'b1;\nend\nendmodule\n"
        diags = static_rtl_precheck(bad_rtl)
        codes = {d["code"] for d in diags}
        self.assertIn("BLKSEQ", codes)

    def test_clean_example_rtl_passes_precheck(self):
        for fname in ("counter.v", "fsm_1011.v", "sync_fifo.v"):
            text = (ROOT / "examples" / "verilog" / fname).read_text(encoding="utf-8")
            diags = static_rtl_precheck(text, filename=fname)
            self.assertEqual(diags, [], f"Unexpected diagnostics in {fname}: {diags}")


class TestKiCadTools(unittest.TestCase):
    def test_summarize_drc_json(self):
        path = ROOT / "examples" / "kicad" / "sample_drc_report.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        summary = summarize_drc(data, source_hash="abc123")
        self.assertFalse(summary["drc_passed"])
        self.assertEqual(summary["error_count"], 3)
        self.assertEqual(summary["warning_count"], 1)
        self.assertEqual(summary["unconnected_count"], 1)
        self.assertEqual(summary["source_sha256"], "abc123")

    def test_inspect_kicad_sch(self):
        sch = ROOT / "examples" / "kicad" / "minimal_demo.kicad_sch"
        info = inspect_kicad_sch(sch)
        self.assertEqual(info["symbol_count"], 3)
        self.assertEqual(info["wire_segments"], 2)
        self.assertIn("VDD_3V3", info["net_labels"])
        self.assertIn("U1", info["references"])


class TestRepairLoop(unittest.TestCase):
    def test_multi_turn_repair_converges(self):
        attempts = [
            "module a(input clk, output reg q); always @(posedge clk) begin q = 1; end",
            "module a(input clk, output reg q); always @(posedge clk) begin q <= 1; end endmodule",
        ]
        res = run_repair_loop(
            task_id="t1",
            spec="Register 1 on posedge clk",
            generator=lambda spec, fb, turn: attempts[turn - 1],
            verifier=lambda code: (len(static_rtl_precheck(code)) == 0, static_rtl_precheck(code)),
            max_turns=3,
        )
        self.assertTrue(res.passed)
        self.assertEqual(res.turns_used, 2)
        self.assertFalse(res.trajectory[0].passed)
        self.assertTrue(res.trajectory[1].passed)


if __name__ == "__main__":
    unittest.main()
