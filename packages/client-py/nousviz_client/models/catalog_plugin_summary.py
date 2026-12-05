from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_plugin_summary_areas import CatalogPluginSummaryAreas
    from ..models.catalog_plugin_summary_coverage import CatalogPluginSummaryCoverage


T = TypeVar("T", bound="CatalogPluginSummary")


@_attrs_define
class CatalogPluginSummary:
    """One installed plugin's semantic score and counts.

    Attributes:
        id (str): Plugin slug.
        display_name (str):
        version (str): The plugin version installed here.
        score (int): Semantic score out of 100, from the plugin's files.
        scored_with (str): The SDK version that computed the score.
        tables (int):
        columns (int):
        columns_described (int):
        metrics (int):
        questions (int):
        areas (CatalogPluginSummaryAreas | Unset): Score by area as `[got, max]`: Tables, Columns, Metrics, Context,
            Testing.
        tier (None | str | Unset): Golden-question tier the plugin claims (A, B or C).
        coverage (CatalogPluginSummaryCoverage | Unset): Golden questions per verdict.
        errors (int | Unset): Problems of level `error` in the plugin's files. Default: 0.
    """

    id: str
    display_name: str
    version: str
    score: int
    scored_with: str
    tables: int
    columns: int
    columns_described: int
    metrics: int
    questions: int
    areas: CatalogPluginSummaryAreas | Unset = UNSET
    tier: None | str | Unset = UNSET
    coverage: CatalogPluginSummaryCoverage | Unset = UNSET
    errors: int | Unset = 0
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        display_name = self.display_name

        version = self.version

        score = self.score

        scored_with = self.scored_with

        tables = self.tables

        columns = self.columns

        columns_described = self.columns_described

        metrics = self.metrics

        questions = self.questions

        areas: dict[str, Any] | Unset = UNSET
        if not isinstance(self.areas, Unset):
            areas = self.areas.to_dict()

        tier: None | str | Unset
        if isinstance(self.tier, Unset):
            tier = UNSET
        else:
            tier = self.tier

        coverage: dict[str, Any] | Unset = UNSET
        if not isinstance(self.coverage, Unset):
            coverage = self.coverage.to_dict()

        errors = self.errors

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "display_name": display_name,
                "version": version,
                "score": score,
                "scored_with": scored_with,
                "tables": tables,
                "columns": columns,
                "columns_described": columns_described,
                "metrics": metrics,
                "questions": questions,
            }
        )
        if areas is not UNSET:
            field_dict["areas"] = areas
        if tier is not UNSET:
            field_dict["tier"] = tier
        if coverage is not UNSET:
            field_dict["coverage"] = coverage
        if errors is not UNSET:
            field_dict["errors"] = errors

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_plugin_summary_areas import CatalogPluginSummaryAreas
        from ..models.catalog_plugin_summary_coverage import CatalogPluginSummaryCoverage

        d = dict(src_dict)
        id = d.pop("id")

        display_name = d.pop("display_name")

        version = d.pop("version")

        score = d.pop("score")

        scored_with = d.pop("scored_with")

        tables = d.pop("tables")

        columns = d.pop("columns")

        columns_described = d.pop("columns_described")

        metrics = d.pop("metrics")

        questions = d.pop("questions")

        _areas = d.pop("areas", UNSET)
        areas: CatalogPluginSummaryAreas | Unset
        if isinstance(_areas, Unset):
            areas = UNSET
        else:
            areas = CatalogPluginSummaryAreas.from_dict(_areas)

        def _parse_tier(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        tier = _parse_tier(d.pop("tier", UNSET))

        _coverage = d.pop("coverage", UNSET)
        coverage: CatalogPluginSummaryCoverage | Unset
        if isinstance(_coverage, Unset):
            coverage = UNSET
        else:
            coverage = CatalogPluginSummaryCoverage.from_dict(_coverage)

        errors = d.pop("errors", UNSET)

        catalog_plugin_summary = cls(
            id=id,
            display_name=display_name,
            version=version,
            score=score,
            scored_with=scored_with,
            tables=tables,
            columns=columns,
            columns_described=columns_described,
            metrics=metrics,
            questions=questions,
            areas=areas,
            tier=tier,
            coverage=coverage,
            errors=errors,
        )

        catalog_plugin_summary.additional_properties = d
        return catalog_plugin_summary

    @property
    def additional_keys(self) -> list[str]:
        return list(self.additional_properties.keys())

    def __getitem__(self, key: str) -> Any:
        return self.additional_properties[key]

    def __setitem__(self, key: str, value: Any) -> None:
        self.additional_properties[key] = value

    def __delitem__(self, key: str) -> None:
        del self.additional_properties[key]

    def __contains__(self, key: str) -> bool:
        return key in self.additional_properties
