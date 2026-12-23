"""B359: the SQL behind nousviz_compare, for any engine.

One query compares metrics between two periods, optionally per group:
each metric is aggregated twice with a condition on the date column
(``sum(x) FILTER (WHERE …)``, ``sumIf``, ``SUM(CASE WHEN …)``, as the alert
builder does), over a WHERE that spans both periods. Column names come from
the table's own column list and are quoted by the engine's dialect; every
value is a bound parameter.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Optional

from ..query_drivers import AGGREGATIONS, Dialect, column_kind, valid_ident
from .data import ToolError

MAX_METRICS = 5
MAX_FILTERS = 10
DEFAULT_GROUPS = 20
MAX_GROUPS = 200
FILTER_OPS = ("eq", "neq", "gt", "gte", "lt", "lte", "in", "not_in", "contains", "empty", "not_empty")
_SYMBOLS = {"eq": "=", "neq": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<="}


@dataclass
class Metric:
    agg: str
    column: Optional[str]
    alias: str


@dataclass
class BuiltCompare:
    sql: str
    params: dict
    group_by: Optional[str]
    metrics: list[Metric]


def _metrics(raw: Any, kinds: dict[str, str]) -> list[Metric]:
    if not isinstance(raw, list) or not raw:
        raise ToolError("metrics must be a list like [{\"agg\": \"sum\", \"column\": \"amount\"}].")
    if len(raw) > MAX_METRICS:
        raise ToolError(f"At most {MAX_METRICS} metrics at a time.")
    out: list[Metric] = []
    for m in raw:
        if not isinstance(m, dict):
            raise ToolError("Each metric is an object: {\"agg\": \"sum\", \"column\": \"amount\"}.")
        agg = str(m.get("agg") or "").lower()
        if agg not in AGGREGATIONS:
            raise ToolError(f"agg must be one of {', '.join(AGGREGATIONS)}, not {agg!r}.")
        column = m.get("column") or None
        if column is not None:
            _column(column, kinds)
        elif agg != "count":
            raise ToolError(f"{agg} needs a column.")
        if agg in ("sum", "avg") and column and kinds[column] != "number":
            raise ToolError(f"{agg} needs a number column; {column} isn't one.")
        alias = str(m.get("as") or (f"{agg}_{column}" if column else "count"))
        if not valid_ident(alias) or alias.lower() == "group":
            raise ToolError(f"Metric name {alias!r} must be letters, digits and _.")
        if any(o.alias == alias for o in out):
            raise ToolError(f"Two metrics are named {alias}; give one an \"as\".")
        out.append(Metric(agg, column, alias))
    return out


def _column(name: Any, kinds: dict[str, str]) -> str:
    if not isinstance(name, str) or name not in kinds:
        known = ", ".join(sorted(kinds)[:40])
        raise ToolError(f"No column {name!r} in this table. Columns: {known}.")
    return name


def _filter_value(value: Any, kind: str, engine: str) -> Any:
    if kind == "number":
        try:
            return float(value)
        except (TypeError, ValueError):
            raise ToolError(f"{value!r} is not a number.") from None
    if kind in ("date", "datetime"):
        try:
            return date.fromisoformat(str(value)[:10])
        except ValueError:
            raise ToolError(f"{value!r} is not a date (YYYY-MM-DD).") from None
    if kind == "bool":
        truthy = str(value).lower() in ("1", "true", "yes")
        return truthy if engine == "postgres" else int(truthy)
    return str(value)


def build_compare(dialect: Dialect, table_sql: str, columns: list[tuple[str, str]], args: dict, *,
                  current: tuple[date, date], previous: tuple[date, date]) -> BuiltCompare:
    """SQL comparing args["metrics"] between the two inclusive periods."""
    kinds = {name: column_kind(typ) for name, typ in columns}
    d = dialect
    params: dict[str, Any] = {}

    def ph(name: str, value: Any, kind: str) -> str:
        params[name] = value
        return d.placeholder(name, kind)

    date_col = _column(args.get("date_column"), kinds)
    if kinds[date_col] not in ("date", "datetime"):
        raise ToolError(f"date_column {date_col} isn't a date or timestamp column.")
    date_sql = d.as_date(d.quote(date_col), kinds[date_col])
    metrics = _metrics(args.get("metrics"), kinds)

    # Inclusive days -> half-open ranges [from, to + 1 day).
    cf, ce = ph("c_from", current[0], "date"), ph("c_end", current[1] + timedelta(days=1), "date")
    pf, pe = ph("p_from", previous[0], "date"), ph("p_end", previous[1] + timedelta(days=1), "date")
    lo = ph("w_from", min(current[0], previous[0]), "date")
    hi = ph("w_end", max(current[1], previous[1]) + timedelta(days=1), "date")
    in_cur = f"{date_sql} >= {cf} AND {date_sql} < {ce}"
    in_prev = f"{date_sql} >= {pf} AND {date_sql} < {pe}"

    group = args.get("group_by") or None
    select: list[str] = []
    if group is not None:
        group = _column(group, kinds)
        select.append(f"{d.quote(group)} AS {d.quote('group')}")
    for m in metrics:
        expr = d.quote(m.column) if m.column else None
        select.append(f"{d.agg(m.agg, expr, in_cur)} AS {d.quote(m.alias)}")
        select.append(f"{d.agg(m.agg, expr, in_prev)} AS {d.quote(m.alias + '__previous')}")

    where = [f"{date_sql} >= {lo}", f"{date_sql} < {hi}"]
    filters = args.get("filters") or []
    if not isinstance(filters, list) or len(filters) > MAX_FILTERS:
        raise ToolError(f"filters must be a list of at most {MAX_FILTERS} filters.")
    for i, f in enumerate(filters):
        if not isinstance(f, dict):
            raise ToolError("Each filter is an object: {\"column\": \"stage\", \"op\": \"eq\", \"value\": \"won\"}.")
        col = _column(f.get("column"), kinds)
        op = str(f.get("op") or "eq").lower()
        if op not in FILTER_OPS:
            raise ToolError(f"op must be one of {', '.join(FILTER_OPS)}, not {op!r}.")
        cs, kind, raw = d.quote(col), kinds[col], f.get("value")
        if op in ("empty", "not_empty"):
            where.append(d.is_empty(cs, negate=(op == "not_empty")))
        elif op in ("in", "not_in"):
            items = raw if isinstance(raw, list) else [x.strip() for x in str(raw or "").split(",") if x.strip()]
            if not items:
                raise ToolError(f"The {op} filter on {col} needs a list of values.")
            numeric = kind == "number"
            vals = [_filter_value(x, "number" if numeric else "text", d.engine) for x in items]
            where.append(d.in_list(cs, ph(f"f_{i}", vals, "list_number" if numeric else "list_text"),
                                   negate=(op == "not_in")))
        elif op == "contains":
            where.append(d.contains(cs, ph(f"f_{i}", f"%{raw}%", "text")))
        else:
            if raw is None or raw == "":
                raise ToolError(f"The filter on {col} needs a value.")
            vkind = "date" if kind in ("date", "datetime") else kind if kind in ("number", "bool") else "text"
            where.append(f"{cs} {_SYMBOLS[op]} {ph(f'f_{i}', _filter_value(raw, vkind, d.engine), vkind)}")

    sql = f"SELECT {', '.join(select)}\nFROM {table_sql}\nWHERE " + "\n  AND ".join(where)
    if group is not None:
        try:
            limit = max(1, min(int(args.get("limit") or DEFAULT_GROUPS), MAX_GROUPS))
        except (TypeError, ValueError):
            raise ToolError("limit must be a number.") from None
        nulls = " NULLS LAST" if d.engine == "postgres" else ""  # the others sort NULL last already
        sql += f"\nGROUP BY {d.quote(group)}\nORDER BY {d.quote(metrics[0].alias)} DESC{nulls}\nLIMIT {limit}"
    return BuiltCompare(sql=sql, params=params, group_by=group, metrics=metrics)


def _num(v: Any) -> Optional[float]:
    try:
        return None if v is None else float(v)
    except (TypeError, ValueError):
        return None


def compare_rows(built: BuiltCompare, columns: list[str], rows: list[list]) -> tuple[list[str], list[list]]:
    """Result columns [group?, m, m_previous, m_change, m_change_pct, …]."""
    index = {c: i for i, c in enumerate(columns)}
    out_cols = (["group"] if built.group_by else []) + [
        name for m in built.metrics
        for name in (m.alias, f"{m.alias}_previous", f"{m.alias}_change", f"{m.alias}_change_pct")]
    out_rows = []
    for row in rows:
        out = [row[index["group"]]] if built.group_by else []
        for m in built.metrics:
            cur, prev = row[index[m.alias]], row[index[m.alias + "__previous"]]
            c, p = _num(cur), _num(prev)
            change = None if c is None or p is None else round(c - p, 6)
            pct = round((c - p) / abs(p) * 100, 2) if c is not None and p not in (None, 0) else None
            out += [cur, prev, change, pct]
        out_rows.append(out)
    return out_cols, out_rows
