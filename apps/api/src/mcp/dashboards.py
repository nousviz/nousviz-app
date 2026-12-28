"""AI apps build NousViz dashboards for the person they act for.

What an AI may do:

* list and read dashboards the person may open (dashboards.read);
* create a dashboard, owned by the person, when the grant has the
  ``dashboards`` scope and the person's role may write dashboards;
* rename a dashboard, add widgets to it or change its widgets, when the
  person may edit that dashboard in NousViz (dashboards.write on it, the
  rules the builder's save applies);
* remove widgets, replace all of them, or delete a dashboard: superadmins
  only. Through AI apps nobody else deletes anything; the web app's own
  rules are unchanged.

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
import time
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import Request

from . import data
from .data import ToolError
from .. import date_filter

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
# The dashboard drawn in the chat (apps with MCP Apps): rows per widget, and
# about how much data in all. Widgets past the budget show "open it in
# NousViz" instead. None of it goes into the AI's context.
PREVIEW_ROWS = 200
PREVIEW_CHARS = 300_000
# Widgets' SQL is checked one after another before a save. Past this many
# seconds in all, nothing is saved: one call can't hold a worker for
# minutes (24 widgets × the 30-second query timeout).
CHECK_BUDGET_S = 120
LIST_LIMIT = 200          # dashboards per list, most recently changed first


def _per_day() -> int:
    import os
    try:
        return max(1, int(os.environ.get("NOUSVIZ_MCP_DASHBOARDS_PER_DAY", "50")))
    except ValueError:
        return 50


# New dashboards one person's AI apps may create a day: a looping or misled
# agent can't fill everyone's Dashboards list.
DASHBOARDS_PER_DAY = _per_day()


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


def _can_open(user: dict, slug: str, created_by: Optional[str]) -> bool:
    """The rules GET /api/dashboards/{slug} applies. Dashboard grants are
    keyed by slug."""
    from ..rbac.resource_acls import check_resource_access
    if created_by and str(created_by) == str(user.get("id")):
        return True
    try:
        return bool(check_resource_access(user, "dashboards.read", "dashboard", str(slug)))
    except Exception:  # noqa: BLE001 — fail closed
        return False


def _can_edit(user: dict, slug: str) -> bool:
    """The rules PUT /api/dashboards/{slug} applies (owner, a grant, or the
    role when dashboards are open by default)."""
    from ..rbac.resource_acls import check_resource_access
    try:
        return bool(check_resource_access(user, "dashboards.write", "dashboard", str(slug)))
    except Exception:  # noqa: BLE001 — fail closed
        return False


def is_superadmin(user: dict) -> bool:
    return (user.get("role") or "") == "superadmin"


def _may_write(request: Request) -> bool:
    """require_write, as a yes/no."""
    try:
        require_write(request)
        return True
    except ToolError:
        return False


def require_superadmin(user: dict, what: str) -> None:
    if not is_superadmin(user):
        raise ToolError(f"Only a superadmin can {what} through an AI app; it can be done in NousViz "
                        "itself. This person can add widgets, change them or rename the dashboard.")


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


def _readable_filter(user: dict) -> tuple[str, tuple]:
    """A WHERE clause for the dashboards `user` may open: one query in
    place of an access check per dashboard. Same rules as
    check_resource_access: the owner; a grant to the user or their role;
    or the role's dashboards.read when dashboards are open by default."""
    from ..rbac.permissions import role_has_permission
    from ..rbac.resource_acls import get_default_policy
    role = user.get("role") or ""
    if role_has_permission(role, "dashboards.read") and get_default_policy("dashboard") == "allow":
        return "", ()
    uid = str(user.get("id") or "")
    return ("""WHERE (d.created_by::text = %s OR EXISTS (
                   SELECT 1 FROM resource_acls a
                   WHERE a.resource_type = 'dashboard' AND a.resource_id = d.slug
                     AND a.permission = 'dashboards.read'
                     AND ((a.principal_kind = 'user' AND a.principal_id = %s)
                          OR (a.principal_kind = 'role' AND a.principal_id = %s))))""", (uid, uid, role))


def _editable_slugs(request: Request, user: dict, rows: list[tuple]) -> Optional[set[str]]:
    """Which of these dashboards the person may edit, in one query: None
    for all of them, as when dashboards are open by default."""
    from ..rbac.resource_acls import get_default_policy
    if not _may_write(request):
        return set()
    if get_default_policy("dashboard") == "allow":
        return None
    uid, role = str(user.get("id") or ""), user.get("role") or ""
    slugs = [r[2] for r in rows]
    found = {r[2] for r in rows if str(r[6]) == uid}
    if slugs:
        found |= {r[0] for r in _rows(
            """SELECT resource_id FROM resource_acls
               WHERE resource_type = 'dashboard' AND permission = 'dashboards.write'
                 AND resource_id = ANY(%s)
                 AND ((principal_kind = 'user' AND principal_id = %s)
                      OR (principal_kind = 'role' AND principal_id = %s))""", (slugs, uid, role))}
    return found


def list_dashboards(request: Request, args: dict) -> dict:
    user = _principal(request).user
    where, params = _readable_filter(user)
    search = args.get("search")
    if isinstance(search, str) and search.strip():
        like = "%" + search.strip()[:100].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        where = (where + " AND" if where else "WHERE") + " (d.name ILIKE %s OR d.slug ILIKE %s)"
        params = params + (like, like)
    rows = _rows("SELECT d.id::text, d.name, d.slug, d.description, jsonb_array_length(d.widgets), d.layout, "
                 f"d.created_by::text, d.updated_at FROM user_dashboards d {where} "
                 f"ORDER BY d.updated_at DESC LIMIT {LIST_LIMIT}", params)
    editable = _editable_slugs(request, user, rows)
    out = []
    for did, name, slug, desc, n, layout, owner, updated in rows:
        can_edit = editable is None or slug in editable
        if args.get("editable_only") and not can_edit:
            continue
        item: dict[str, Any] = {"slug": slug, "name": name, "widgets": n, "url": dashboard_url(slug),
                                "can_edit": can_edit}
        if desc:
            item["description"] = desc[:200]
        mark = _layout(layout).get(AI_MARK)
        if isinstance(mark, dict):
            item["made_by"] = mark.get("app")
        if updated:
            item["updated"] = updated.date().isoformat()
        out.append(item)
    result: dict[str, Any] = {"dashboards": out}
    if len(rows) == LIST_LIMIT:
        result["note"] = f"The {LIST_LIMIT} most recently changed; give search to find others by name."
    return result


def _load(user: dict, slug: str) -> dict:
    rows = _rows("SELECT id::text, name, slug, description, widgets, layout, created_by::text, updated_at "
                 "FROM user_dashboards WHERE slug = %s", (str(slug or ""),))
    if not rows or not _can_open(user, rows[0][2], rows[0][6]):
        raise ToolError(f"No dashboard {slug!r} that this person may open. nousviz_list_dashboards lists them.")
    did, name, slug, desc, widgets, layout, owner, updated_at = rows[0]
    if isinstance(widgets, str):
        widgets = json.loads(widgets)
    return {"id": did, "name": name, "slug": slug, "description": desc, "widgets": widgets or [],
            "layout": _layout(layout), "owner": owner, "updated_at": updated_at}


def _source_label(config: dict) -> str:
    return str(config.get("connection_id") or data.NOUSVIZ_SOURCE)


def get_dashboard(request: Request, args: dict) -> dict:
    scope = data.scope_for(request)
    d = _load(scope.user, args.get("slug"))
    widgets = []
    for number, w in enumerate(d["widgets"], start=1):
        if not isinstance(w, dict):
            continue
        c = w.get("config") or {}
        item: dict[str, Any] = {"number": number, "type": w.get("type")}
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
    if date_filter.default_of(d["layout"]):
        out["date_filter"] = date_filter.default_of(d["layout"])
    out["can_edit"] = _may_write(request) and _can_edit(scope.user, d["slug"])
    out["can_remove"] = out["can_edit"] and is_superadmin(scope.user)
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


def build_widget(scope: data.Scope, raw: Any, index: int,
                 results: Optional[dict[int, data.Rows]] = None,
                 period: Optional[str] = None) -> tuple[dict, str]:
    """(saved widget without position, width name) or ToolError naming the
    widget. With `results`, a data widget's rows are kept there, by index,
    for the dashboard drawn in the chat."""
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

    widget, result = data_widget(scope, raw, where, max_rows=PREVIEW_ROWS if results is not None else 5,
                                 period=period)
    if results is not None:
        results[index] = result
    return widget, width


def data_widget(scope: data.Scope, raw: dict, where: str, *, max_rows: int,
                period: Optional[str] = None) -> tuple[dict, data.Rows]:
    """A KPI, chart or table widget (no position) and the first `max_rows`
    rows of its SQL, which ran as this AI. Also used by nousviz_show_chart.
    Date placeholders in the SQL run for `period` and are saved as written."""
    typ = raw.get("type")
    if typ not in DATA_TYPES:
        raise ToolError(f"{where}: type must be one of {', '.join(DATA_TYPES)}.")
    title = _text(raw.get("title"), f"{where}: title")
    sql = _text(raw.get("sql"), f"{where}: sql", 20_000)
    source = data.resolve_source(scope, raw.get("source"))
    try:
        result = data.run_sql(scope, source, sql, max_rows=max_rows, period=period)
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
    return {"type": typ, "config": config}, result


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


class Deadline:
    """The time left to check widgets' SQL in one call (CHECK_BUDGET_S)."""
    def __init__(self) -> None:
        self.end = time.monotonic() + CHECK_BUDGET_S

    def check(self, where: str) -> None:
        if time.monotonic() > self.end:
            raise ToolError(f"Checking the widgets' SQL took over {CHECK_BUDGET_S} seconds, so nothing was "
                            f"saved ({where} wasn't checked). Save fewer widgets at once, or faster queries.")


def _widgets(scope: data.Scope, raw: Any, *, existing: int = 0,
             results: Optional[dict[int, data.Rows]] = None,
             deadline: Optional[Deadline] = None,
             period: Optional[str] = None) -> list[tuple[dict, str]]:
    if not isinstance(raw, list) or not raw:
        raise ToolError("widgets must be a non-empty list.")
    if existing + len(raw) > MAX_WIDGETS:
        raise ToolError(f"A dashboard holds at most {MAX_WIDGETS} widgets.")
    deadline = deadline or Deadline()
    out = []
    for i, w in enumerate(raw):
        deadline.check(f"widget {i + 1}")
        out.append(build_widget(scope, w, i, results, period))
    return out


def preview(name: str, url: str, widgets: list[dict], results: dict[int, data.Rows], *,
            total: Optional[int] = None) -> dict:
    """What the chat draws for a dashboard just saved: its widgets in order,
    with the rows their SQL returned when it was checked."""
    items: list[dict] = []
    used = 0
    for i, w in enumerate(widgets):
        config = w.get("config") or {}
        if w["type"] in LAYOUT_TYPES:
            item: dict[str, Any] = {"type": w["type"], "text": config.get("text") or ""}
            if w["type"] == "heading":
                item["level"] = config.get("level") or "h2"
            items.append(item)
            continue
        item = {"type": w["type"], "title": config.get("title"), "width": (w.get("position") or {}).get("width")}
        for key in ("x", "y", "format"):
            if config.get(key) is not None:
                item[key] = config[key]
        result = results.get(i)
        if result is not None:
            shaped = data.shape(result)
            size = len(json.dumps(shaped["rows"], default=str))
            if used + size <= PREVIEW_CHARS:
                used += size
                item.update(shaped)
            else:
                item["left_out"] = True
        items.append(item)
    return {"name": name, "url": url, "total": total if total is not None else len(widgets),
            "items": items}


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


def _period_arg(value: Any, *, allow_off: bool) -> Optional[str]:
    """The date_filter argument: a preset, "off" (updates only) or None."""
    if value is None:
        return None
    choices = list(date_filter.PRESETS) + (["off"] if allow_off else [])
    if value not in choices:
        raise ToolError(f"date_filter must be one of {', '.join(choices)}.")
    return value


def _dated(widgets: list) -> list[int]:
    """Numbers of the widgets whose SQL uses the date placeholders."""
    return [i for i, w in enumerate(widgets, start=1) if isinstance(w, dict)
            and date_filter.uses_dates((w.get("config") or {}).get("custom_sql"))]


def _date_layout(layout: dict, widgets: list, requested: Optional[str], current: Optional[str]) -> dict:
    """The layout with the date filter the widgets need: a filter when any
    widget uses the placeholders, none otherwise. Errors when the request
    and the widgets disagree."""
    dated = _dated(widgets)
    if requested == "off" and dated:
        raise ToolError(f"Widgets {', '.join(map(str, dated))} use {{{{date_from}}}} / {{{{date_to}}}}, which "
                        "need the date filter. Change their SQL first, or keep the filter.")
    if requested not in (None, "off") and not dated:
        raise ToolError("A date filter needs widgets whose SQL uses the period, e.g. "
                        "WHERE created_at >= {{date_from}} AND created_at < {{date_to}}.")
    out = {k: v for k, v in layout.items() if k != date_filter.LAYOUT_KEY}
    if dated:
        out[date_filter.LAYOUT_KEY] = {"default": requested if requested not in (None, "off")
                                       else current or date_filter.DEFAULT}
    return out


def _period_note(layout: dict) -> Optional[str]:
    p = date_filter.default_of(layout)
    if not p:
        return None
    return (f"Viewers pick the period above the dashboard; it opens on the last "
            f"{date_filter.PRESETS[p]} days, and the widgets shown here are for that period.")


def create_dashboard(request: Request, args: dict) -> data.ToolOutput:
    require_write(request)
    scope = data.scope_for(request)
    from ..ai import limits
    if limits.over_limit(f"dashboards:{scope.user.get('id')}", DASHBOARDS_PER_DAY, 86400):
        raise ToolError(f"This person's AI apps have created {DASHBOARDS_PER_DAY} dashboards today, the most "
                        "allowed. Add widgets to an existing dashboard instead, or try again tomorrow.")
    name = _text(args.get("name"), "name")
    description = _text(args.get("description"), "description", 500, required=False)
    period = _period_arg(args.get("date_filter"), allow_off=False)
    results: dict[int, data.Rows] = {}
    widgets = lay_out(_widgets(scope, args.get("widgets"), results=results, period=period))
    layout = _date_layout({AI_MARK: _mark(request)}, widgets, period, None)
    from ..db import get_pg_conn
    from ..routes.dashboards import _slugify, _unique_slug
    with get_pg_conn() as conn:
        cur = conn.cursor()
        slug = _unique_slug(cur, _slugify(name) or "dashboard")
        cur.execute(
            "INSERT INTO user_dashboards (name, slug, description, widgets, layout, sources, created_by) "
            "VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s)",
            (name, slug, description, json.dumps(widgets), json.dumps(layout),
             json.dumps(_sources(widgets)), scope.user.get("id")))
    out = {"slug": slug, "name": name, "url": dashboard_url(slug), "widgets": len(widgets),
           "note": "Created and owned by this person. Apps that draw charts show it in the chat; "
                   "give them the url to open it in NousViz too."}
    if _period_note(layout):
        out["date_filter"] = _period_note(layout)
    return _with_preview(out, preview(name, out["url"], widgets, results))


def _with_preview(out: dict, shown: dict) -> data.ToolOutput:
    """The AI reads `out` only; apps hand `dashboard` to the chart page."""
    text = json.dumps(out, default=str, ensure_ascii=False, separators=(",", ":"))
    return data.ToolOutput(text=text, structured={**out, "dashboard": shown})


def _numbers(value: Any, what: str, count: int) -> list[int]:
    if not isinstance(value, list) or not value:
        raise ToolError(f"{what} must be a non-empty list of widget numbers.")
    out = []
    for n in value:
        if not isinstance(n, int) or isinstance(n, bool) or not 1 <= n <= count:
            raise ToolError(f"{what}: {n!r} isn't a widget number on this dashboard (1 to {count}). "
                            "nousviz_get_dashboard numbers them.")
        if n in out:
            raise ToolError(f"{what}: widget {n} is listed twice.")
        out.append(n)
    return out


def _compact(widgets: list) -> list:
    """Close the empty grid rows left by removed widgets."""
    rows = sorted({w["position"]["row"] for w in widgets if isinstance(w, dict)
                   and isinstance(w.get("position"), dict) and isinstance(w["position"].get("row"), int)})
    new_row = {r: i for i, r in enumerate(rows)}
    out = []
    for w in widgets:
        pos = w.get("position") if isinstance(w, dict) else None
        if isinstance(pos, dict) and pos.get("row") in new_row:
            w = {**w, "position": {**pos, "row": new_row[pos["row"]]}}
        out.append(w)
    return out


def update_dashboard(request: Request, args: dict) -> "dict | data.ToolOutput":
    require_write(request)
    scope = data.scope_for(request)
    d = _load(scope.user, args.get("slug"))
    if not _can_edit(scope.user, d["slug"]):
        raise ToolError("This person may open this dashboard but not edit it.")
    replace, add = args.get("widgets"), args.get("add_widgets")
    edit, remove = args.get("edit_widgets"), args.get("remove_widgets")
    if replace is not None and (add is not None or edit is not None or remove is not None):
        raise ToolError("Give widgets (to replace all of them) alone, or any of edit_widgets, "
                        "remove_widgets and add_widgets.")
    if replace is not None:
        require_superadmin(scope.user, "replace a dashboard's widgets")
    if remove is not None:
        require_superadmin(scope.user, "remove widgets")
    name = _text(args.get("name"), "name", required=False) or d["name"]
    requested = _period_arg(args.get("date_filter"), allow_off=True)
    current = date_filter.default_of(d["layout"])
    # New and changed widgets' SQL runs for the period viewers will open on.
    period = requested if requested not in (None, "off") else current
    description = d["description"]
    if "description" in args:
        description = _text(args.get("description"), "description", 500, required=False)

    widgets = list(d["widgets"])
    count = len(widgets)
    deadline = Deadline()
    changed: list[dict] = []                 # widgets whose SQL ran now, drawn in the chat
    shown: dict[int, data.Rows] = {}         # their rows, by place in `changed`
    done: dict[str, int] = {}

    def show(widget: dict, results: dict[int, data.Rows], index: int) -> None:
        if index in results:
            shown[len(changed)] = results[index]
        changed.append(widget)

    if replace is not None:
        results: dict[int, data.Rows] = {}
        widgets = lay_out(_widgets(scope, replace, results=results, deadline=deadline, period=period))
        for i, w in enumerate(widgets):
            show(w, results, i)
        done["replaced"] = len(widgets)
    edited: set[int] = set()
    if edit is not None:
        if not isinstance(edit, list) or not edit:
            raise ToolError("edit_widgets must be a non-empty list.")
        nums = _numbers([e.get("number") if isinstance(e, dict) else None for e in edit], "edit_widgets", count)
        for item, n in zip(edit, nums):
            raw = {k: v for k, v in item.items() if k != "number"}
            deadline.check(f"widget {n}")
            results = {}
            built, width = build_widget(scope, raw, n - 1, results, period)
            old = widgets[n - 1] if isinstance(widgets[n - 1], dict) else {}
            pos = dict(old.get("position") or {"row": _next_row(widgets), "col": 0})
            if raw.get("width") or "width" not in pos:
                pos["width"] = WIDTHS[width]
            widgets[n - 1] = {**built, "position": pos}
            show(widgets[n - 1], results, n - 1)
            edited.add(n)
        done["edited"] = len(nums)
    if remove is not None:
        nums = _numbers(remove, "remove_widgets", count)
        both = edited.intersection(nums)
        if both:
            raise ToolError(f"Widget {min(both)} is both edited and removed; choose one.")
        widgets = _compact([w for i, w in enumerate(widgets, start=1) if i not in nums])
        done["removed"] = len(nums)
    if add is not None:
        results = {}
        added = lay_out(_widgets(scope, add, existing=len(widgets), results=results, deadline=deadline,
                                 period=period), start_row=_next_row(widgets))
        for i, w in enumerate(added):
            show(w, results, i)
        widgets = widgets + added
        done["added"] = len(added)

    if replace is not None or edit is not None or remove is not None:
        _keep_copy(request, "ai_dashboard_changed", d)
    layout = _date_layout(d["layout"], widgets, requested, current)
    if layout.get(date_filter.LAYOUT_KEY) != d["layout"].get(date_filter.LAYOUT_KEY):
        done["date_filter"] = date_filter.default_of(layout) or "off"
    mark = layout.get(AI_MARK)
    if isinstance(mark, dict):               # made by an AI: note the latest change
        layout = {**layout, AI_MARK: {**mark, **_mark(request)}}
    from ..db import get_pg_conn
    with get_pg_conn() as conn:
        cur = conn.cursor()
        # Only if nobody saved it since it was read here: a save in the
        # builder meanwhile would be overwritten otherwise.
        cur.execute(
            "UPDATE user_dashboards SET name = %s, description = %s, widgets = %s::jsonb, layout = %s::jsonb, "
            "sources = %s::jsonb, updated_at = now() "
            "WHERE id = %s::uuid AND updated_at IS NOT DISTINCT FROM %s RETURNING id",
            (name, description, json.dumps(widgets), json.dumps(layout),
             json.dumps(_sources(widgets)), d["id"], d["updated_at"]))
        if cur.fetchone() is None:
            raise ToolError("The dashboard changed while this edit was being made. Read it again with "
                            "nousviz_get_dashboard, then make the change.")
    out = {"slug": d["slug"], "name": name, "url": dashboard_url(d["slug"]), "widgets": len(widgets), **done,
           "next": "Give the person the url to open it in NousViz."}
    if changed and _period_note(layout):
        out["date_filter_note"] = _period_note(layout)
    if not changed:
        return out
    return _with_preview(out, preview(name, out["url"], changed, shown, total=len(widgets)))


def delete_dashboard(request: Request, args: dict) -> dict:
    """Superadmins only, and only a dashboard they may open."""
    require_write(request)
    scope = data.scope_for(request)
    require_superadmin(scope.user, "delete a dashboard")
    d = _load(scope.user, args.get("slug"))
    from ..db import get_pg_conn
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM user_dashboards WHERE id = %s::uuid RETURNING slug", (d["id"],))
        if cur.fetchone() is None:
            raise ToolError(f"No dashboard {d['slug']!r}: it was deleted meanwhile.")
        # Its grants go too: they are keyed by slug, and a later dashboard
        # given the same slug must not inherit them.
        cur.execute("DELETE FROM resource_acls WHERE resource_type = 'dashboard' AND resource_id = %s",
                    (d["slug"],))
    _keep_copy(request, "ai_dashboard_deleted", d)
    return {"deleted": d["slug"], "name": d["name"], "widgets": len(d["widgets"])}


def _keep_copy(request: Request, action: str, d: dict) -> None:
    """The dashboard as it was, in the Activity log (category "ai"), before
    an AI app deleted it or changed or removed its widgets: an admin can
    rebuild it from there. Never sent to the AI."""
    from ..routes.activity import record_activity
    principal = _principal(request)
    try:
        record_activity(action, category="ai", user_id=str(principal.user.get("id") or "") or None, detail={
            "client": principal.client_name, "slug": d["slug"], "name": d["name"],
            "description": d["description"], "owner": d["owner"], "widgets": d["widgets"], "layout": d["layout"]})
    except Exception:  # noqa: BLE001 — never fail the change over the copy
        import logging
        logging.getLogger("nousviz.mcp.dashboards").warning("mcp: dashboard copy not kept", exc_info=True)
