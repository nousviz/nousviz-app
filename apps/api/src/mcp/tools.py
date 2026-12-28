"""MCP tools. Each tool is a function of (request, arguments) -> result
dict, registered with its JSON Schema. Tools read access through
``data_access(request)`` (AI-narrowed) — never from the token directly — so
the same checks as the rest of NousViz apply.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Optional

from fastapi import Request


@dataclass(frozen=True)
class Tool:
    name: str
    title: str
    description: str
    input_schema: dict
    handler: Callable[[Request, dict], dict]
    read_only: bool = True
    # For tools that write: whether a call can replace or remove what is
    # there (MCP clients may ask the person before such a call).
    destructive: bool = False
    # The tool definition's _meta, e.g. {"ui": {"resourceUri": ...}} for a
    # tool whose result an MCP App page draws.
    meta: Optional[dict] = None

    def describe(self) -> dict:
        annotations: dict[str, Any] = {"readOnlyHint": self.read_only, "openWorldHint": False}
        if not self.read_only:
            annotations["destructiveHint"] = self.destructive
            annotations["idempotentHint"] = False
        out = {
            "name": self.name,
            "title": self.title,
            "description": self.description,
            "inputSchema": self.input_schema,
            "annotations": annotations,
        }
        if self.meta:
            out["_meta"] = self.meta
        return out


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
        out["note"] = ("There is nothing this person's AI may read yet. A superadmin picks plugins and connections "
                       "in NousViz under System → Users, with the AI button on this person's row. A plugin can be "
                       "used only if its plugin.yaml allows AI (`ai: allowed: true`).")
    return out


# ── Data tools (B359) ───────────────────────────────────────────────────

_SOURCE = {"type": "string",
           "description": "\"nousviz\" (plugin data, the default) or a connection id from nousviz_whoami."}


def _pg_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def _list_tables(request: Request, args: dict) -> dict:
    from . import data
    scope = data.scope_for(request)
    source = data.resolve_source(scope, args.get("source"))
    if not source.is_nousviz:
        tables = data.connection_tables(source)
        out: dict[str, Any] = {"source": source.name, "engine": source.engine,
                               "tables": tables[:data.MAX_TABLES_LISTED]}
        if len(tables) > data.MAX_TABLES_LISTED:
            out["note"] = f"Only the first {data.MAX_TABLES_LISTED} tables are listed."
        return out
    plugins: dict[str, dict] = {}
    for t in data.plugin_tables(scope):
        entry = plugins.setdefault(t["plugin"], {"plugin": t["plugin_name"], "tables": []})
        ds = t["dataset"]
        item = {"name": t["table"]}
        for key in ("label", "grain"):
            if ds.get(key):
                item[key] = ds[key]
        if t["rows"] is not None:
            item["rows"] = t["rows"]
        entry["tables"].append(item)
    out = {"source": data.NOUSVIZ_SOURCE, "plugins": list(plugins.values())}
    if scope.connections:
        out["connections"] = [{"id": c["id"], "name": c["name"], "engine": c["engine"]}
                              for c in scope.connections.values()]
    if not plugins:
        out["note"] = "No plugin tables are available to this AI."
    return out


def _sample(scope, source, select_sql: str, rows: int) -> Optional[dict]:
    from . import data
    if rows <= 0:
        return None
    try:
        result = data.run_sql(scope, source, select_sql, max_rows=rows)
    except data.ToolError as e:
        return {"error": str(e)}
    shaped = data.shape(result)
    return {k: shaped[k] for k in ("columns", "rows") if k in shaped}


def _describe_table(request: Request, args: dict) -> dict:
    from . import data
    scope = data.scope_for(request)
    source = data.resolve_source(scope, args.get("source"))
    try:
        sample_rows = max(0, min(int(args.get("sample_rows", 3)), 10))
    except (TypeError, ValueError):
        raise data.ToolError("sample_rows must be a number from 0 to 10.") from None
    if source.is_nousviz:
        t = data.find_plugin_table(scope, args.get("table") or "")
        cols = data.visible_columns(t)
        ds = t["dataset"]
        out: dict[str, Any] = {"table": t["table"], "plugin": t["plugin_name"]}
        for key in ("label", "description", "grain", "freshness"):
            if ds.get(key):
                out[key] = ds[key]
        if t["rows"] is not None:
            out["rows"] = t["rows"]
        out["columns"] = [list(c) for c in cols]
        if len(cols) < len(t["columns"]):
            out["hidden_columns"] = len(t["columns"]) - len(cols)
        select = (f"SELECT {', '.join(_pg_ident(c) for c, _ in cols)} FROM {_pg_ident(t['table'])} "
                  f"LIMIT {sample_rows}") if cols else ""
    else:
        ref, cols = data.connection_table(source, args.get("table") or "")
        name = f"{ref.database}.{ref.name}" if ref.database else ref.name
        out = {"table": name, "source": source.name, "engine": source.engine,
               "columns": [list(c) for c in cols]}
        from ..query_drivers import QueryError, dialect_for
        d = dialect_for(source.engine)
        try:
            select = f"SELECT * FROM {d.from_clause(d.table(ref.database, ref.name), ref.needs_final)} LIMIT {sample_rows}"
        except QueryError:
            select = ""
    sample = _sample(scope, source, select, sample_rows) if select else None
    if sample:
        out["sample"] = sample
    return out


def _query(request: Request, args: dict) -> dict:
    from . import data
    sql = args.get("sql")
    if not isinstance(sql, str) or not sql.strip():
        raise data.ToolError("sql is required: one SELECT or WITH statement.")
    try:
        max_rows = int(args.get("max_rows") or data.DEFAULT_ROWS)
    except (TypeError, ValueError):
        raise data.ToolError("max_rows must be a number.") from None
    scope = data.scope_for(request)
    source = data.resolve_source(scope, args.get("source"))
    result = data.run_sql(scope, source, sql, max_rows=max_rows)
    return data.shape(result, source=source.name)


def _compare(request: Request, args: dict) -> dict:
    from . import compare, data
    from ..query_drivers import QueryError, dialect_for
    scope = data.scope_for(request)
    source = data.resolve_source(scope, args.get("source"))
    current, previous = data.periods(args.get("current"), args.get("previous"))
    d = dialect_for(source.engine)
    if source.is_nousviz:
        t = data.find_plugin_table(scope, args.get("table") or "")
        columns, table_sql = data.visible_columns(t), _pg_ident(t["table"])
    else:
        ref, columns = data.connection_table(source, args.get("table") or "")
        try:
            table_sql = d.from_clause(d.table(ref.database, ref.name), ref.needs_final)
        except QueryError as e:
            raise data.ToolError(str(e)) from None
    try:
        built = compare.build_compare(d, table_sql, columns, args, current=current, previous=previous)
    except QueryError as e:
        raise data.ToolError(str(e)) from None
    result = data.run_sql(scope, source, built.sql, max_rows=compare.MAX_GROUPS, params=built.params)
    cols, rows = compare.compare_rows(built, result.columns, result.rows)
    return data.shape(data.Rows(cols, rows, False), source=source.name,
                      current=[current[0].isoformat(), current[1].isoformat()],
                      previous=[previous[0].isoformat(), previous[1].isoformat()])


def _dash():
    from . import dashboards
    return dashboards


# Tools whose results the chart page draws in apps that support MCP Apps
# (charts.CHART_URI): the chart, and the dashboard just saved.
_CHART_UI = {"ui": {"resourceUri": "ui://nousviz/chart"}}


def _show_chart(request: Request, args: dict):
    from . import charts
    return charts.show_chart(request, args)


# Date filters on dashboards (date_filter.py): widgets' SQL uses the
# placeholders, and viewers pick the period above the dashboard.
_DATES_HELP = ("To let viewers change the period, write each dated widget's filter as "
               "WHERE <date column> >= {{date_from}} AND <date column> < {{date_to}} ({{date_to}} is "
               "the day after the period's last day; both become 'YYYY-MM-DD'); the dashboard then gets "
               "a period picker opening on date_filter (30d by default). Without the placeholders a "
               "widget shows what its SQL says, whatever period is picked.")
_DATE_FILTER = {"type": "string", "enum": ["7d", "30d", "90d", "1y"],
                "description": "The period viewers' picker opens on (default 30d). Needs widgets whose SQL "
                               "uses {{date_from}} / {{date_to}}."}
_WIDGETS = {"type": "array", "minItems": 1, "maxItems": 24, "items": {
    "type": "object", "properties": {
        "type": {"type": "string", "enum": ["kpi", "line_chart", "bar_chart", "stacked_bar_chart", "table",
                                            "heading", "text"]},
        "title": {"type": "string", "description": "Not for heading / text."},
        "sql": {"type": "string", "description": "One SELECT; not for heading / text. To follow the "
                "dashboard's period picker, filter dates with {{date_from}} and {{date_to}}."},
        "source": _SOURCE,
        "x": {"type": "string", "description": "Charts: the x column (default: the first)."},
        "y": {"type": "array", "items": {"type": "string"},
              "description": "Charts: the number columns (default: all number columns)."},
        "format": {"type": "string", "enum": ["number", "currency", "percent"], "description": "KPIs."},
        "text": {"type": "string", "description": "heading / text only."},
        "level": {"type": "string", "enum": ["h1", "h2", "h3"], "description": "heading only."},
        "width": {"type": "string", "enum": ["small", "half", "wide", "full"],
                  "description": "Quarter, half, three quarters or the whole row."},
    }, "required": ["type"], "additionalProperties": False}}

_PERIOD = {"type": "object", "properties": {"from": {"type": "string", "format": "date"},
                                            "to": {"type": "string", "format": "date"}},
           "required": ["from", "to"], "additionalProperties": False}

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
        Tool(
            name="nousviz_list_tables",
            title="List tables",
            description=("Lists the tables this AI may read: plugin tables with their label, grain and "
                         "row count, or the tables of one connection."),
            input_schema={"type": "object", "properties": {"source": _SOURCE}, "additionalProperties": False},
            handler=_list_tables,
        ),
        Tool(
            name="nousviz_describe_table",
            title="Describe a table",
            description=("Columns and types of a table, the plugin's notes on how to read it (grain, "
                         "which rows to leave out, freshness) and a few sample rows. Read it before "
                         "querying a table."),
            input_schema={"type": "object", "properties": {
                "table": {"type": "string"},
                "source": _SOURCE,
                "sample_rows": {"type": "integer", "minimum": 0, "maximum": 10, "default": 3},
            }, "required": ["table"], "additionalProperties": False},
            handler=_describe_table,
        ),
        Tool(
            name="nousviz_query",
            title="Run a read-only SQL query",
            description=("Runs one SELECT (or WITH) statement and returns columns and rows. Plugin data "
                         "is Postgres; a connection uses its own SQL dialect. Aggregate in SQL: at most "
                         "1000 rows come back (100 by default)."),
            input_schema={"type": "object", "properties": {
                "sql": {"type": "string"},
                "source": _SOURCE,
                "max_rows": {"type": "integer", "minimum": 1, "maximum": 1000, "default": 100},
            }, "required": ["sql"], "additionalProperties": False},
            handler=_query,
        ),
        Tool(
            name="nousviz_compare",
            title="Compare two periods",
            description=("Compares metrics of one table between two date ranges (inclusive), in total or "
                         "per group, with the change and % change. Without previous, the same number "
                         "of days just before current."),
            input_schema={"type": "object", "properties": {
                "table": {"type": "string"},
                "source": _SOURCE,
                "date_column": {"type": "string"},
                "metrics": {"type": "array", "minItems": 1, "maxItems": 5, "items": {
                    "type": "object", "properties": {
                        "agg": {"type": "string", "enum": ["sum", "avg", "min", "max", "count", "count_distinct"]},
                        "column": {"type": "string", "description": "Not needed for count."},
                        "as": {"type": "string", "description": "Name for the result columns."},
                    }, "required": ["agg"], "additionalProperties": False}},
                "current": _PERIOD,
                "previous": _PERIOD,
                "group_by": {"type": "string"},
                "filters": {"type": "array", "maxItems": 10, "items": {
                    "type": "object", "properties": {
                        "column": {"type": "string"},
                        "op": {"type": "string", "enum": ["eq", "neq", "gt", "gte", "lt", "lte", "in",
                                                          "not_in", "contains", "empty", "not_empty"]},
                        "value": {"description": "A value, or a list for in / not_in."},
                    }, "required": ["column", "op"], "additionalProperties": False}},
                "limit": {"type": "integer", "minimum": 1, "maximum": 200, "default": 20,
                          "description": "Groups returned, largest first metric first."},
            }, "required": ["table", "date_column", "metrics", "current"], "additionalProperties": False},
            handler=_compare,
        ),
        Tool(
            name="nousviz_show_chart",
            title="Show a chart",
            description=("Draws a chart of one SELECT in the chat, in apps that draw charts, and returns "
                         "its data. Use it unasked for chart-shaped answers (trends, comparisons, "
                         "breakdowns, a headline figure), not for every reply. KPI SQL returns one row with a column named value; chart SQL returns an x column "
                         "and number columns; at most 500 rows are drawn."),
            input_schema={"type": "object", "properties": {
                "type": {"type": "string", "enum": ["kpi", "line_chart", "bar_chart", "stacked_bar_chart",
                                                    "table"]},
                "title": {"type": "string", "maxLength": 120},
                "sql": {"type": "string", "description": "One SELECT."},
                "source": _SOURCE,
                "x": {"type": "string", "description": "Charts: the x column (default: the first)."},
                "y": {"type": "array", "items": {"type": "string"},
                      "description": "Charts: the number columns (default: all number columns)."},
                "format": {"type": "string", "enum": ["number", "currency", "percent"], "description": "KPIs."},
            }, "required": ["type", "title", "sql"], "additionalProperties": False},
            handler=_show_chart,
            meta=_CHART_UI,
        ),
        Tool(
            name="nousviz_list_dashboards",
            title="List dashboards",
            description=("Dashboards this person may open in NousViz, with their links, whether they may "
                         "edit each one, and which ones an AI made."),
            input_schema={"type": "object", "properties": {
                "editable_only": {"type": "boolean", "description": "Only dashboards this person may edit."},
                "search": {"type": "string", "maxLength": 100, "description": "Only names containing this."},
            }, "additionalProperties": False},
            handler=lambda r, a: _dash().list_dashboards(r, a),
        ),
        Tool(
            name="nousviz_get_dashboard",
            title="Read a dashboard",
            description=("The widgets of a dashboard, numbered: type, title, SQL and source; and whether "
                         "this person may edit it or remove widgets."),
            input_schema={"type": "object", "properties": {"slug": {"type": "string"}},
                          "required": ["slug"], "additionalProperties": False},
            handler=lambda r, a: _dash().get_dashboard(r, a),
        ),
        Tool(
            name="nousviz_create_dashboard",
            title="Create a dashboard",
            description=("Saves a new NousViz dashboard for this person and returns its link. Each "
                         "widget's SQL is run once first and must work. KPI SQL returns one row with a "
                         "column named value; chart SQL returns an x column and number columns. Widgets "
                         "are placed left to right in the order given, 4 small = one row. "
                         + _DATES_HELP + " Apps that "
                         "draw charts show the new dashboard in the chat; give the person its link."),
            input_schema={"type": "object", "properties": {
                "name": {"type": "string", "maxLength": 120},
                "description": {"type": "string", "maxLength": 500},
                "widgets": _WIDGETS,
                "date_filter": _DATE_FILTER,
            }, "required": ["name", "widgets"], "additionalProperties": False},
            handler=lambda r, a: _dash().create_dashboard(r, a),
            read_only=False,
            meta=_CHART_UI,
        ),
        Tool(
            name="nousviz_update_dashboard",
            title="Change a dashboard",
            description=("Changes a dashboard this person may edit in NousViz, whoever made it: rename it, "
                         "add widgets below the others, or change widgets by their number "
                         "(nousviz_get_dashboard). Removing widgets or replacing all of them is for "
                         "superadmins only; do it only when they clearly ask. Widgets using "
                         "{{date_from}} / {{date_to}} follow the dashboard's period picker. Each new or changed widget's "
                         "SQL runs once first. Apps that draw charts show those widgets in the chat; give "
                         "the person the dashboard's link."),
            input_schema={"type": "object", "properties": {
                "slug": {"type": "string"},
                "name": {"type": "string", "maxLength": 120},
                "description": {"type": "string", "maxLength": 500},
                "add_widgets": {**_WIDGETS, "description": "Added below the existing widgets."},
                "edit_widgets": {**_WIDGETS, "items": {
                    **_WIDGETS["items"],
                    "properties": {"number": {"type": "integer", "minimum": 1,
                                              "description": "The widget's number."},
                                   **_WIDGETS["items"]["properties"]},
                    "required": ["number", "type"]},
                    "description": "Each replaces the widget with that number, in its place."},
                "remove_widgets": {"type": "array", "items": {"type": "integer", "minimum": 1}, "minItems": 1,
                                   "maxItems": 24, "description": "Superadmins only: widget numbers to remove."},
                "widgets": {**_WIDGETS, "description": "Superadmins only: replaces every widget."},
                "date_filter": {**_DATE_FILTER, "enum": [*_DATE_FILTER["enum"], "off"],
                                "description": "The period viewers' picker opens on, or off to remove the "
                                               "picker (no widget may use the placeholders then)."},
            }, "required": ["slug"], "additionalProperties": False},
            handler=lambda r, a: _dash().update_dashboard(r, a),
            read_only=False,
            destructive=True,
            meta=_CHART_UI,
        ),
        Tool(
            name="nousviz_delete_dashboard",
            title="Delete a dashboard",
            description=("Superadmins only: deletes a dashboard for everyone. It can't be undone. Use it "
                         "only when the person clearly asks to delete that dashboard; confirm its name "
                         "with them first."),
            input_schema={"type": "object", "properties": {"slug": {"type": "string"}},
                          "required": ["slug"], "additionalProperties": False},
            handler=lambda r, a: _dash().delete_dashboard(r, a),
            read_only=False,
            destructive=True,
        ),
    ]
}
