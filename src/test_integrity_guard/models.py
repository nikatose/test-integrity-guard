"""Small immutable data models used by the diff analyzer."""

from dataclasses import asdict, dataclass
from typing import Literal


@dataclass(frozen=True)
class DiffLine:
    """A changed or unchanged source line inside a unified diff hunk."""

    path: str
    kind: Literal["add", "delete", "context"]
    content: str
    old_line: int | None = None
    new_line: int | None = None
    hunk_id: int | None = None
    old_path: str | None = None


@dataclass(frozen=True)
class Finding:
    """A concrete, explainable signal found in a diff."""

    rule_id: str
    severity: Literal["warning", "error"]
    path: str
    line: int | None
    message: str
    evidence: str

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-serializable representation."""
        return asdict(self)
