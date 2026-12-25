"""
Insights Engine — aggregates actionable insights from all installed plugins.

Two tiers:
  Tier 1: plugins/installed/*/insights.yaml — static SQL queries run by core.
  Tier 2: GET /plugins/{slug}/insights — rich programmatic insights from the plugin's
          own API route. Core calls each installed plugin's endpoint and merges results.
          Complex multi-query logic (e.g. week-over-week comparisons) belongs in the
          plugin repo, not here.
"""
import json
import logging
import os
import urllib.request
from pathlib import Path

import yaml
from fastapi import APIRouter, Depends, Query, Request

from ..db import get_pg_conn
from ..rbac import data_access, requires, register_route
from ..models import ErrorDetail, RBACErrorDetail
from ..models.insights import InsightsListResponse

logger = logging.getLogger("nousviz.insights")
router = APIRouter(prefix="/api/insights", tags=["insights"])

# B228: register insights routes (silent-leak fix). dashboards.read tier
# since insights are derived from plugin data the user already has access to.
register_route("GET", "/api/insights/", "dashboards.read")

PLUGINS_INSTALLED = Path(__file__).resolve().parents[4] / "plugins" / "installed"


INSIGHT_TIMEOUT_S = 10
INSIGHT_MAX_ROWS = 1000


def _engine_of(query_spec: dict) -> str:
    return str(query_spec.get("db") or "postgres").lower()


def _run_external_insights(plugin_slug: str, queries: list[dict]) -> list[dict]:
    """P231: insights.yaml queries on ClickHouse / MySQL, read-only.

    `connection:` may name a registered connection's id; otherwise the
    engine's default connection is used (the convention dashboards follow).
    A missing connection or a failing query never blocks other cards.
    """
    from ..query_drivers import ConnectionMissing, QueryError, get_driver
    out: list[dict] = []
    for q in queries:
        engine = _engine_of(q)
        card = {"plugin": plugin_slug, "id": q.get("id"), "label": q.get("label", q.get("id")),
                "description": q.get("description", ""), "severity": q.get("severity", "info"), "rows": []}
        try:
            driver = get_driver(engine, connection_id=q.get("connection") or None)
            card["rows"] = driver.run(q["sql"], {}, timeout_s=INSIGHT_TIMEOUT_S, max_rows=INSIGHT_MAX_ROWS)
        except (ConnectionMissing, QueryError, KeyError) as e:
            if q.get("fallback_empty"):
                logger.info(f"Insight '{q.get('id')}' in {plugin_slug} skipped ({engine}): {e}")
                continue
            logger.warning(f"Insight '{q.get('id')}' in {plugin_slug} failed on {engine}: {e}")
            card["severity"] = "warning"
            card["description"] = f"Could not run on {engine}: {e}"
        except Exception as e:  # noqa: BLE001
            logger.warning(f"Insight '{q.get('id')}' in {plugin_slug} failed: {e}")
            if q.get("fallback_empty"):
                continue
            card["severity"] = "warning"
            card["description"] = f"Could not run on {engine}."
        out.append(card)
    return out


def _run_yaml_insights() -> list[dict]:
    """Tier 1: run static SQL queries from installed plugins' insights.yaml files."""
    results = []
    for path in sorted(PLUGINS_INSTALLED.glob("*/insights.yaml")):
        plugin_slug = path.parent.name
        try:
            cfg = yaml.safe_load(path.read_text())
        except Exception as e:
            logger.warning(f"insights.yaml parse error for {plugin_slug}: {e}")
            continue

        queries = cfg.get("queries", []) or []
        # P231: queries with `db:` other than postgres run through the
        # shared read-only drivers; Postgres queries keep the path below.
        external = [q for q in queries if _engine_of(q) != "postgres" or q.get("connection")]
        results.extend(_run_external_insights(plugin_slug, external))
        pg_queries = [q for q in queries if q not in external]
        if not pg_queries:
            continue

        with get_pg_conn() as conn:
            cur = conn.cursor()
            # S105: sandbox insights SQL. Same defense-in-depth pattern
            # as fusion widgets (S102) — plugin YAML is trusted at install
            # time but can be edited in place post-install. Read-only
            # transaction + nousviz_query role ensures edits can only
            # query, not mutate.
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SET LOCAL ROLE nousviz_query")
            cur.execute("SET LOCAL statement_timeout = '10s'")
            for query_spec in pg_queries:
                try:
                    cur.execute(query_spec["sql"])
                    cols = [d[0] for d in cur.description]
                    rows = [dict(zip(cols, row)) for row in cur.fetchall()]
                    results.append({
                        "plugin": plugin_slug,
                        "id": query_spec["id"],
                        "label": query_spec["label"],
                        "description": query_spec.get("description", ""),
                        "severity": query_spec.get("severity", "info"),
                        "rows": rows,
                    })
                except Exception as e:
                    conn.rollback()
                    # After rollback the transaction settings are reset;
                    # re-apply for the next query in the same loop iteration.
                    cur.execute("SET TRANSACTION READ ONLY")
                    cur.execute("SET LOCAL ROLE nousviz_query")
                    cur.execute("SET LOCAL statement_timeout = '10s'")
                    if query_spec.get("fallback_empty"):
                        continue
                    logger.warning(f"Insight query '{query_spec.get('id')}' in {plugin_slug} failed: {e}")

    return results


def _run_plugin_insights() -> list[dict]:
    """Tier 2: call GET /plugins/{slug}/insights on each installed plugin that has the route.
    Silently skips plugins that don't expose this endpoint.
    """
    results = []
    api_port = os.environ.get("API_PORT", "8000")

    if not PLUGINS_INSTALLED.exists():
        return results

    for plugin_dir in sorted(PLUGINS_INSTALLED.iterdir()):
        if not plugin_dir.is_dir():
            continue
        slug = plugin_dir.name
        url = f"http://localhost:{api_port}/plugins/{slug}/insights"
        try:
            resp = urllib.request.urlopen(url, timeout=5)
            data = json.loads(resp.read())
            items = data if isinstance(data, list) else (
                data.get("insights") if isinstance(data, dict) else None) or []
            for item in items:
                # B355: every card names its plugin, so access can be checked.
                if isinstance(item, dict):
                    item.setdefault("plugin", slug)
                    results.append(item)
        except Exception:
            # Plugin doesn't expose /insights — skip silently
            pass

    return results


@router.get(
    "/",
    operation_id="insights.list",
    response_model=InsightsListResponse,
    response_model_exclude_none=True,
    summary="Aggregate insights across all installed plugins",
    responses={
        401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
        403: {"model": RBACErrorDetail, "description": "Caller lacks the dashboards.read permission."},
    },
)
def get_insights(
    limit: int = Query(20, ge=1, le=100),
    request: Request = None,
    _: None = Depends(requires("dashboards.read")),
):
    """Aggregate insights from all installed plugins (Tier 1 YAML + Tier 2 plugin endpoints).

    Sorted by severity (critical → warning → info → good → tip) before
    truncation. `total` is the un-truncated count so the UI can show
    "20 of 47" pagination hints.
    """
    yaml_insights = _run_yaml_insights()
    plugin_insights = _run_plugin_insights()

    # B355: only insights from plugins this user may see.
    access = data_access(request)
    all_insights = [i for i in yaml_insights + plugin_insights if access.can_access_plugin(i.get("plugin"))]

    severity_order = {"critical": 0, "warning": 1, "info": 2, "good": 3, "tip": 4}
    all_insights.sort(key=lambda x: severity_order.get(x.get("severity", "tip"), 5))

    return {
        "insights": all_insights[:limit],
        "total": len(all_insights),
    }
