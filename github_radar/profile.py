from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .config import RadarConfig


WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9+_.-]{2,}")
STOP = {
    "active", "reference", "python", "markdown", "project", "readme", "scripts",
    "desktop", "current", "status", "tool", "tools", "data",
}


def infer_profile(config: RadarConfig, feedback: dict[str, dict[str, Any]]) -> dict[str, Any]:
    registry_path = config.workspace_root / "06-knowledge/weyrag/index/projects_registry.json"
    counter: Counter[str] = Counter()
    projects: list[str] = []
    if registry_path.exists():
        raw = json.loads(registry_path.read_text(encoding="utf-8"))
        for project in raw.get("projects", []):
            # Reference/upstream repositories are things we study, not evidence
            # that the workspace needs more projects from the same category.
            if project.get("status") != "active":
                continue
            projects.append(str(project.get("name") or ""))
            text = " ".join(
                [
                    str(project.get("name") or ""),
                    str(project.get("summary") or ""),
                    " ".join(project.get("tech_stack") or []),
                    " ".join(project.get("typical_tasks") or []),
                ]
            ).lower()
            for word in WORD_RE.findall(text):
                word = word.lower()
                if word not in STOP:
                    counter[word] += 1

    for topic, weight in config.related_topics.items():
        counter[topic.lower()] += max(1, round(weight * 5))
    saved = [repo for repo, row in feedback.items() if row.get("action") == "save"]
    profile = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_projects": projects,
        "top_terms": [{"term": term, "weight": count} for term, count in counter.most_common(60)],
        "configured_topics": config.related_topics,
        "saved_repositories": saved,
        "excluded_topics": config.excluded_topics,
    }
    config.profile_path.parent.mkdir(parents=True, exist_ok=True)
    config.profile_path.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return profile


def load_or_refresh_profile(config: RadarConfig, feedback: dict[str, dict[str, Any]]) -> dict[str, Any]:
    # Registry and feedback are both cheap to read and may change between daily
    # runs, so the inferred layer is rebuilt every time. User preferences remain
    # separate in config/default.yaml and are never overwritten here.
    return infer_profile(config, feedback)
