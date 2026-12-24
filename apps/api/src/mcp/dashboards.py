"""AI apps build NousViz dashboards for the person they act for.

What an AI may do:

* list and read dashboards the person may open (dashboards.read);
* create a dashboard, owned by the person, when the grant has the
  ``dashboards`` scope and the person's role may write dashboards;
* change a dashboard it made: one carrying the AI mark in its layout and
  owned by the person. A dashboard a person made, or saved in the builder
  since (the builder saves its own layout, which drops the mark), is never
  changed. Nothing is ever deleted.

Every widget's SQL runs once, as the AI (``data.run_sql``), before it is
saved: a dashboard can only use data this AI may read, and a broken query
comes back to the AI to fix instead of being saved. People who open the
dashboard later see what they may see themselves (/api/query).

Widgets use the saved dashboard format the viewer and builder read:
``{type, config: {label/title, custom_sql, x, y, format, connection_id,
db_engine}, position: {row, col, width}}`` on a 4-column grid.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import Request

from . import data
from .data import ToolError

DATA_TYPES = ("kpi", "line_chart", "bar_chart", "stacked_bar_chart", "table")
LAYOUT_TYPES = ("heading", "text")
WIDGET_TYPES = DATA_TYPES + LAYOUT_TYPES
CHARTS = ("line_chart", "bar_chart", "stacked_bar_chart")
WIDTHS = {"small": 1, "half": 2, "wide": 3, "full": 4}
DEFAULT_WIDTH = {"kpi": "small", "line_chart": "half", "bar_chart": "half", "stacked_bar_chart": "half",
                 "table": "full", "heading": "full", "text": "full"}
KPI_FORMATS = ("number", "currency", "percent")
MAX_WIDGETS = 24
MAX_TEXT = 2000
GRID = 4
AI_MARK = "ai"          # layout key on dashboards an AI made


# ── Permissions ──────────────────────────────────────────────────────────

def _principal(request: Request):
    return request.state.ai_principal


def require_write(request: Request) -> None:
    from ..ai.tokens import scope_permissions
    from ..rbac.permissions import role_has_permission
    principal = _principal(request)
    if "dashboards.write" not in scope_permissions(principal.scopes):
        raise ToolError("This app was connected before it could create dashboards. Disconnect it in "
                        "NousViz (Settings → AI integrations) and connect it again to allow that.")
    if not role_has_permission(principal.user.get("role") or "", "dashboards.write"):
        raise ToolError("This person's NousViz role can't create or edit dashboards.")


def _can_open(user: dict, dashboard_id: str, created_by: Optional[str]) -> bool:
    from ..rbac.resource_acls import check_resource_access
    if created_by and str(created_by) == str(user.get("id")):
        return True
    try:
        return bool(check_resource_access(user, "dashboards.read", "dashboard", str(dashboard_id)))
    except Exception:  # noqa: BLE001 — fail closed
        return False


def dashboard_url(slug: str) -> str:
    from ..ai.oauth import base_url
    return f"{base_url()}/dashboards/{slug}"


# ── Reading ──────────────────────────────────────────────────────────────

def _rows(sql: str, params: tuple) -> list[tuple]:
    from ..db import get_pg_conn
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(sql, params)
        return cur.fetchall()


def _layout(value: Any) -> dict:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return {}
    return value if isinstance(value, dict) else {}


def list_dashboards(request: Request, args: dict) -> dict:
    user = _principal(request).user
    rows = _rows("SELECT id::text, name, slug, description, jsonb_array_length(widgets), layout, "
                 "created_by::text, updated_at FROM user_dashboards ORDER BY updated_at DESC LIMIT 500", ())
    out = []
    for did, name, slug, desc, n, layout, owner, updated in rows:
        if not _can_open(user, did, owner):
            continue
        item: dict[str, Any] = {"slug": slug, "name": name, "widgets": n, "url": dashboard_url(slug)}
        if desc:
            item["description"] = desc[:200]
        mark = _layout(layout).get(AI_MARK)
        if isinstance(mark, dict):
            item["made_by"] = mark.get("app")
            item["ai_can_edit"] = str(owner) == str(user.get("id"))
        if updated:
            item["updated"] = updated.date().isoformat()
        out.append(item)
    return {"dashboards": out[:200]}


def _load(user: dict, slug: str) -> dict:
    rows = _rows("SELECT id::text, name, slug, description, widgets, layout, created_by::text "
                 "FROM user_dashboards WHERE slug = %s", (str(slug or ""),))
    if not rows or not _can_open(user, rows[0][0], rows[0][6]):
        raise ToolError(f"No dashboard {slug!r} that this person may open. nousviz_list_dashboards lists them.")
    did, name, slug, desc, widgets, layout, owner = rows[0]
    if isinstance(widgets, str):
        widgets = json.loads(widgets)
    return {"id": did, "name": name, "slug": slug, "description": desc, "widgets": widgets or [],
            "layout": _layout(layout), "owner": owner}


def _source_label(config: dict) -> str:
    return str(config.get("connection_id") or data.NOUSVIZ_SOURCE)


def get_dashboard(request: Request, args: dict) -> dict:
    scope = data.scope_for(request)
    d = _load(scope.user, args.get("slug"))
    widgets = []
    for w in d["widgets"]:
        if not isinstance(w, dict):
            continue
        c = w.get("config") or {}
        item: dict[str, Any] = {"type": w.get("type")}
        title = c.get("title") or c.get("label") or c.get("text")
        if title:
            item["title"] = str(title)[:200]
        if c.get("custom_sql"):
            item["sql"] = str(c["custom_sql"])[:4000]
            item["source"] = _source_label(c)
        for key in ("x", "y", "format"):
            if c.get(key):
                item[key] = c[key]
        if isinstance(w.get("position"), dict):
            item["width"] = next((k for k, v in WIDTHS.items() if v == w["position"].get("width")), None)
        widgets.append(item)
    mark = d["layout"].get(AI_MARK)
    out: dict[str, Any] = {"slug": d["slug"], "name": d["name"], "url": dashboard_url(d["slug"]), "widgets": widgets}
    if d["description"]:
        out["description"] = d["description"]
    if isinstance(mark, dict):
        out["made_by"] = mark.get("app")
    out["ai_can_edit"] = isinstance(mark, dict) and str(d["owner"]) == str(scope.user.get("id"))
    return out


# ── Building widgets ─────────────────────────────────────────────────────

def _text(value: Any, what: str, limit: int = 120, required: bool = True) -> Optional[str]:
    if value is None or (isinstance(value, str) and not value.strip()):
        if required:
            raise ToolError(f"{what} is required.")
        return None
    if not isinstance(value, str):
        raise ToolError(f"{what} must be text.")
    value = value.strip()
    if len(value) > limit:
        raise ToolError(f"{what} is longer than {limit} characters.")
    return value


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def build_widget(scope: data.Scope, raw: Any, index: int) -> tuple[dict, str]:
    """(saved widget without position, width name) or ToolError naming the widget."""
    where = f"Widget {index + 1}"
    if not isinstance(raw, dict):
        raise ToolError(f"{where} must be an object.")
    typ = raw.get("type")
    if typ not in WIDGET_TYPES:
        raise ToolError(f"{where}: type must be one of {', '.join(WIDGET_TYPES)}.")
    width = raw.get("width") or DEFAULT_WIDTH[typ]
    if width not in WIDTHS:
        raise ToolError(f"{where}: width must be one of {', '.join(WIDTHS)}.")

    if typ in LAYOUT_TYPES:
        text = _text(raw.get("text"), f"{where}: text", MAX_TEXT)
        config: dict[str, Any] = {"text": text}
        if typ == "heading":
            level = raw.get("level") or "h2"
            if level not in ("h1", "h2", "h3"):
                raise ToolError(f"{where}: level must be h1, h2 or h3.")
            config["level"] = level
        return {"type": typ, "config": config}, width

    title = _text(raw.get("title"), f"{where}: title")
    sql = _text(raw.get("sql"), f"{where}: sql", 20_000)
    source = data.resolve_source(scope, raw.get("source"))
    try:
        result = data.run_sql(scope, source, sql, max_rows=5)
    except ToolError as e:
        raise ToolError(f"{where} ({title}): its SQL failed: {e}") from None
    columns = result.columns
    first = dict(zip(columns, result.rows[0])) if result.rows else {}
    config = {"label": title, "title": title, "custom_sql": sql}
    if not source.is_nousviz:
        config["connection_id"] = source.connection_id
        config["db_engine"] = source.engine

    if typ == "kpi":
        if "value" not in columns:
            raise ToolError(f"{where} ({title}): a KPI's SQL must return one row with a column named "
                            "value, e.g. SELECT count(*) AS value FROM …")
        fmt = raw.get("format") or "number"
        if fmt not in KPI_FORMATS:
            raise ToolError(f"{where}: format must be one of {', '.join(KPI_FORMATS)}.")
        config["format"] = fmt
    elif typ in CHARTS:
        x = raw.get("x") or (columns[0] if columns else None)
        if x not in columns:
            raise ToolError(f"{where} ({title}): x {x!r} isn't a column of its SQL ({', '.join(columns)}).")
        y = raw.get("y")
        if isinstance(y, str):
            y = [y]
        if not y:
            y = [c for c in columns if c != x and _is_number(first.get(c))]
        missing = [c for c in y if c not in columns]
        if missing or not y:
            raise ToolError(f"{where} ({title}): y needs number columns of its SQL; "
                            + (f"{', '.join(missing)} aren't columns." if missing else "none found."))
        config["x"], config["y"] = x, list(y)
    return {"type": typ, "config": config}, width


def lay_out(widgets: list[tuple[dict, str]], start_row: int = 0) -> list[dict]:
    """Place widgets left to right on the 4-column grid, in order. A heading
    starts a new row; a widget that doesn't fit goes to the next row."""
    out, row, col = [], start_row, 0
    for widget, width_name in widgets:
        width = WIDTHS[width_name]
        if col and (col + width > GRID or widget["type"] == "heading"):
            row, col = row + 1, 0
        out.append({**widget, "position": {"row": row, "col": col, "width": width}})
        col += width
        if widget["type"] == "heading" or col >= GRID:
            row, col = row + 1, 0
    return out


def _widgets(scope: data.Scope, raw: Any, *, existing: int = 0) -> list[tuple[dict, str]]:
    if not isinstance(raw, list) or not raw:
        raise ToolError("widgets must be a non-empty list.")
    if existing + len(raw) > MAX_WIDGETS:
        raise ToolError(f"A dashboard holds at most {MAX_WIDGETS} widgets.")
    return [build_widget(scope, w, i) for i, w in enumerate(raw)]


def _next_row(widgets: list) -> int:
    rows = [w["position"]["row"] for w in widgets if isinstance(w, dict) and isinstance(w.get("position"), dict)
            and isinstance(w["position"].get("row"), int)]
    return max(rows) + 1 if rows else 0


# ── Writing ──────────────────────────────────────────────────────────────

def _mark(request: Request) -> dict:
    p = _principal(request)
    return {"app": p.client_name or "AI app", "grant": p.grant_id,
            "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _sources(widgets: list) -> list[str]:
    """Plugins whose tables the widgets' SQL names, as the builder records them."""
    from ..catalog import _build_plugin_ownership_map
    ownership = _build_plugin_ownership_map()
    found: set[str] = set()
    for w in widgets:
        c = w.get("config") if isinstance(w, dict) else None
        if not isinstance(c, dict) or c.get("connection_id") or not c.get("custom_sql"):
            continue
        sql = str(c["custom_sql"]).lower()
        found |= {plugin for table, plugin in ownership.items() if table.lower() in sql}
    return sorted(found)


def create_dashboard(request: Request, args: dict) -> dict:
    require_write(request)
    scope = data.scope_for(request)
    name = _text(args.get("name"), "name")
    description = _text(args.get("description"), "description", 500, required=False)
    widgets = lay_out(_widgets(scope, args.get("widgets")))
    from ..db import get_pg_conn
    from ..routes.dashboards import _slugify, _unique_slug
    with get_pg_conn() as conn:
        cur = conn.cursor()
        slug = _unique_slug(cur, _slugify(name) or "dashboard")
        cur.execute(
            "INSERT INTO user_dashboards (name, slug, description, widgets, layout, sources, created_by) "
            "VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s)",
            (name, slug, description, json.dumps(widgets), json.dumps({AI_MARK: _mark(request)}),
             json.dumps(_sources(widgets)), scope.user.get("id")))
    return {"slug": slug, "name": name, "url": dashboard_url(slug), "widgets": len(widgets),
            "note": "Created and owned by this person. Give them the url to open it."}


def update_dashboard(request: Request, args: dict) -> dict:
    require_write(request)
    scope = data.scope_for(request)
    d = _load(scope.user, args.get("slug"))
    mark = d["layout"].get(AI_MARK)
    if not isinstance(mark, dict) or str(d["owner"]) != str(scope.user.get("id")):
        raise ToolError("AI apps may change only dashboards they made for this person, and only until "
                        "someone saves it in the dashboard builder. Create a new dashboard instead.")
    name = _text(args.get("name"), "name", required=False) or d["name"]
    description = d["description"]
    if "description" in args:
        description = _text(args.get("description"), "description", 500, required=False)
    widgets = d["widgets"]
    if args.get("widgets") is not None and args.get("add_widgets") is not None:
        raise ToolError("Give widgets (to replace all of them) or add_widgets (to add some), not both.")
    if args.get("widgets") is not None:
        widgets = lay_out(_widgets(scope, args["widgets"]))
    elif args.get("add_widgets") is not None:
        widgets = widgets + lay_out(_widgets(scope, args["add_widgets"], existing=len(widgets)),
                                    start_row=_next_row(widgets))
    layout = {**d["layout"], AI_MARK: {**mark, **_mark(request)}}
    from ..db import get_pg_conn
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "UPDATE user_dashboards SET name = %s, description = %s, widgets = %s::jsonb, layout = %s::jsonb, "
            "sources = %s::jsonb, updated_at = now() WHERE id::text = %s",
            (name, description, json.dumps(widgets), json.dumps(layout),
             json.dumps(_sources(widgets)),
             d["id"]))
    return {"slug": d["slug"], "name": name, "url": dashboard_url(d["slug"]), "widgets": len(widgets)}
