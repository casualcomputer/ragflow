"""Regenerate the source-backed management action reference."""
from pathlib import Path

from ragflow_core.operations import OPERATIONS, groups

lines = ["# Management actions", "", "Routes target `/api/v1` on the configured backend. Complex fields accept JSON.",
         "These are source-checked contracts, not proof that every server edition enables every action.", ""]
for group in groups():
    lines.extend(["## " + group, "", "| Action | Method and path | Body fields |", "| --- | --- | --- |"])
    for operation in OPERATIONS.values():
        if operation.group == group:
            fields = ", ".join(operation.body or {}) or ("multipart file" if operation.upload else "—")
            lines.append(f"| {operation.title} | `{operation.method} {operation.path}` | {fields} |")
    lines.append("")
Path(__file__).resolve().parents[1].joinpath("docs/API_ACTIONS.md").write_text("\n".join(lines))
print(f"Documented {len(OPERATIONS)} actions")
