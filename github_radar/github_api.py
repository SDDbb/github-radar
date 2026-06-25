from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any


class GitHubAPI:
    def __init__(self, cache_root: Path, request_budget: int = 50, token: str | None = None) -> None:
        self.cache_root = cache_root
        self.cache_root.mkdir(parents=True, exist_ok=True)
        self.token = token or os.environ.get("GITHUB_TOKEN")
        self.request_budget = request_budget if not self.token else max(request_budget, 200)
        self.requests_used = 0
        self.degraded_reasons: list[str] = []

    def _cache_path(self, key: str) -> Path:
        safe = "".join(ch if ch.isalnum() or ch in "._-" else "_" for ch in key)
        return self.cache_root / f"{safe}.json"

    def get(self, url: str, cache_key: str) -> tuple[Any, bool]:
        cache_path = self._cache_path(cache_key)
        cached: dict[str, Any] = {}
        if cache_path.exists():
            try:
                cached = json.loads(cache_path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                cached = {}
        if self.requests_used >= self.request_budget:
            if cached:
                self.degraded_reasons.append("request_budget_exhausted")
                return cached.get("payload"), True
            raise RuntimeError("GitHub request budget exhausted")

        headers = {
            "Accept": "application/vnd.github+json",
            "User-Agent": "github-radar/0.1",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        if cached.get("etag"):
            headers["If-None-Match"] = cached["etag"]

        self.requests_used += 1
        request = urllib.request.Request(url, headers=headers)
        for attempt in range(3):
            try:
                with urllib.request.urlopen(request, timeout=20) as response:
                    if response.status == 304 and cached:
                        return cached.get("payload"), False
                    payload = json.loads(response.read().decode("utf-8"))
                    cache_path.write_text(
                        json.dumps(
                            {"etag": response.headers.get("ETag"), "payload": payload},
                            ensure_ascii=False,
                        ),
                        encoding="utf-8",
                    )
                    return payload, False
            except urllib.error.HTTPError as exc:
                if exc.code == 304 and cached:
                    return cached.get("payload"), False
                if exc.code in {403, 429}:
                    self.degraded_reasons.append(f"github_rate_limit:{exc.code}")
                    if cached:
                        return cached.get("payload"), True
                if attempt == 2:
                    if cached:
                        self.degraded_reasons.append(f"github_http:{exc.code}")
                        return cached.get("payload"), True
                    raise
            except (urllib.error.URLError, TimeoutError):
                if attempt == 2:
                    if cached:
                        self.degraded_reasons.append("github_network_error")
                        return cached.get("payload"), True
                    raise
            time.sleep(2**attempt)
        raise RuntimeError("unreachable")

    def search_repositories(self, query: str, limit: int = 20) -> tuple[list[dict[str, Any]], bool]:
        encoded = urllib.parse.quote(query)
        payload, stale = self.get(
            f"https://api.github.com/search/repositories?q={encoded}&sort=updated&order=desc&per_page={limit}",
            f"search-{query}",
        )
        return list((payload or {}).get("items") or []), stale

    def repository(self, repository: str) -> tuple[dict[str, Any], bool]:
        payload, stale = self.get(
            f"https://api.github.com/repos/{repository}",
            f"repo-{repository}",
        )
        return dict(payload or {}), stale

    def latest_release(self, repository: str) -> tuple[dict[str, Any] | None, bool]:
        try:
            payload, stale = self.get(
                f"https://api.github.com/repos/{repository}/releases/latest",
                f"release-{repository}",
            )
            return dict(payload or {}), stale
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None, False
            raise

    def readme(self, repository: str) -> tuple[str, bool]:
        return self.raw_readme(repository, "main")

    def raw_readme(self, repository: str, default_branch: str) -> tuple[str, bool]:
        cache_path = self._cache_path(f"raw-readme-{repository}")
        for filename in ("README.md", "README.rst", "README"):
            url = f"https://raw.githubusercontent.com/{repository}/{default_branch}/{filename}"
            try:
                request = urllib.request.Request(url, headers={"User-Agent": "github-radar/0.1"})
                with urllib.request.urlopen(request, timeout=20) as response:
                    text = response.read(500_000).decode("utf-8", errors="ignore")
                    cache_path.write_text(text, encoding="utf-8")
                    return text[:12_000], False
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
                continue
        if cache_path.exists():
            return cache_path.read_text(encoding="utf-8", errors="ignore")[:12_000], True
        return "", False

    def release_feed(self, repository: str) -> tuple[dict[str, Any] | None, bool]:
        cache_path = self._cache_path(f"release-feed-{repository}")
        url = f"https://github.com/{repository}/releases.atom"
        stale = False
        try:
            request = urllib.request.Request(url, headers={"User-Agent": "github-radar/0.1"})
            with urllib.request.urlopen(request, timeout=20) as response:
                text = response.read(1_000_000).decode("utf-8", errors="ignore")
                cache_path.write_text(text, encoding="utf-8")
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            if not cache_path.exists():
                return None, False
            text = cache_path.read_text(encoding="utf-8", errors="ignore")
            stale = True
        try:
            root = ET.fromstring(text)
            ns = {"atom": "http://www.w3.org/2005/Atom"}
            entry = root.find("atom:entry", ns)
            if entry is None:
                return None, stale
            link = entry.find("atom:link", ns)
            return {
                "tag_name": (entry.findtext("atom:title", default="", namespaces=ns) or "").strip(),
                "published_at": entry.findtext("atom:updated", default="", namespaces=ns),
                "html_url": link.get("href") if link is not None else None,
            }, stale
        except ET.ParseError:
            return None, stale
