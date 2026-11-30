"""B216 (v0.9.10.3): typed responses for /api/catalog/* routes."""

from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field


class CatalogColumn(BaseModel):
    """Column metadata from information_schema."""
    model_config = ConfigDict(extra="allow")

    name: str
    data_type: str
    nullable: Optional[bool] = None
    default: Optional[str] = None
    description: Optional[str] = Field(default=None, description="What the column holds, from the plugin's semantics.yaml (P233).")
    unit: Optional[str] = Field(default=None, description="The column's unit, e.g. `usd`, `count`, `pct`.")
    dimension: Optional[str] = Field(default=None, description="Shared dimension the column joins on, e.g. `date`, `country_iso2`.")
    sensitive: Optional[bool] = Field(default=None, description="True when the plugin marks the column sensitive.")


class CatalogTable(BaseModel):
    """A single discovered table — output of `catalog.Table.to_dict()`."""
    model_config = ConfigDict(extra="allow")

    name: str
    plugin_id: str
    table_type: Optional[str] = Field(default=None, description="'BASE TABLE' | 'VIEW'.")
    row_count_estimate: Optional[int] = None
    label: Optional[str] = Field(default=None, description="Display name, from the plugin's files (P233).")
    description: Optional[str] = Field(default=None, description="What the table holds and how to read it.")
    grain: Optional[str] = Field(default=None, description="What one row is.")
    semantic_type: Optional[str] = Field(default=None, description="`fact`, `dimension`, …")
    freshness: Optional[dict[str, Any]] = Field(default=None, description="`updates`, `lag`, `partial_latest`.")
    freshness_note: Optional[str] = Field(default=None, description="The freshness in words.")
    columns: list[CatalogColumn] = Field(
        default_factory=list,
        description="Column metadata from information_schema, ordered by ordinal_position.",
    )


class CatalogPluginGroup(BaseModel):
    """All discovered tables for one plugin — used by /catalog/tables."""
    id: str = Field(..., description="Plugin slug.")
    tables: list[CatalogTable]


class CatalogTablesGroupedResponse(BaseModel):
    """GET /api/catalog/tables — every plugin's tables, grouped."""
    plugins: list[CatalogPluginGroup]


class CatalogPluginTablesResponse(BaseModel):
    """GET /api/catalog/plugins/{plugin_id}/tables.

    Returns empty `tables` (not 404) when the plugin has no discovered
    tables, so the frontend can render an empty state.
    """
    plugin_id: str
    tables: list[CatalogTable]
    manifest_drift: Any = Field(
        default=None,
        description="Output of catalog.detect_manifest_drift — shape varies, may be null.",
    )


class CatalogTableRowsResponse(BaseModel):
    """GET /api/catalog/plugins/{plugin_id}/tables/{table_name}/rows."""
    rows: list[dict[str, Any]]
    total: int
    page: int
    limit: int


# ── P233 section G: what each plugin says about its data ─────────────


class CatalogPluginSummary(BaseModel):
    """One installed plugin's semantic score and counts."""
    id: str = Field(..., description="Plugin slug.")
    display_name: str
    version: str = Field(..., description="The plugin version installed here.")
    score: int = Field(..., description="Semantic score out of 100, from the plugin's files.")
    areas: dict[str, list[float]] = Field(
        default_factory=dict,
        description="Score by area as `[got, max]`: Tables, Columns, Metrics, Context, Testing.",
    )
    scored_with: str = Field(..., description="The SDK version that computed the score.")
    tier: Optional[str] = Field(default=None, description="Golden-question tier the plugin claims (A, B or C).")
    tables: int
    columns: int
    columns_described: int
    metrics: int
    questions: int
    coverage: dict[str, int] = Field(default_factory=dict, description="Golden questions per verdict.")
    errors: int = Field(default=0, description="Problems of level `error` in the plugin's files.")


class CatalogSummaryResponse(BaseModel):
    """GET /api/catalog — every installed plugin the caller can access."""
    scored_with: str = Field(..., description="The SDK version this install scores with.")
    plugins: list[CatalogPluginSummary]


class CatalogPluginGuide(BaseModel):
    """GET /api/catalog/plugins/{plugin_id} — the output of
    `nousviz_sdk.semantics.inventory()` for the installed plugin
    (schema: `sdk/nousviz_sdk/schemas/inventory.schema.json`)."""
    model_config = ConfigDict(extra="allow")

    schema_version: int
    scored_with: str
    plugin: dict[str, Any]
    tier: Optional[str] = None
    answer_standard: list[str] = Field(default_factory=list)
    datasets: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Tables with label, description, grain, freshness, data tests and described columns.",
    )
    metrics: list[dict[str, Any]] = Field(default_factory=list)
    questions: list[dict[str, Any]] = Field(
        default_factory=list,
        description="Golden questions with verdict, data used, key points and what is missing.",
    )
    coverage: dict[str, int] = Field(default_factory=dict)
    context: dict[str, Any] = Field(default_factory=dict)
    score: dict[str, Any] = Field(default_factory=dict, description="Total, areas and scored items.")
    gaps: list[dict[str, Any]] = Field(default_factory=list, description="What to add, largest gain first.")
    problems: list[dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = Field(default=None, description="Set when the plugin's files could not be read.")


class CatalogDataTestResult(BaseModel):
    table: str
    test: str
    db: Optional[str] = None
    passed: Optional[bool] = Field(default=None, description="Null when the test could not run.")
    failing_rows: Optional[int] = None
    error: Optional[str] = None


class CatalogChecksResponse(BaseModel):
    """POST /api/catalog/plugins/{plugin_id}/test — "Test now"."""
    plugin_id: str
    ran_at: str
    engines: dict[str, str] = Field(default_factory=dict, description="`ok`, or why an engine could not be reached.")
    tests: list[CatalogDataTestResult]
    passed: int
    failed: int
    not_run: int
    drift: dict[str, list[str]] = Field(
        default_factory=dict,
        description="`undescribed`, `missing_in_database` (as table.column) and `missing_tables`.",
    )
    not_checked: list[str] = Field(default_factory=list, description="Tables on an engine that could not be reached.")
