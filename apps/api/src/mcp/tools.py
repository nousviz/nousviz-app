"""MCP tools. Each tool is a function of (request, arguments) -> result
dict, registered with its JSON Schema. Tools read access through
``data_access(request)`` (AI-narrowed) — never from the token directly — so
the same checks as the rest of NousViz apply.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from fastapi import Request


@dataclass(frozen=True)
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict
    handler: Callable[[Request, dict], dict]
    read_only: bool = True

    def describe(self) -> dict:
        return {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": {"readOnlyHint": self.read_only, "openWorldHint": False},
        }


def _whoami(request: Request, _args: dict) -> dict:
    from ..ai.policy import ai_connections_for_user, installed_manifest
    from ..rbac.plugin_visibility import data_access

    principal = request.state.ai_principal
    access = data_access(request)
    plugins = []
    for slug in sorted(access.allowed_plugins or ()):
        manifest = installed_manifest(slug) or {}
        plugins.append({"id": slug, "name": manifest.get("display_name") or slug})
    connections = ai_connections_for_user(principal.user)
    out: dict[str, Any] = {
        "user": {"name": principal.user.get("name"), "email": principal.user.get("email"),
                 "role": principal.user.get("role")},
        "connected_as": principal.client_name,
        "scopes": sorted(principal.scopes),
        "plugins": plugins,
        "connections": connections,
    }
    if not plugins and not connections:
        out["note"] = ("No plugins or connections are picked for this person's AI yet. A superadmin "
                       "picks them in NousViz under System → Users, with the AI button on this person's row.")
    return out


TOOLS: dict[str, Tool] = {
    t.name: t for t in [
        Tool(
            name="nousviz_whoami",
            title="Who am I in NousViz",
            description=("Shows which NousViz user this connection acts for, and which plugins and "
                         "database connections it may read. Call it first to see what data is available."),
            input_schema={"type": "object", "properties": {}, "additionalProperties": False},
            handler=_whoami,
        ),
    ]
}
