"""nousviz_show_chart: a chart in the chat.

One tool call gives:

* the chart itself, for apps that support MCP Apps (Claude, ChatGPT, VS Code
  and others): the tool points at the ``ui://nousviz/chart`` page, and the
  app hands it the result's ``structuredContent``;
* the data as text, for the AI.

Nothing is saved: a chart in chat has no page of its own in NousViz, so it
comes with no link. To keep it, the person saves it to a new or existing
dashboard (the chart's button, or by asking the AI), which has one.

The SQL runs as the AI (``data.run_sql``), within what this AI may read.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import Request

from . import data
from .data import ToolOutput

CHART_URI = "ui://nousviz/chart"
CHART_MIME = "text/html;profile=mcp-app"
CHART_ROWS = 500          # rows drawn; the text the AI reads holds fewer
TEXT_ROWS = 30
TYPE_LABELS = {"kpi": "KPI", "line_chart": "Line chart", "bar_chart": "Bar chart",
               "stacked_bar_chart": "Stacked bar chart", "table": "Table"}
_PAGE = Path(__file__).with_name("ui") / "chart.html"


def chart_page() -> str:
    """The MCP App page that draws the chart (self-contained HTML)."""
    return _PAGE.read_text(encoding="utf-8")


def show_chart(request: Request, args: dict) -> ToolOutput:
    from .dashboards import data_widget
    scope = data.scope_for(request)
    raw = {k: args.get(k) for k in ("type", "title", "sql", "source", "x", "y", "format")}
    widget, result = data_widget(scope, raw, "The chart", max_rows=CHART_ROWS)
    config = widget["config"]
    typ, title = widget["type"], config["title"]

    shaped = data.shape(result)
    # The widget the "Save to a dashboard" button sends: to
    # nousviz_create_dashboard (new) or nousviz_update_dashboard (existing).
    save = {"type": typ, "title": title, "sql": config["custom_sql"],
            "source": config.get("connection_id") or data.NOUSVIZ_SOURCE}
    for key in ("x", "y", "format"):
        if config.get(key) is not None:
            save[key] = config[key]
    structured: dict[str, Any] = {
        "title": title, "type": typ, "x": config.get("x"), "y": config.get("y"),
        "format": config.get("format"), "widget": save, **shaped,
    }

    label = TYPE_LABELS[typ]
    count = shaped["row_count"]
    lines = [f"{label} \"{title}\", {count} row{'' if count == 1 else 's'}, shown in the chat. "
             "Answer in a sentence or two; no link."]
    preview: dict[str, Any] = {"columns": shaped["columns"], "rows": shaped["rows"][:TEXT_ROWS]}
    if shaped["row_count"] > TEXT_ROWS:
        preview["note"] = f"First {TEXT_ROWS} of {shaped['row_count']} rows."
    elif shaped.get("note"):
        preview["note"] = shaped["note"]
    text = "\n".join(lines) + "\n" + json.dumps(preview, default=str, ensure_ascii=False, separators=(",", ":"))
    return ToolOutput(text=text, structured=structured)
