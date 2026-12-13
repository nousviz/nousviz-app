from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_plugin_guide_context import CatalogPluginGuideContext
    from ..models.catalog_plugin_guide_coverage import CatalogPluginGuideCoverage
    from ..models.catalog_plugin_guide_datasets_item import CatalogPluginGuideDatasetsItem
    from ..models.catalog_plugin_guide_gaps_item import CatalogPluginGuideGapsItem
    from ..models.catalog_plugin_guide_metrics_item import CatalogPluginGuideMetricsItem
    from ..models.catalog_plugin_guide_plugin import CatalogPluginGuidePlugin
    from ..models.catalog_plugin_guide_problems_item import CatalogPluginGuideProblemsItem
    from ..models.catalog_plugin_guide_questions_item import CatalogPluginGuideQuestionsItem
    from ..models.catalog_plugin_guide_score import CatalogPluginGuideScore


T = TypeVar("T", bound="CatalogPluginGuide")


@_attrs_define
class CatalogPluginGuide:
    """GET /api/catalog/plugins/{plugin_id} — the output of
    `nousviz_sdk.semantics.inventory()` for the installed plugin
    (schema: `sdk/nousviz_sdk/schemas/inventory.schema.json`).

        Attributes:
            schema_version (int):
            scored_with (str):
            plugin (CatalogPluginGuidePlugin):
            tier (None | str | Unset):
            answer_standard (list[str] | Unset):
            datasets (list[CatalogPluginGuideDatasetsItem] | Unset): Tables with label, description, grain, freshness, data
                tests and described columns.
            metrics (list[CatalogPluginGuideMetricsItem] | Unset):
            questions (list[CatalogPluginGuideQuestionsItem] | Unset): Golden questions with verdict, data used, key points
                and what is missing.
            coverage (CatalogPluginGuideCoverage | Unset):
            context (CatalogPluginGuideContext | Unset):
            score (CatalogPluginGuideScore | Unset): Total, areas and scored items.
            gaps (list[CatalogPluginGuideGapsItem] | Unset): What to add, largest gain first.
            problems (list[CatalogPluginGuideProblemsItem] | Unset):
            error (None | str | Unset): Set when the plugin's files could not be read.
    """

    schema_version: int
    scored_with: str
    plugin: CatalogPluginGuidePlugin
    tier: None | str | Unset = UNSET
    answer_standard: list[str] | Unset = UNSET
    datasets: list[CatalogPluginGuideDatasetsItem] | Unset = UNSET
    metrics: list[CatalogPluginGuideMetricsItem] | Unset = UNSET
    questions: list[CatalogPluginGuideQuestionsItem] | Unset = UNSET
    coverage: CatalogPluginGuideCoverage | Unset = UNSET
    context: CatalogPluginGuideContext | Unset = UNSET
    score: CatalogPluginGuideScore | Unset = UNSET
    gaps: list[CatalogPluginGuideGapsItem] | Unset = UNSET
    problems: list[CatalogPluginGuideProblemsItem] | Unset = UNSET
    error: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        schema_version = self.schema_version

        scored_with = self.scored_with

        plugin = self.plugin.to_dict()

        tier: None | str | Unset
        if isinstance(self.tier, Unset):
            tier = UNSET
        else:
            tier = self.tier

        answer_standard: list[str] | Unset = UNSET
        if not isinstance(self.answer_standard, Unset):
            answer_standard = self.answer_standard

        datasets: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.datasets, Unset):
            datasets = []
            for datasets_item_data in self.datasets:
                datasets_item = datasets_item_data.to_dict()
                datasets.append(datasets_item)

        metrics: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.metrics, Unset):
            metrics = []
            for metrics_item_data in self.metrics:
                metrics_item = metrics_item_data.to_dict()
                metrics.append(metrics_item)

        questions: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.questions, Unset):
            questions = []
            for questions_item_data in self.questions:
                questions_item = questions_item_data.to_dict()
                questions.append(questions_item)

        coverage: dict[str, Any] | Unset = UNSET
        if not isinstance(self.coverage, Unset):
            coverage = self.coverage.to_dict()

        context: dict[str, Any] | Unset = UNSET
        if not isinstance(self.context, Unset):
            context = self.context.to_dict()

        score: dict[str, Any] | Unset = UNSET
        if not isinstance(self.score, Unset):
            score = self.score.to_dict()

        gaps: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.gaps, Unset):
            gaps = []
            for gaps_item_data in self.gaps:
                gaps_item = gaps_item_data.to_dict()
                gaps.append(gaps_item)

        problems: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.problems, Unset):
            problems = []
            for problems_item_data in self.problems:
                problems_item = problems_item_data.to_dict()
                problems.append(problems_item)

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "schema_version": schema_version,
                "scored_with": scored_with,
                "plugin": plugin,
            }
        )
        if tier is not UNSET:
            field_dict["tier"] = tier
        if answer_standard is not UNSET:
            field_dict["answer_standard"] = answer_standard
        if datasets is not UNSET:
            field_dict["datasets"] = datasets
        if metrics is not UNSET:
            field_dict["metrics"] = metrics
        if questions is not UNSET:
            field_dict["questions"] = questions
        if coverage is not UNSET:
            field_dict["coverage"] = coverage
        if context is not UNSET:
            field_dict["context"] = context
        if score is not UNSET:
            field_dict["score"] = score
        if gaps is not UNSET:
            field_dict["gaps"] = gaps
        if problems is not UNSET:
            field_dict["problems"] = problems
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_plugin_guide_context import CatalogPluginGuideContext
        from ..models.catalog_plugin_guide_coverage import CatalogPluginGuideCoverage
        from ..models.catalog_plugin_guide_datasets_item import CatalogPluginGuideDatasetsItem
        from ..models.catalog_plugin_guide_gaps_item import CatalogPluginGuideGapsItem
        from ..models.catalog_plugin_guide_metrics_item import CatalogPluginGuideMetricsItem
        from ..models.catalog_plugin_guide_plugin import CatalogPluginGuidePlugin
        from ..models.catalog_plugin_guide_problems_item import CatalogPluginGuideProblemsItem
        from ..models.catalog_plugin_guide_questions_item import CatalogPluginGuideQuestionsItem
        from ..models.catalog_plugin_guide_score import CatalogPluginGuideScore

        d = dict(src_dict)
        schema_version = d.pop("schema_version")

        scored_with = d.pop("scored_with")

        plugin = CatalogPluginGuidePlugin.from_dict(d.pop("plugin"))

        def _parse_tier(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        tier = _parse_tier(d.pop("tier", UNSET))

        answer_standard = cast(list[str], d.pop("answer_standard", UNSET))

        _datasets = d.pop("datasets", UNSET)
        datasets: list[CatalogPluginGuideDatasetsItem] | Unset = UNSET
        if _datasets is not UNSET:
            datasets = []
            for datasets_item_data in _datasets:
                datasets_item = CatalogPluginGuideDatasetsItem.from_dict(datasets_item_data)

                datasets.append(datasets_item)

        _metrics = d.pop("metrics", UNSET)
        metrics: list[CatalogPluginGuideMetricsItem] | Unset = UNSET
        if _metrics is not UNSET:
            metrics = []
            for metrics_item_data in _metrics:
                metrics_item = CatalogPluginGuideMetricsItem.from_dict(metrics_item_data)

                metrics.append(metrics_item)

        _questions = d.pop("questions", UNSET)
        questions: list[CatalogPluginGuideQuestionsItem] | Unset = UNSET
        if _questions is not UNSET:
            questions = []
            for questions_item_data in _questions:
                questions_item = CatalogPluginGuideQuestionsItem.from_dict(questions_item_data)

                questions.append(questions_item)

        _coverage = d.pop("coverage", UNSET)
        coverage: CatalogPluginGuideCoverage | Unset
        if isinstance(_coverage, Unset):
            coverage = UNSET
        else:
            coverage = CatalogPluginGuideCoverage.from_dict(_coverage)

        _context = d.pop("context", UNSET)
        context: CatalogPluginGuideContext | Unset
        if isinstance(_context, Unset):
            context = UNSET
        else:
            context = CatalogPluginGuideContext.from_dict(_context)

        _score = d.pop("score", UNSET)
        score: CatalogPluginGuideScore | Unset
        if isinstance(_score, Unset):
            score = UNSET
        else:
            score = CatalogPluginGuideScore.from_dict(_score)

        _gaps = d.pop("gaps", UNSET)
        gaps: list[CatalogPluginGuideGapsItem] | Unset = UNSET
        if _gaps is not UNSET:
            gaps = []
            for gaps_item_data in _gaps:
                gaps_item = CatalogPluginGuideGapsItem.from_dict(gaps_item_data)

                gaps.append(gaps_item)

        _problems = d.pop("problems", UNSET)
        problems: list[CatalogPluginGuideProblemsItem] | Unset = UNSET
        if _problems is not UNSET:
            problems = []
            for problems_item_data in _problems:
                problems_item = CatalogPluginGuideProblemsItem.from_dict(problems_item_data)

                problems.append(problems_item)

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        catalog_plugin_guide = cls(
            schema_version=schema_version,
            scored_with=scored_with,
            plugin=plugin,
            tier=tier,
            answer_standard=answer_standard,
            datasets=datasets,
            metrics=metrics,
            questions=questions,
            coverage=coverage,
            context=context,
            score=score,
            gaps=gaps,
            problems=problems,
            error=error,
        )

        catalog_plugin_guide.additional_properties = d
        return catalog_plugin_guide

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
