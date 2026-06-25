from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Any


REPLAY_SPECS = (
    {
        "repository": "DeusData/codebase-memory-mcp",
        "report": "codebase_memory_mcp_evaluation.md",
        "finding_type": "design_pattern",
        "pattern_name": "增量源码索引与结构化概览",
        "target_project": "weyrag",
        "positive_terms": ("结构图", "符号信息"),
        "warning_terms": ("跨文件调用", "漏掉"),
        "local_adaptation": "只借鉴增量指纹、符号目录和紧凑结构概览，不引入常驻 MCP。",
        "do_not_copy": "不要把调用图当作事实来源；Python 跨文件 caller 必须继续用 rg 或测试核对。",
        "validation": "对固定跨文件调用样本同时跑结构索引与 rg，任何漏报都阻止升级为事实层。",
    },
    {
        "repository": "yvgude/lean-ctx",
        "report": "lean_ctx_evaluation.md",
        "finding_type": "operational_rule",
        "pattern_name": "按输出类型选择性压缩",
        "target_project": "Codex 工作流 / github-radar",
        "positive_terms": ("大文件先输出结构", "短输出应原样保留"),
        "warning_terms": ("固定上下文成本", "1,359 Token"),
        "local_adaptation": "延续 rg、按行读取和安静测试；只有明显冗长输出才做结构压缩。",
        "do_not_copy": "不要为偶发压缩收益注册每轮携带固定 schema 的 MCP。",
        "validation": "同时统计压缩节省量与每轮固定工具面成本，按真实会话计算净 Token 收益。",
    },
    {
        "repository": "axoviq-ai/synthadoc",
        "report": "synthadoc_evaluation.md",
        "finding_type": "memory_pattern",
        "pattern_name": "知识草稿生命周期与生成成本审计",
        "target_project": "weyrag / Obsidian",
        "positive_terms": ("候选资料", "生成成本"),
        "warning_terms": ("事实", "行级引用"),
        "local_adaptation": "把候选、草稿、审阅、发布和归档状态显式化，并记录模型、Token、耗时和来源。",
        "do_not_copy": "没有数值事实回归和行级引用时，不得把生成页升级为可信知识。",
        "validation": "固定检查数值、单位、状态和最终决策；零行级引用必须判为审计失败。",
    },
)


def _paragraphs(text: str) -> list[str]:
    return [
        re.sub(r"\s+", " ", block).strip()
        for block in re.split(r"\n\s*\n", text)
        if block.strip() and not block.lstrip().startswith("```")
    ]


def _evidence(text: str, terms: tuple[str, ...]) -> str:
    blocks = _paragraphs(text)
    for block in blocks:
        lowered = block.lower()
        if all(term.lower() in lowered for term in terms):
            return block[:500]
    for term in terms:
        for block in blocks:
            if term.lower() in block.lower():
                return block[:500]
    return ""


def replay_inspirations(project_root: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for spec in REPLAY_SPECS:
        path = project_root / "docs" / str(spec["report"])
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        positive = _evidence(text, spec["positive_terms"])
        warning = _evidence(text, spec["warning_terms"])
        if not positive or not warning:
            continue
        evidence_hash = hashlib.sha256(
            f"{positive}\n{warning}".encode("utf-8")
        ).hexdigest()[:16]
        inspiration_id = hashlib.sha256(
            (
                f"{spec['repository']}|{spec['finding_type']}|"
                f"{spec['pattern_name']}|{evidence_hash}"
            ).encode("utf-8")
        ).hexdigest()[:12]
        rows.append(
            {
                "inspiration_id": inspiration_id,
                "repository": spec["repository"],
                "finding_type": spec["finding_type"],
                "pattern_name": spec["pattern_name"],
                "target_project": spec["target_project"],
                "source_evidence": positive,
                "warning_evidence": warning,
                "evidence_hash": evidence_hash,
                "evidence_level": "locally-verified",
                "local_adaptation": spec["local_adaptation"],
                "do_not_copy": spec["do_not_copy"],
                "validation": spec["validation"],
                "score": 90.0,
                "source_report": f"docs/{spec['report']}",
                "status": "shown",
            }
        )
    return rows
