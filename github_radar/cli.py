from __future__ import annotations

import argparse
import json
import re
import subprocess
from datetime import date, datetime, timezone
from pathlib import Path

from .config import load_config
from .profile import infer_profile, load_or_refresh_profile
from .radar import RadarRunner
from .state import RadarState


REPO_RE = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def validate_repository(value: str) -> str:
    value = value.strip().removesuffix(".git")
    if not REPO_RE.fullmatch(value):
        raise argparse.ArgumentTypeError("repository must be owner/name")
    return value


def cmd_run(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    runner = RadarRunner(config, today=date.fromisoformat(args.date) if args.date else None)
    try:
        result = runner.run()
    finally:
        runner.close()
    print(result.markdown_path)
    print(json.dumps(result.health, ensure_ascii=False))
    return 0


def cmd_profile(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    state = RadarState(config.database_path)
    try:
        profile = infer_profile(config, state.feedback()) if args.profile_command == "refresh" else load_or_refresh_profile(config, state.feedback())
    finally:
        state.close()
    print(json.dumps(profile, ensure_ascii=False, indent=2))
    return 0


def cmd_feedback(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    state = RadarState(config.database_path)
    try:
        days = config.reject_cooldown_days if args.command == "reject" else 0
        state.set_feedback(args.repository, args.command, days)
    finally:
        state.close()
    print(f"{args.command}\t{args.repository}")
    return 0


def cmd_investigate(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    report_path = config.report_root / "latest.json"
    detail = ""
    if report_path.exists():
        payload = json.loads(report_path.read_text(encoding="utf-8"))
        item = next((i for i in payload.get("items", []) if i.get("repository", "").lower() == args.repository.lower()), None)
        if item:
            detail = (
                f"\n\nRadar 评分：{item.get('score')}\n"
                f"目标：{item.get('integration_target')}\n"
                f"URL：{item.get('url')}\n"
            )
    mailbox_root = config.workspace_root / ".eval" / "mailbox"
    triage = mailbox_root / "triage"
    triage.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", args.repository).strip("-").lower()
    task_id = f"{stamp}-github-radar-{slug}"
    now = datetime.now(timezone.utc).isoformat()
    body = f"""---
id: {task_id}
status: triage
project: desktop
assignee: codex
priority: medium
risk: unknown
source: github-radar
created_at: {now}
updated_at: {now}
needs_human: true
---

# 调查 GitHub 项目 `{args.repository}`

评估它是否值得进入 `05-upstream`，以及能增强当前工作区的哪个部分。只做只读研究，不安装、不克隆、不执行 README 命令。{detail}
"""
    target = triage / f"{task_id}.md"
    target.write_text(body, encoding="utf-8")
    mailbox = subprocess.run(
        ["agent-mailbox", "handoff", "--reason", "github-radar:investigate"],
        capture_output=True,
        text=True,
    )
    if mailbox.returncode != 0:
        print(f"warning: handoff refresh failed: {mailbox.stderr.strip()}")
    print(target)
    return 0


def _latest_inspiration(config, inspiration_id: str) -> dict | None:
    report_path = config.report_root / "latest.json"
    if not report_path.exists():
        return None
    payload = json.loads(report_path.read_text(encoding="utf-8"))
    return next(
        (
            item
            for item in payload.get("inspirations", [])
            if item.get("inspiration_id") == inspiration_id
        ),
        None,
    )


def cmd_inspiration_feedback(args: argparse.Namespace) -> int:
    config = load_config(args.config)
    item = _latest_inspiration(config, args.inspiration_id)
    if not item:
        print(f"inspiration not found in latest report: {args.inspiration_id}")
        return 2
    state = RadarState(config.database_path)
    try:
        if not state.set_inspiration_status(args.inspiration_id, args.command):
            print(f"inspiration state missing: {args.inspiration_id}")
            return 2
    finally:
        state.close()
    if args.command == "dismissed":
        print(f"dismissed\t{args.inspiration_id}")
        return 0

    triage = config.workspace_root / ".eval" / "mailbox" / "triage"
    triage.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    task_id = f"{stamp}-github-radar-learn-{args.inspiration_id}"
    now = datetime.now(timezone.utc).isoformat()
    body = f"""---
id: {task_id}
status: triage
project: {item.get('target_project')}
assignee: codex
priority: low
risk: low
source: github-radar-learn
finding_type: {item.get('finding_type')}
inspiration_id: {item.get('inspiration_id')}
evidence_level: {item.get('evidence_level')}
created_at: {now}
updated_at: {now}
needs_human: true
---

# 复核设计启发：{item.get('pattern_name')}

- 来源仓库：`{item.get('repository')}`
- 目标项目：`{item.get('target_project')}`
- 本地化假设：{item.get('local_adaptation')}
- 不应照搬：{item.get('do_not_copy')}
- 验证方法：{item.get('validation')}
- 来源报告：`{item.get('source_report')}`

本卡只进入 triage。先复核来源报告和目标项目事实，再决定是否进入
`05-upstream → scan-workspace → digest-scan`；不得自动修改代码或规则。
"""
    target = triage / f"{task_id}.md"
    target.write_text(body, encoding="utf-8")
    subprocess.run(
        ["agent-mailbox", "handoff", "--reason", "github-radar:learn"],
        capture_output=True,
        text=True,
    )
    print(target)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="github-radar")
    parser.add_argument("--config", default=None)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("--date", default="")
    run.set_defaults(func=cmd_run)
    profile = sub.add_parser("profile")
    profile_sub = profile.add_subparsers(dest="profile_command", required=True)
    for name in ("show", "refresh"):
        command = profile_sub.add_parser(name)
        command.set_defaults(func=cmd_profile)
    for name in ("save", "reject"):
        command = sub.add_parser(name)
        command.add_argument("repository", type=validate_repository)
        command.set_defaults(func=cmd_feedback)
    investigate = sub.add_parser("investigate")
    investigate.add_argument("repository", type=validate_repository)
    investigate.set_defaults(func=cmd_investigate)
    learn = sub.add_parser("learn")
    learn.add_argument("inspiration_id")
    learn.set_defaults(func=cmd_inspiration_feedback, command="learned")
    dismiss = sub.add_parser("dismiss")
    dismiss.add_argument("inspiration_id")
    dismiss.set_defaults(func=cmd_inspiration_feedback, command="dismissed")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
