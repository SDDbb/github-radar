#!/usr/bin/env python3
"""Compare codebase-memory-mcp structural queries with direct ripgrep lookups."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any


PROJECT = "tmp-eval-cbm-sample-project"
QUALIFIED_ANALYZE = (
    "tmp-eval-cbm-sample-project.src.fin_agent.valuation."
    "maintenance_capex.analyze_maintenance_capex"
)

CASES: list[dict[str, Any]] = [
    {
        "id": "architecture",
        "question": "给出项目语言、节点、边和入口概览",
        "tool": "get_architecture",
        "args": {"project": PROJECT, "aspects": ["all"]},
        "cbm_expect": '"total_nodes"',
        "rg": ["--files"],
        "rg_expect": "src/fin_agent/market_scan.py",
    },
    {
        "id": "market_scan_class",
        "question": "定位 MarketScanRunner",
        "tool": "search_graph",
        "args": {"project": PROJECT, "name_pattern": ".*MarketScanRunner.*", "limit": 20},
        "cbm_expect": "src/fin_agent/market_scan.py",
        "rg": ["-n", "class MarketScanRunner"],
        "rg_expect": "market_scan.py",
    },
    {
        "id": "maintenance_function",
        "question": "定位维护 CAPEX 主函数并返回结构信息",
        "tool": "search_graph",
        "args": {
            "project": PROJECT,
            "name_pattern": ".*analyze_maintenance_capex.*",
            "limit": 20,
        },
        "cbm_expect": '"complexity":2',
        "rg": ["-n", "def analyze_maintenance_capex"],
        "rg_expect": "maintenance_capex.py",
    },
    {
        "id": "maintenance_source",
        "question": "读取维护 CAPEX 主函数完整源码",
        "tool": "get_code_snippet",
        "args": {"project": PROJECT, "qualified_name": QUALIFIED_ANALYZE},
        "cbm_expect": "return MaintenanceAnalysis",
        "rg": ["-n", "-A", "50", "def analyze_maintenance_capex"],
        "rg_expect": "return MaintenanceAnalysis",
    },
    {
        "id": "maintenance_callees",
        "question": "列出维护 CAPEX 主函数调用的辅助函数",
        "tool": "trace_path",
        "args": {
            "project": PROJECT,
            "function_name": "analyze_maintenance_capex",
            "direction": "outbound",
            "max_depth": 2,
        },
        "cbm_expect": "_analyze_da_year",
        "rg": ["-n", "_analyze_da_year|_analyze_sales_year|_summarize_method"],
        "rg_expect": "_analyze_da_year",
    },
    {
        "id": "maintenance_caller",
        "question": "找出谁调用维护 CAPEX 主函数",
        "tool": "trace_path",
        "args": {
            "project": PROJECT,
            "function_name": "analyze_maintenance_capex",
            "direction": "inbound",
            "max_depth": 3,
        },
        "cbm_expect": "MarketScanRunner.run",
        "rg": ["-n", "analyze_maintenance_capex\\("],
        "rg_expect": "market_scan.py",
    },
    {
        "id": "balance_history",
        "question": "区分生产和测试中的 fetch_balancesheet_history",
        "tool": "search_graph",
        "args": {
            "project": PROJECT,
            "name_pattern": ".*fetch_balancesheet_history.*",
            "limit": 20,
        },
        "cbm_expect": "src/fin_agent/clients/tushare_client.py",
        "rg": ["-n", "def fetch_balancesheet_history"],
        "rg_expect": "tushare_client.py",
    },
    {
        "id": "market_value_unit",
        "question": "定位 total_mv_cny 单位修复影响范围",
        "tool": "search_code",
        "args": {"project": PROJECT, "pattern": "total_mv_cny", "limit": 20},
        "cbm_expect": '"total_grep_matches":10',
        "rg": ["-n", "total_mv_cny"],
        "rg_expect": "market_scan.py",
    },
    {
        "id": "cli_entry",
        "question": "定位 market-scan CLI 注册和执行入口",
        "tool": "search_code",
        "args": {"project": PROJECT, "pattern": "market-scan", "limit": 20},
        "cbm_expect": "src/fin_agent/cli.py",
        "rg": ["-n", "market-scan"],
        "rg_expect": "cli.py",
    },
    {
        "id": "maintenance_tests",
        "question": "定位维护 CAPEX 的测试覆盖",
        "tool": "search_code",
        "args": {"project": PROJECT, "pattern": "analyze_maintenance_capex", "limit": 30},
        "cbm_expect": "tests/unit/test_maintenance_capex.py",
        "rg": ["-n", "analyze_maintenance_capex"],
        "rg_expect": "tests/unit/test_maintenance_capex.py",
    },
]


def run_command(command: list[str], *, cwd: Path, env: dict[str, str]) -> dict[str, Any]:
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000
    return {
        "returncode": completed.returncode,
        "elapsed_ms": round(elapsed_ms, 3),
        "stdout": completed.stdout,
        "stderr": completed.stderr,
        "output_bytes": len(completed.stdout.encode("utf-8")),
    }


def compact(text: str) -> str:
    return "".join(text.split())


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--binary", required=True)
    parser.add_argument("--cache-dir", required=True)
    parser.add_argument("--repo-copy", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    repo_copy = Path(args.repo_copy)
    env = dict(os.environ)
    env["CBM_CACHE_DIR"] = str(Path(args.cache_dir).expanduser())
    rows = []
    for case in CASES:
        cbm = run_command(
            [
                args.binary,
                "cli",
                case["tool"],
                json.dumps(case["args"], ensure_ascii=False),
            ],
            cwd=repo_copy,
            env=env,
        )
        rg = run_command(["rg", *case["rg"]], cwd=repo_copy, env=env)
        cbm_ok = cbm["returncode"] == 0 and compact(case["cbm_expect"]) in compact(cbm["stdout"])
        rg_ok = rg["returncode"] in {0, 1} and case["rg_expect"] in rg["stdout"]
        rows.append(
            {
                "id": case["id"],
                "question": case["question"],
                "cbm_tool": case["tool"],
                "cbm_ok": cbm_ok,
                "cbm_elapsed_ms": cbm["elapsed_ms"],
                "cbm_output_bytes": cbm["output_bytes"],
                "cbm_stdout": cbm["stdout"],
                "cbm_stderr": cbm["stderr"],
                "rg_ok": rg_ok,
                "rg_elapsed_ms": rg["elapsed_ms"],
                "rg_output_bytes": rg["output_bytes"],
                "rg_stdout": rg["stdout"],
            }
        )

    output = {
        "project": PROJECT,
        "repo_copy": str(repo_copy),
        "binary": args.binary,
        "cases": rows,
        "summary": {
            "cbm_passed": sum(row["cbm_ok"] for row in rows),
            "rg_passed": sum(row["rg_ok"] for row in rows),
            "case_count": len(rows),
            "cbm_total_ms": round(sum(row["cbm_elapsed_ms"] for row in rows), 3),
            "rg_total_ms": round(sum(row["rg_elapsed_ms"] for row in rows), 3),
            "cbm_total_output_bytes": sum(row["cbm_output_bytes"] for row in rows),
            "rg_total_output_bytes": sum(row["rg_output_bytes"] for row in rows),
        },
    }
    target = Path(args.output)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(output, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(output["summary"], ensure_ascii=False))
    return 0 if output["summary"]["cbm_passed"] >= 8 else 1


if __name__ == "__main__":
    raise SystemExit(main())
