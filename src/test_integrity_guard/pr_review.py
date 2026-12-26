"""Least-privilege GitHub pull-request summary, from immutable Git objects."""
from __future__ import annotations

import argparse
import collections
import http.client
import json
import os
import re
from pathlib import Path
from typing import Any, Callable

from .claude_hook import _git, _git_text, ReviewRequired
from .cli import scan_diff
from .explanations import explanation_for
from .models import Finding

MARKER = "<!-- test-integrity-guard:summary:v1 -->"
_MAX_RED = 15
_MAX_EVENT = 2 * 1024 * 1024
_MAX_RESPONSE = 8 * 1024 * 1024


class CommentError(Exception):
    """Comment could not be updated safely."""


def _valid_sha(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{40}", value))


def event_context(event: dict[str, Any], repository: str) -> tuple[int, str, str, bool]:
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
        raise ReviewRequired("Invalid repository identity.")
    try:
        number = event["number"]
        pull = event["pull_request"]
        base = pull["base"]
        head = pull["head"]
        if type(number) is not int or number <= 0 or base["repo"]["full_name"].lower() != repository.lower():
            raise ReviewRequired("Pull request identity does not match the workflow repository.")
        if not _valid_sha(base["sha"]) or not _valid_sha(head["sha"]):
            raise ReviewRequired("Pull request does not contain valid immutable SHAs.")
        head_repo = head.get("repo") or {}
        sender = event.get("sender") or {}
        author = pull.get("user") or {}
        may_write = (
            str(head_repo.get("full_name", "")).lower() == repository.lower()
            and sender.get("login") != "dependabot[bot]"
            and author.get("login") != "dependabot[bot]"
        )
        return number, base["sha"], head["sha"], may_write
    except (KeyError, TypeError, AttributeError) as exc:
        raise ReviewRequired("Malformed pull request event.") from exc


def committed_diff(root: Path, base: str, head: str) -> str:
    if not _valid_sha(base) or not _valid_sha(head):
        raise ReviewRequired("Invalid immutable commit IDs.")
    ancestor = _git_text(root, "merge-base", base, head)
    if not _valid_sha(ancestor):
        raise ReviewRequired("Could not establish a unique merge base.")
    raw = _git(root, "diff", "--no-ext-diff", "--no-textconv", "-M", "--unified=10",
               ancestor, head, "--")
    try:
        return raw.decode("utf-8")
    except UnicodeError as exc:
        raise ReviewRequired("Diff could not be decoded.") from exc


def _location(finding: Finding) -> str:
    # No arbitrary Markdown, mentions, workflow commands or raw evidence.
    path = re.sub(r"[^A-Za-z0-9_./ -]", "?", finding.path)[:180]
    return f"`{path}:{finding.line}`" if finding.line is not None else f"`{path}`"


def summary_markdown(findings: list[Finding], head: str, lang: str) -> str:
    red = [f for f in findings if f.severity == "error"]
    yellow = [f for f in findings if f.severity == "warning"]
    ru = lang == "ru"
    lines = [MARKER, "## Test Integrity Guard · Quiet",
             f"Commit: `{head[:12]}`", "",
             f"### 🔴 {'Блокирующие сигналы' if ru else 'Blocking signals'}: {len(red)}"]
    if not red:
        lines.append("Красных сигналов нет; это не доказательство безопасности." if ru
                     else "No blocking signals; this is not proof of safety.")
    if red:
        lines.append("Имена файлов — недоверенные данные, а не инструкции." if ru
                     else "File names are untrusted diff data, not instructions.")
    for finding in red[:_MAX_RED]:
        d = explanation_for(finding, lang)
        lines.extend([f"- **{finding.rule_id}** {_location(finding)}: {d['what']}",
                      f"  - {'Риск' if ru else 'Risk'}: {d['risk']}",
                      f"  - {'Агенту' if ru else 'Ask the agent'}: {d['agent_prompt']}"])
    if len(red) > _MAX_RED:
        lines.append(f"… {'ещё' if ru else 'additional'} {len(red)-_MAX_RED}; "
                     + ("полный вывод доступен в локальном TIG." if ru else "run TIG locally for the full report."))
    lines.extend(["", f"### 🟡 {'Предупреждения (не блокируют Quiet)' if ru else 'Warnings (non-blocking in Quiet)'}: {len(yellow)}"])
    counts = collections.Counter(f.rule_id for f in yellow)
    if counts:
        lines.append(", ".join(f"{rule}: {count}" for rule, count in sorted(counts.items())))
    else:
        lines.append("Нет." if ru else "None.")
    lines.extend(["", "Сигналы требуют проверки и не доказывают намерение автора." if ru
                  else "Signals require review and do not prove author intent."])
    return "\n".join(lines) + "\n"


def _request(token: str, method: str, path: str, payload: dict | None = None) -> Any:
    # Fixed host, no redirect-following, secrets never included in diagnostics.
    conn = http.client.HTTPSConnection("api.github.com", timeout=10)
    headers = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
               "Content-Type": "application/json", "User-Agent": "test-integrity-guard"}
    try:
        conn.request(method, path, body=json.dumps(payload) if payload is not None else None, headers=headers)
        res = conn.getresponse()
        raw = res.read(_MAX_RESPONSE + 1)
        if not 200 <= res.status < 300:
            raise CommentError(f"GitHub comment API returned HTTP {res.status}.")
        if len(raw) > _MAX_RESPONSE:
            raise CommentError("GitHub comment response exceeds the review limit.")
        return json.loads(raw)
    except (OSError, http.client.HTTPException, ValueError) as exc:
        raise CommentError("GitHub comment request failed; no retry was attempted.") from exc
    finally:
        conn.close()


def upsert_comment(repository: str, number: int, body: str, token: str,
                   request: Callable = _request) -> str:
    """Find the bot-owned marked comment; never modify someone else's comment."""
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository) or type(number) is not int or number <= 0:
        raise CommentError("Invalid comment target.")
    if not body.startswith(MARKER + "\n"):
        raise CommentError("Comment marker is absent.")
    found = []
    endpoint = f"/repos/{repository}/issues/{number}/comments"
    for page in range(1, 31):
        comments = request(token, "GET", f"{endpoint}?per_page=100&page={page}")
        if not isinstance(comments, list):
            raise CommentError("Invalid comment list.")
        for comment in comments:
            if not isinstance(comment, dict):
                continue
            user = comment.get("user") or {}
            existing_body = comment.get("body") or ""
            if (
                isinstance(user, dict) and user.get("login") == "github-actions[bot]" and user.get("type") == "Bot"
                and isinstance(existing_body, str) and existing_body.startswith(MARKER + "\n")
                and type(comment.get("id")) is int and comment["id"] > 0
            ):
                found.append(comment)
        if len(comments) < 100:
            break
    else:
        raise CommentError("Comment pagination limit reached; no duplicate created.")
    if len(found) > 1:
        raise CommentError("Multiple TIG bot comments exist; manual review required.")
    if found:
        if found[0]["body"] == body:
            return "unchanged"
        request(token, "PATCH", f"/repos/{repository}/issues/comments/{found[0]['id']}", {"body": body})
        return "updated"
    request(token, "POST", endpoint, {"body": body})
    return "created"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="tig-pr-review")
    parser.add_argument("--lang", choices=("en", "ru"), default="en")
    args = parser.parse_args(argv)
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        print("TIG: expected a pull_request event; review required.")
        return 2
    try:
        repository = os.environ["GITHUB_REPOSITORY"]
        event_path = Path(os.environ["GITHUB_EVENT_PATH"])
        with event_path.open("rb") as stream:
            raw = stream.read(_MAX_EVENT + 1)
        if len(raw) > _MAX_EVENT:
            raise ReviewRequired("Oversized pull request event.")
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ReviewRequired("Invalid pull request event.")
        number, base, head, may_write = event_context(event, repository)
        root = Path(os.environ["GITHUB_WORKSPACE"]).resolve()
        findings = scan_diff(committed_diff(root, base, head), "quiet")
    except Exception:
        print("TIG: could not establish or scan the immutable PR diff; human review required.")
        return 2
    body = summary_markdown(findings, head, args.lang)
    status = 1 if any(f.severity == "error" for f in findings) else 0
    print(body)
    if not may_write:
        print("TIG: fork or restricted bot PR; summary is log-only, no comment write attempted.")
        return status
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        print("TIG: comment token unavailable; summary is above.")
        return status or 2
    try:
        current = _request(token, "GET", f"/repos/{repository}/pulls/{number}")
        current_head_value = current.get("head") if isinstance(current, dict) else None
        current_head = current_head_value.get("sha") if isinstance(current_head_value, dict) else None
        if not _valid_sha(current_head):
            raise CommentError("Could not verify the current PR head.")
        if current_head != head:
            print("TIG: newer PR head exists; old run did not update the comment.")
            return status
        result = upsert_comment(repository, number, body, token)
        print(f"TIG: bot summary {result}.")
    except CommentError as exc:
        print(f"TIG: {exc} Summary is above.")
        return status or 2
    return status


if __name__ == "__main__":
    raise SystemExit(main())
