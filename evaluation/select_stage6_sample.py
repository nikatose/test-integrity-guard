"""Select and freeze 100 independent merged PRs that change test-related files.

The checked-in Stage 6 manifest is imported from the successful pre-scan artifact.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from github_http import open_api

# The checked-in Stage 6 manifest is frozen before any paired-mode scan.
ROOT = Path(__file__).resolve().parents[1]
BASELINE = ROOT / "evaluation" / "v0.2.0-pr-sample.json"
OUTPUT = ROOT / "evaluation" / "stage6-new-pr-sample.json"
API = "https://api.github.com"


def api_json(url: str, token: str) -> dict:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "User-Agent": "test-integrity-guard-stage6-sample-selector",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    error = "unknown error"
    for attempt in range(7):
        try:
            with open_api(request, timeout=60) as response:
                return json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            error = f"HTTP {exc.code}: {exc.read(500).decode('utf-8', errors='replace')}"
            if exc.code not in {403, 429, 500, 502, 503, 504}:
                break
        except (OSError, TimeoutError) as exc:
            error = f"{type(exc).__name__}: {exc}"
        time.sleep(min(2 ** attempt, 60))
    raise RuntimeError(f"GitHub API request failed: {url}: {error}")


def month_ranges() -> list[tuple[str, str, str]]:
    ranges = []
    for month in range(1, 13):
        start = f"2026-{month:02d}-01"
        if month == 12:
            end = "2026-12-25"
        else:
            import calendar
            end = f"2026-{month:02d}-{calendar.monthrange(2026, month)[1]:02d}"
        ranges.append((f"2026-{month:02d}", start, end))
    return ranges


def test_related_path(path: str) -> bool:
    value = path.lower().replace("\\", "/")
    base = value.rsplit("/", 1)[-1]
    if base.endswith((".md", ".rst", ".txt")):
        return False
    parts = set(value.split("/"))
    if parts.intersection({"test", "tests", "spec", "specs", "__tests__"}):
        return True
    if re.match(r"^test[^/]*\.py$", base) or re.search(r"_test\.(py|go|rs|rb|swift)$", base):
        return True
    if re.search(r"(?:\.test|\.spec)\.(?:js|jsx|ts|tsx|mjs|cjs|mts|cts)$", base):
        return True
    if re.search(r"(?:Test|Tests)\.(?:java|kt|cs|php)$", base):
        return True
    if value.startswith(".github/workflows/"):
        return any(term in base for term in ("test", "ci", "check"))
    if base in {"pytest.ini", "tox.ini", ".coveragerc", "phpunit.xml"}:
        return True
    if base.startswith(("jest.config.", "vitest.config.", "playwright.config.")):
        return True
    return False


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is required")

    baseline = json.loads(BASELINE.read_text(encoding="utf-8"))
    excluded_repos = {item["repo"].lower() for item in baseline["prs"]}

    # A committed manifest is a freeze point. Never silently replace it on reruns.
    if OUTPUT.exists():
        frozen = json.loads(OUTPUT.read_text(encoding="utf-8"))
        frozen_prs = frozen.get("prs", [])
        frozen_repos = {str(item.get("repo", "")).lower() for item in frozen_prs}
        overlap = frozen_repos & excluded_repos
        if len(frozen_prs) != 100 or len(frozen_repos) != 100 or overlap:
            raise RuntimeError(
                "Existing frozen manifest is invalid; refusing to overwrite it. "
                f"PRs={len(frozen_prs)}, unique repositories={len(frozen_repos)}, "
                f"baseline overlap={len(overlap)}."
            )
        print(
            "An independently validated 100-PR manifest already exists; "
            "leaving its frozen contents and timestamp unchanged."
        )
        return 0
    if len(excluded_repos) != 100:
        raise RuntimeError("Baseline sample is not 100 distinct repositories.")

    candidates_by_month: dict[str, list[dict[str, object]]] = {}
    seen_prs: set[tuple[str, int]] = set()
    for month, start, end in month_ranges():
        found = []
        for term in ("test", "tests"):
            query = f"is:merged merged:{start}..{end} {term}"
            params = urllib.parse.urlencode({
                "q": query, "per_page": 100, "sort": "updated", "order": "desc"
            })
            result = api_json(f"{API}/search/issues?{params}", token)
            print(f"{month} / {term}: {len(result.get('items', []))} search results")
            for item in result.get("items", []):
                if "pull_request" not in item:
                    continue
                repo_url = item.get("repository_url", "")
                repo_name = "/".join(repo_url.rstrip("/").split("/")[-2:]) if repo_url else ""
                if not repo_name:
                    html_url = item.get("html_url", "")
                    parts = html_url.rstrip("/").split("/")
                    if len(parts) >= 5 and parts[-2] == "pull":
                        repo_name = "/".join(parts[-4:-2])
                merged_at = item.get("merged_at") or item.get("closed_at")
                if not repo_name or not merged_at:
                    continue
                number = int(item["number"])
                key = (repo_name.lower(), number)
                if not repo_name or repo_name.lower() in excluded_repos or key in seen_prs:
                    continue
                seen_prs.add(key)
                found.append({
                    "repo": repo_name,
                    "number": number,
                    "url": item["html_url"],
                    "title": item["title"],
                    "merged_at": merged_at,
                })
            time.sleep(2.5)
        found.sort(key=lambda item: (str(item["merged_at"]), str(item["repo"]).lower(), int(item["number"])))
        candidates_by_month[month] = found
        print(f"{month}: {len(found)} unique candidate PRs after baseline exclusion")

    selected: list[dict[str, object]] = []
    selected_repos: set[str] = set()
    checked_prs: set[tuple[str, int]] = set()
    attempts_by_repo: dict[str, int] = {}

    def inspect_candidate(item: dict[str, object]) -> bool:
        repo_name = str(item["repo"])
        number = int(item["number"])
        key = (repo_name.lower(), number)
        repo_key = repo_name.lower()
        if repo_key in selected_repos or key in checked_prs or attempts_by_repo.get(repo_key, 0) >= 3:
            return False
        checked_prs.add(key)
        attempts_by_repo[repo_key] = attempts_by_repo.get(repo_key, 0) + 1
        files_url = f"{API}/repos/{repo_name}/pulls/{number}/files?per_page=100"
        try:
            files = api_json(files_url, token)
        except RuntimeError as exc:
            print(f"Skipping unavailable PR {repo_name}#{number}: {exc}")
            return False
        paths = [entry["filename"] for entry in files if "filename" in entry]
        matches = [path for path in paths if test_related_path(path)]
        time.sleep(1.5)
        if not matches:
            return False
        selected.append({**item, "test_paths": matches})
        print(f"Selected {len(selected)}/100: {repo_name}#{number}")
        selected_repos.add(repo_name.lower())
        return True

    # Keep the sample spread across months; allow deterministic backfill below.
    for month, _, _ in month_ranges():
        month_count = 0
        for candidate in candidates_by_month[month]:
            if month_count >= 8 or len(selected) >= 100:
                break
            if inspect_candidate(candidate):
                month_count += 1

    if len(selected) < 100:
        remaining = [
            item for items in candidates_by_month.values() for item in items
            if (str(item["repo"]).lower(), int(item["number"])) not in checked_prs
        ]
        remaining.sort(key=lambda item: (str(item["merged_at"]), str(item["repo"]).lower(), int(item["number"])))
        for candidate in remaining:
            if len(selected) >= 100:
                break
            inspect_candidate(candidate)

    if len(selected) != 100 or len(selected_repos) != 100:
        raise RuntimeError(
            f"Could only freeze {len(selected)} eligible PRs from {len(selected_repos)} new repositories; "
            "refusing to run a smaller or overlapping sample."
        )

    selected.sort(key=lambda item: (str(item["merged_at"]), str(item["repo"]).lower()))
    manifest = {
        "sample_id": "stage6-independent-100-prs",
        "selection": {
            "frozen_at": datetime.now(timezone.utc).isoformat(),
            "date_range": "2026-01-01 through 2026-12-25",
            "source": "GitHub merged pull-request search API; monthly windows; query terms test/tests",
            "eligibility": "at least one changed recognized test source file or test/CI configuration path; Markdown documentation is excluded",
            "independence": "all 100 repositories are excluded from evaluation/v0.2.0-pr-sample.json",
            "sampling": "deterministic monthly quota of up to 8 PRs, then chronological backfill; one PR per repository",
            "scan_status": "not scanned at selection time; frozen manifest is committed before evaluation",
        },
        "prs": selected,
    }
    OUTPUT.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Frozen {len(selected)} PRs from {len(selected_repos)} repositories.")
    for item in selected:
        print(f"{item['repo']}#{item['number']} {item['url']} — {len(item['test_paths'])} test-related paths")
    print(f"Manifest: {OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
