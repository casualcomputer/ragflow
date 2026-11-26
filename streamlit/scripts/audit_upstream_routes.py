"""Refresh/check the action route snapshot from a local pinned RAGFlow checkout.

Usage: python scripts/audit_upstream_routes.py /path/to/ragflow
This reads router source; it does not execute upstream code or contact a server.
"""
import json
from pathlib import Path
import re
import sys


def routes(source, initial=None):
    scopes = [dict(initial or {}, engine="")]
    result = []
    def resolve(name):
        for scope in reversed(scopes):
            if name in scope:
                return scope[name]
        return None
    for line in source.splitlines():
        code = line.strip()
        if code.startswith("//"):
            continue
        group = re.search(r'(\w+)\s*:=\s*(\w+)\.Group\("([^"]*)"', code)
        if group:
            prefix = resolve(group[2])
            if prefix is not None:
                scopes[-1][group[1]] = prefix + group[3]
        alias = re.fullmatch(r"(\w+)\s*:=\s*(\w+)", code)
        if alias and resolve(alias[2]) is not None:
            scopes[-1][alias[1]] = resolve(alias[2])
        route = re.search(r'(\w+)\.(GET|POST|PUT|PATCH|DELETE|HEAD)\("([^"]*)"', code)
        if route:
            prefix = resolve(route[1])
            if prefix is not None:
                path = prefix + route[3]
                if path.startswith("/api/v1"):
                    path = path[len("/api/v1"):]
                result.append({"method": route[2], "path": path})
        no_strings = re.sub(r'"(?:\\.|[^"\\])*"', '""', code.split('//')[0])
        for char in no_strings:
            if char == "{":
                scopes.append({})
            elif char == "}" and len(scopes) > 1:
                scopes.pop()
    return result


def shape(path):
    path = re.sub(r'[:*][A-Za-z_]\w*', '{}', path)
    return re.sub(r'\{\w+\}', '{}', path)


if __name__ == "__main__":
    upstream = Path(sys.argv[1])
    snapshot = routes((upstream / "internal/router/router.go").read_text())
    snapshot += routes((upstream / "internal/router/agent_routes.go").read_text(), {"g": "/agents"})
    snapshot += [{"method": "POST", "path": "/tasks/:session_id/cancel"}]
    snapshot += routes((upstream / "internal/admin/router.go").read_text())
    snapshot = sorted({(row["method"], row["path"]) for row in snapshot})
    target = Path(__file__).resolve().parents[1] / "tests/fixtures/upstream_routes.json"
    target.write_text(json.dumps([{"method": method, "path": path} for method, path in snapshot], indent=2) + "\n")
    print(f"Recorded {len(snapshot)} upstream routes in {target}")
