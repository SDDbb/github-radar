from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class RadarConfig:
    project_root: Path
    workspace_root: Path
    output_root: Path
    daily_size: int
    discovery_count: int
    tracked_count: int
    related_count: int
    exploration_count: int
    gap_count: int
    gap_readme_limit: int
    readme_limit: int
    request_budget_without_token: int
    reject_cooldown_days: int
    cheap_llm_router_bin: Path
    summary_tier: str
    related_topics: dict[str, float]
    exploration_buckets: list[list[str]]
    workspace_gaps: list[dict[str, Any]]
    excluded_topics: list[str]

    @property
    def database_path(self) -> Path:
        return self.output_root / "state" / "github_radar.sqlite3"

    @property
    def report_root(self) -> Path:
        return self.output_root / "reports"

    @property
    def cache_root(self) -> Path:
        return self.output_root / "cache"

    @property
    def profile_path(self) -> Path:
        return self.output_root / "profile" / "inferred_profile.json"


def load_config(path: str | Path | None = None) -> RadarConfig:
    project_root = Path(__file__).resolve().parents[1]
    config_path = Path(path).expanduser() if path else project_root / "config" / "default.yaml"
    raw: dict[str, Any] = yaml.safe_load(config_path.read_text(encoding="utf-8")) or {}
    local_path = project_root / "config" / "local.yaml"
    if path is None and local_path.exists():
        overrides = yaml.safe_load(local_path.read_text(encoding="utf-8")) or {}
        for key, value in overrides.items():
            if isinstance(value, dict) and isinstance(raw.get(key), dict):
                raw[key] = {**raw[key], **value}
            else:
                raw[key] = value
    workspace_root = Path(raw.get("workspace_root", Path.home() / "my-workspace")).expanduser()
    output_root = Path(raw.get("output_root", "data")).expanduser()
    if not output_root.is_absolute():
        output_root = project_root / output_root
    return RadarConfig(
        project_root=project_root,
        workspace_root=workspace_root,
        output_root=output_root,
        daily_size=int(raw.get("daily_size", 20)),
        discovery_count=int(raw.get("discovery_count", 14)),
        tracked_count=int(raw.get("tracked_count", 6)),
        related_count=int(raw.get("related_count", 14)),
        exploration_count=int(raw.get("exploration_count", 6)),
        gap_count=int(raw.get("gap_count", 3)),
        gap_readme_limit=int(raw.get("gap_readme_limit", 9)),
        readme_limit=int(raw.get("readme_limit", 20)),
        request_budget_without_token=int(raw.get("request_budget_without_token", 50)),
        reject_cooldown_days=int(raw.get("reject_cooldown_days", 90)),
        cheap_llm_router_bin=Path(raw.get("cheap_llm_router_bin", "~/.local/bin/cheap-llm-router")).expanduser(),
        summary_tier=str(raw.get("summary_tier", "flash")),
        related_topics={str(k): float(v) for k, v in (raw.get("related_topics") or {}).items()},
        exploration_buckets=[[str(item) for item in bucket] for bucket in raw.get("exploration_buckets", [])],
        workspace_gaps=[dict(item) for item in raw.get("workspace_gaps", [])],
        excluded_topics=[str(item).lower() for item in raw.get("excluded_topics", [])],
    )
