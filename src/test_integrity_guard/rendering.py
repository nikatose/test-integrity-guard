"""Human and GitHub annotation rendering; JSON remains the CLI contract."""

from __future__ import annotations

from typing import TextIO

from .assertion_changes import ASSERTION_CHANGED
from .explanations import explanation_lines, explanation_for
from .models import Finding


def _group_findings(findings: list[Finding]) -> list[tuple[Finding, int]]:
    """Group repeated same-rule signals in one file without losing JSON detail."""
    grouped: dict[tuple[str, str, str, str], tuple[Finding, int]] = {}
    for finding in findings:
        key = (finding.path, finding.rule_id, finding.severity, finding.message)
        if key in grouped:
            first, count = grouped[key]
            grouped[key] = (first, count + 1)
        else:
            grouped[key] = (finding, 1)
    return list(grouped.values())


def _render_text(findings: list[Finding], stream: TextIO, explain: bool = False, lang: str = "en") -> None:
    if not findings:
        print("Подозрительных изменений не найдено." if lang == "ru" else "No test-integrity issues detected.", file=stream)
        return

    groups = [(finding, 1) for finding in findings] if explain else _group_findings(findings)
    for finding, count in groups:
        location = f"{finding.path}:{finding.line}" if finding.line else finding.path
        count_label = f" ({count} occurrences)" if count > 1 else ""
        if lang == "ru":
            level = "ОШИБКА" if finding.severity == "error" else "ПРЕДУПРЕЖДЕНИЕ"
            count_label = f" (находок: {count})" if count > 1 else ""
            print(f"{level} {finding.rule_id} {location}: {explanation_for(finding, lang)['what']}{count_label}", file=stream)
        else:
            print(
                f"{finding.severity.upper()} {finding.rule_id} {location}: "
                f"{finding.message}{count_label}",
                file=stream,
            )
        if count > 1 and finding.message == ASSERTION_CHANGED and not explain:
            continue
        evidence = finding.evidence if count == 1 else (f"Находок: {count}; пример: {finding.evidence}" if lang == "ru" else f"{count} occurrences; example: {finding.evidence}")
        print(f"  {evidence}", file=stream)
        if explain:
            for line in explanation_lines(finding, lang):
                print(f"  {line}", file=stream)


def _escape(value: str, *, attribute: bool = False) -> str:
    """Escape text for a GitHub workflow command."""
    value = value.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
    return value.replace(":", "%3A").replace(",", "%2C") if attribute else value


def _render_github(findings: list[Finding], stream: TextIO, explain: bool = False, lang: str = "en") -> None:
    groups = [(finding, 1) for finding in findings] if explain else _group_findings(findings)
    for finding, count in groups:
        location = f"file={_escape(finding.path, attribute=True)}"
        if finding.line:
            location += f",line={finding.line}"
        message = finding.message
        if count > 1:
            message += f" ({count} occurrences)"
        detail = message + " " + finding.evidence
        if explain:
            detail += "\n" + "\n".join(explanation_lines(finding, lang))
        print(
            f"::{finding.severity} {location},title={finding.rule_id}::"
            f"{_escape(detail)}",
            file=stream,
        )
    print(f"{len(groups)} grouped finding(s) "
          f"({len(findings)} total occurrences).", file=stream)
