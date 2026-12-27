"""KiCad DRC JSON aggregator, SHA-256 artifact binding, and .kicad_sch S-expression inspector."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from pathlib import Path


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize_drc(report: dict, source_hash: str | None = None) -> dict:
    """Aggregate KiCad DRC/unconnected violations into compact feedback for a PCB agent."""
    violations = report.get("violations", [])
    unconnected = report.get("unconnected_items", [])
    all_items = violations + unconnected

    errors = [x for x in all_items if x.get("severity") == "error"]
    warnings = [x for x in all_items if x.get("severity") == "warning"]
    by_type = Counter(x.get("type", "unknown") for x in errors)

    actionable = []
    for item in errors:
        locs = [
            f"{sub.get('description')} @ ({sub.get('pos', {}).get('x')}, {sub.get('pos', {}).get('y')})"
            for sub in item.get("items", [])
        ]
        actionable.append({
            "type": item.get("type"),
            "description": item.get("description"),
            "locations": locs,
        })

    return {
        "source": report.get("source"),
        "source_sha256": source_hash,
        "kicad_version": report.get("kicad_version"),
        "drc_passed": len(errors) == 0,
        "error_count": len(errors),
        "warning_count": len(warnings),
        "unconnected_count": len(unconnected),
        "error_by_type": dict(by_type),
        "actionable_feedback": actionable,
    }


def run_kicad_cli_drc(pcb_path: Path, timeout: int = 60) -> dict:
    """Invoke `kicad-cli pcb drc --format json` and bind output to the input PCB SHA-256."""
    if not shutil.which("kicad-cli"):
        raise RuntimeError("kicad-cli not found on PATH. Install KiCad or test with --json <report.json>.")
    with tempfile.TemporaryDirectory() as tmpdir:
        out_json = Path(tmpdir) / "drc.json"
        subprocess.run(
            ["kicad-cli", "pcb", "drc", "--format", "json", "--severity-all", "-o", str(out_json), str(pcb_path)],
            timeout=timeout,
            check=False,
        )
        data = json.loads(out_json.read_text(encoding="utf-8"))
        return summarize_drc(data, source_hash=sha256_file(pcb_path))


def inspect_kicad_sch(sch_path: Path) -> dict:
    """Parse key structural metadata from a KiCad S-expression schematic (.kicad_sch)."""
    text = sch_path.read_text(encoding="utf-8", errors="replace")
    lib_ids = re.findall(r'\(symbol\s+\(lib_id\s+"([^"]+)"\)', text)
    refs = re.findall(r'\(property\s+"Reference"\s+"([^"]+)"', text)
    labels = re.findall(r'\((?:global_label|label|hierarchical_label)\s+"([^"]+)"', text)
    wires = re.findall(r'\(wire\s+\(pts', text)
    return {
        "file": str(sch_path),
        "sha256": sha256_file(sch_path),
        "size_bytes": sch_path.stat().st_size,
        "symbol_count": len(lib_ids),
        "references": sorted(set(refs)),
        "unique_lib_ids": sorted(set(lib_ids)),
        "wire_segments": len(wires),
        "net_labels": sorted(set(labels)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="KiCad DRC JSON parser & .kicad_sch inspector")
    parser.add_argument("--json", type=Path, help="Path to an existing KiCad DRC JSON report")
    parser.add_argument("--pcb", type=Path, help="Path to a .kicad_pcb file to check via kicad-cli")
    parser.add_argument("--inspect-sch", type=Path, help="Path to a .kicad_sch schematic to inspect")
    args = parser.parse_args()

    if args.json:
        data = json.loads(args.json.read_text(encoding="utf-8"))
        print(json.dumps(summarize_drc(data, source_hash=sha256_file(args.json)), ensure_ascii=False, indent=2))
    elif args.pcb:
        print(json.dumps(run_kicad_cli_drc(args.pcb), ensure_ascii=False, indent=2))
    elif args.inspect_sch:
        print(json.dumps(inspect_kicad_sch(args.inspect_sch), ensure_ascii=False, indent=2))
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
