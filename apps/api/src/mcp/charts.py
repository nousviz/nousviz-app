"""nousviz_show_chart: a chart in the chat, and a link to it in NousViz.

One tool call gives three things:

* the chart itself, for apps that support MCP Apps (Claude, ChatGPT, VS Code
  and others): the tool points at the ``ui://nousviz/chart`` page, and the
  app hands it the result's ``structuredContent``;
* the data as text, for the AI and for apps that can't draw charts;
* a short link, ``<base>/charts/<id>``, that opens the chart in NousViz. It
  is how people see the chart from terminal apps (Claude Code, Codex) and
  from servers apps can't reach to draw it, like a NousViz on a LAN.

The SQL runs as the AI (``data.run_sql``), within what this AI may read.
The link stores only what to draw (``ai_charts``), never data: opening it
runs the SQL again as the person viewing, and only the chart's owner may
open it.
"""
from __future__ import annotations

import json
import logging
import secrets
from pathlib import Path
from typing import Any, Optional

from fastapi import Request

from . import data
from .data import ToolOutput

logger = logging.getLogger("nousviz.mcp.charts")

CHART_URI = "ui://nousviz/chart"
CHART_MIME = "text/html;profile=mcp-app"
CHART_ROWS = 500          # rows drawn; the text the AI reads holds fewer
TEXT_ROWS = 30
KEEP_DAYS = 90
TYPE_LABELS = {"kpi": "KPI", "line_chart": "Line chart", "bar_chart": "Bar chart",
               "stacked_bar_chart": "Stacked bar chart", "table": "Table"}
_PAGE = Path(__file__).with_name("ui") / "chart.html"


def chart_page() -> str:
    """The MCP App page that draws the chart (self-contained HTML)."""
    return _PAGE.read_text(encoding="utf-8")


def chart_url(chart_id: str) -> str:
    from ..ai.oauth import base_url
    return f"{base_url()}/charts/{chart_id}"


def _store(request: Request, spec: dict) -> Optional[str]:
    """Save what to draw for the link; None when it can't be saved (the
    chart still shows in the chat and its data is still returned)."""
    from ..db import get_pg_conn
    principal = request.state.ai_principal
    chart_id = secrets.token_urlsafe(8)
    try:
        with get_pg_conn() as conn:
            cur = conn.cursor()
            cur.execute("DELETE FROM ai_charts WHERE user_id = %s AND created_at < now() - %s * interval '1 day'",
                        (str(principal.user["id"]), KEEP_DAYS))
            cur.execute("INSERT INTO ai_charts (id, user_id, client_name, spec) VALUES (%s, %s, %s, %s)",
                        (chart_id, str(principal.user["id"]), principal.client_name, json.dumps(spec)))
            conn.commit()
    except Exception as e:  # noqa: BLE001 — e.g. migration 089 not applied yet
        logger.warning("mcp: chart link not saved (%s)", e.__class__.__name__)
        return None
    return chart_id


def show_chart(request: Request, args: dict) -> ToolOutput:
    from .dashboards import data_widget
    scope = data.scope_for(request)
    raw = {k: args.get(k) for k in ("type", "title", "sql", "source", "x", "y", "format")}
    widget, result = data_widget(scope, raw, "The chart", max_rows=CHART_ROWS)
    config = widget["config"]
    typ, title = widget["type"], config["title"]

    spec: dict[str, Any] = {"type": typ, "title": title, "sql": config["custom_sql"]}
    for key in ("connection_id", "db_engine", "x", "y", "format"):
        if config.get(key) is not None:
            spec[key] = config[key]
    chart_id = _store(request, spec)
    url = chart_url(chart_id) if chart_id else None

    shaped = data.shape(result)
    # What the "Save to a dashboard" button sends to nousviz_create_dashboard.
    save = {"type": typ, "title": title, "sql": config["custom_sql"],
            "source": config.get("connection_id") or data.NOUSVIZ_SOURCE}
    for key in ("x", "y", "format"):
        if config.get(key) is not None:
            save[key] = config[key]
    structured: dict[str, Any] = {
        "title": title, "type": typ, "x": config.get("x"), "y": config.get("y"),
        "format": config.get("format"), "url": url, "widget": save, **shaped,
    }

    label = TYPE_LABELS[typ]
    count = shaped["row_count"]
    lines = [f"{label} \"{title}\", {count} row{'' if count == 1 else 's'}."]
    if url:
        lines.append(f"Open it in NousViz: {url}")
        lines.append("Apps that can't draw charts, or can't reach this server, show it only through "
                     "that link: give the person the link.")
    else:
        lines.append("No link this time: the chart couldn't be saved in NousViz.")
    preview: dict[str, Any] = {"columns": shaped["columns"], "rows": shaped["rows"][:TEXT_ROWS]}
    if shaped["row_count"] > TEXT_ROWS:
        preview["note"] = f"First {TEXT_ROWS} of {shaped['row_count']} rows."
    elif shaped.get("note"):
        preview["note"] = shaped["note"]
    text = "\n".join(lines) + "\n" + json.dumps(preview, default=str, ensure_ascii=False, separators=(",", ":"))
    return ToolOutput(text=text, structured=structured)
