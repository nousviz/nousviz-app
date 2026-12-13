from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.alert_preview_filters_type_0_item import AlertPreviewFiltersType0Item
    from ..models.alert_preview_query_params_type_0 import AlertPreviewQueryParamsType0
    from ..models.alert_preview_scope_filters import AlertPreviewScopeFilters


T = TypeVar("T", bound="AlertPreview")


@_attrs_define
class AlertPreview:
    """An unsaved alert, for POST /api/alerts/preview.

    Attributes:
        source_id (None | str | Unset): pg:<table> | plugin:<id>:<dataset> | conn:<uuid> | query:<plugin>:<id>.
        table (None | str | Unset): For conn: sources only — a table on that connection.
        date_column (None | str | Unset):
        value_kind (None | str | Unset): 'column' | 'count' | 'ratio'.
        denominator (None | str | Unset):
        denominator_aggregation (None | str | Unset):
        group_by_columns (list[str] | None | Unset):
        filters (list[AlertPreviewFiltersType0Item] | None | Unset): [{column, op, value}]; op: eq neq in not_in gt gte
            lt lte contains empty not_empty.
        min_volume_column (None | str | Unset):
        min_volume (float | None | Unset):
        currency_column (None | str | Unset):
        query_params (AlertPreviewQueryParamsType0 | None | Unset):
        name (str | Unset):  Default: 'preview'.
        label (str | Unset):  Default: 'Preview'.
        description (None | str | Unset):
        plugin_id (str | Unset):  Default: 'core'.
        dataset (str | Unset):  Default: ''.
        metric (str | Unset):  Default: ''.
        aggregation (str | Unset):  Default: 'sum'.
        condition_type (str | Unset):  Default: 'threshold_drop'.
        threshold (float | None | Unset):
        compare_to (str | Unset):  Default: '7d_avg'.
        scope (str | Unset):  Default: 'all'.
        group_by (None | str | Unset):
        scope_filters (AlertPreviewScopeFilters | Unset):
        check_frequency (str | Unset):  Default: 'daily'.
        check_period (str | Unset):  Default: 'yesterday'.
        cooldown_hours (int | Unset):  Default: 24.
        min_baseline (float | Unset):  Default: 0.0.
        notify_channels (list[str] | Unset):
        enabled (bool | Unset):  Default: True.
        is_template (bool | Unset):  Default: False.
    """

    source_id: None | str | Unset = UNSET
    table: None | str | Unset = UNSET
    date_column: None | str | Unset = UNSET
    value_kind: None | str | Unset = UNSET
    denominator: None | str | Unset = UNSET
    denominator_aggregation: None | str | Unset = UNSET
    group_by_columns: list[str] | None | Unset = UNSET
    filters: list[AlertPreviewFiltersType0Item] | None | Unset = UNSET
    min_volume_column: None | str | Unset = UNSET
    min_volume: float | None | Unset = UNSET
    currency_column: None | str | Unset = UNSET
    query_params: AlertPreviewQueryParamsType0 | None | Unset = UNSET
    name: str | Unset = "preview"
    label: str | Unset = "Preview"
    description: None | str | Unset = UNSET
    plugin_id: str | Unset = "core"
    dataset: str | Unset = ""
    metric: str | Unset = ""
    aggregation: str | Unset = "sum"
    condition_type: str | Unset = "threshold_drop"
    threshold: float | None | Unset = UNSET
    compare_to: str | Unset = "7d_avg"
    scope: str | Unset = "all"
    group_by: None | str | Unset = UNSET
    scope_filters: AlertPreviewScopeFilters | Unset = UNSET
    check_frequency: str | Unset = "daily"
    check_period: str | Unset = "yesterday"
    cooldown_hours: int | Unset = 24
    min_baseline: float | Unset = 0.0
    notify_channels: list[str] | Unset = UNSET
    enabled: bool | Unset = True
    is_template: bool | Unset = False
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.alert_preview_query_params_type_0 import AlertPreviewQueryParamsType0

        source_id: None | str | Unset
        if isinstance(self.source_id, Unset):
            source_id = UNSET
        else:
            source_id = self.source_id

        table: None | str | Unset
        if isinstance(self.table, Unset):
            table = UNSET
        else:
            table = self.table

        date_column: None | str | Unset
        if isinstance(self.date_column, Unset):
            date_column = UNSET
        else:
            date_column = self.date_column

        value_kind: None | str | Unset
        if isinstance(self.value_kind, Unset):
            value_kind = UNSET
        else:
            value_kind = self.value_kind

        denominator: None | str | Unset
        if isinstance(self.denominator, Unset):
            denominator = UNSET
        else:
            denominator = self.denominator

        denominator_aggregation: None | str | Unset
        if isinstance(self.denominator_aggregation, Unset):
            denominator_aggregation = UNSET
        else:
            denominator_aggregation = self.denominator_aggregation

        group_by_columns: list[str] | None | Unset
        if isinstance(self.group_by_columns, Unset):
            group_by_columns = UNSET
        elif isinstance(self.group_by_columns, list):
            group_by_columns = self.group_by_columns

        else:
            group_by_columns = self.group_by_columns

        filters: list[dict[str, Any]] | None | Unset
        if isinstance(self.filters, Unset):
            filters = UNSET
        elif isinstance(self.filters, list):
            filters = []
            for filters_type_0_item_data in self.filters:
                filters_type_0_item = filters_type_0_item_data.to_dict()
                filters.append(filters_type_0_item)

        else:
            filters = self.filters

        min_volume_column: None | str | Unset
        if isinstance(self.min_volume_column, Unset):
            min_volume_column = UNSET
        else:
            min_volume_column = self.min_volume_column

        min_volume: float | None | Unset
        if isinstance(self.min_volume, Unset):
            min_volume = UNSET
        else:
            min_volume = self.min_volume

        currency_column: None | str | Unset
        if isinstance(self.currency_column, Unset):
            currency_column = UNSET
        else:
            currency_column = self.currency_column

        query_params: dict[str, Any] | None | Unset
        if isinstance(self.query_params, Unset):
            query_params = UNSET
        elif isinstance(self.query_params, AlertPreviewQueryParamsType0):
            query_params = self.query_params.to_dict()
        else:
            query_params = self.query_params

        name = self.name

        label = self.label

        description: None | str | Unset
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        plugin_id = self.plugin_id

        dataset = self.dataset

        metric = self.metric

        aggregation = self.aggregation

        condition_type = self.condition_type

        threshold: float | None | Unset
        if isinstance(self.threshold, Unset):
            threshold = UNSET
        else:
            threshold = self.threshold

        compare_to = self.compare_to

        scope = self.scope

        group_by: None | str | Unset
        if isinstance(self.group_by, Unset):
            group_by = UNSET
        else:
            group_by = self.group_by

        scope_filters: dict[str, Any] | Unset = UNSET
        if not isinstance(self.scope_filters, Unset):
            scope_filters = self.scope_filters.to_dict()

        check_frequency = self.check_frequency

        check_period = self.check_period

        cooldown_hours = self.cooldown_hours

        min_baseline = self.min_baseline

        notify_channels: list[str] | Unset = UNSET
        if not isinstance(self.notify_channels, Unset):
            notify_channels = self.notify_channels

        enabled = self.enabled

        is_template = self.is_template

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if source_id is not UNSET:
            field_dict["source_id"] = source_id
        if table is not UNSET:
            field_dict["table"] = table
        if date_column is not UNSET:
            field_dict["date_column"] = date_column
        if value_kind is not UNSET:
            field_dict["value_kind"] = value_kind
        if denominator is not UNSET:
            field_dict["denominator"] = denominator
        if denominator_aggregation is not UNSET:
            field_dict["denominator_aggregation"] = denominator_aggregation
        if group_by_columns is not UNSET:
            field_dict["group_by_columns"] = group_by_columns
        if filters is not UNSET:
            field_dict["filters"] = filters
        if min_volume_column is not UNSET:
            field_dict["min_volume_column"] = min_volume_column
        if min_volume is not UNSET:
            field_dict["min_volume"] = min_volume
        if currency_column is not UNSET:
            field_dict["currency_column"] = currency_column
        if query_params is not UNSET:
            field_dict["query_params"] = query_params
        if name is not UNSET:
            field_dict["name"] = name
        if label is not UNSET:
            field_dict["label"] = label
        if description is not UNSET:
            field_dict["description"] = description
        if plugin_id is not UNSET:
            field_dict["plugin_id"] = plugin_id
        if dataset is not UNSET:
            field_dict["dataset"] = dataset
        if metric is not UNSET:
            field_dict["metric"] = metric
        if aggregation is not UNSET:
            field_dict["aggregation"] = aggregation
        if condition_type is not UNSET:
            field_dict["condition_type"] = condition_type
        if threshold is not UNSET:
            field_dict["threshold"] = threshold
        if compare_to is not UNSET:
            field_dict["compare_to"] = compare_to
        if scope is not UNSET:
            field_dict["scope"] = scope
        if group_by is not UNSET:
            field_dict["group_by"] = group_by
        if scope_filters is not UNSET:
            field_dict["scope_filters"] = scope_filters
        if check_frequency is not UNSET:
            field_dict["check_frequency"] = check_frequency
        if check_period is not UNSET:
            field_dict["check_period"] = check_period
        if cooldown_hours is not UNSET:
            field_dict["cooldown_hours"] = cooldown_hours
        if min_baseline is not UNSET:
            field_dict["min_baseline"] = min_baseline
        if notify_channels is not UNSET:
            field_dict["notify_channels"] = notify_channels
        if enabled is not UNSET:
            field_dict["enabled"] = enabled
        if is_template is not UNSET:
            field_dict["is_template"] = is_template

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.alert_preview_filters_type_0_item import AlertPreviewFiltersType0Item
        from ..models.alert_preview_query_params_type_0 import AlertPreviewQueryParamsType0
        from ..models.alert_preview_scope_filters import AlertPreviewScopeFilters

        d = dict(src_dict)

        def _parse_source_id(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        source_id = _parse_source_id(d.pop("source_id", UNSET))

        def _parse_table(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        table = _parse_table(d.pop("table", UNSET))

        def _parse_date_column(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        date_column = _parse_date_column(d.pop("date_column", UNSET))

        def _parse_value_kind(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        value_kind = _parse_value_kind(d.pop("value_kind", UNSET))

        def _parse_denominator(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        denominator = _parse_denominator(d.pop("denominator", UNSET))

        def _parse_denominator_aggregation(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        denominator_aggregation = _parse_denominator_aggregation(d.pop("denominator_aggregation", UNSET))

        def _parse_group_by_columns(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                group_by_columns_type_0 = cast(list[str], data)

                return group_by_columns_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        group_by_columns = _parse_group_by_columns(d.pop("group_by_columns", UNSET))

        def _parse_filters(data: object) -> list[AlertPreviewFiltersType0Item] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                filters_type_0 = []
                _filters_type_0 = data
                for filters_type_0_item_data in _filters_type_0:
                    filters_type_0_item = AlertPreviewFiltersType0Item.from_dict(filters_type_0_item_data)

                    filters_type_0.append(filters_type_0_item)

                return filters_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[AlertPreviewFiltersType0Item] | None | Unset, data)

        filters = _parse_filters(d.pop("filters", UNSET))

        def _parse_min_volume_column(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        min_volume_column = _parse_min_volume_column(d.pop("min_volume_column", UNSET))

        def _parse_min_volume(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        min_volume = _parse_min_volume(d.pop("min_volume", UNSET))

        def _parse_currency_column(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        currency_column = _parse_currency_column(d.pop("currency_column", UNSET))

        def _parse_query_params(data: object) -> AlertPreviewQueryParamsType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                query_params_type_0 = AlertPreviewQueryParamsType0.from_dict(data)

                return query_params_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(AlertPreviewQueryParamsType0 | None | Unset, data)

        query_params = _parse_query_params(d.pop("query_params", UNSET))

        name = d.pop("name", UNSET)

        label = d.pop("label", UNSET)

        def _parse_description(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        description = _parse_description(d.pop("description", UNSET))

        plugin_id = d.pop("plugin_id", UNSET)

        dataset = d.pop("dataset", UNSET)

        metric = d.pop("metric", UNSET)

        aggregation = d.pop("aggregation", UNSET)

        condition_type = d.pop("condition_type", UNSET)

        def _parse_threshold(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        threshold = _parse_threshold(d.pop("threshold", UNSET))

        compare_to = d.pop("compare_to", UNSET)

        scope = d.pop("scope", UNSET)

        def _parse_group_by(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        group_by = _parse_group_by(d.pop("group_by", UNSET))

        _scope_filters = d.pop("scope_filters", UNSET)
        scope_filters: AlertPreviewScopeFilters | Unset
        if isinstance(_scope_filters, Unset):
            scope_filters = UNSET
        else:
            scope_filters = AlertPreviewScopeFilters.from_dict(_scope_filters)

        check_frequency = d.pop("check_frequency", UNSET)

        check_period = d.pop("check_period", UNSET)

        cooldown_hours = d.pop("cooldown_hours", UNSET)

        min_baseline = d.pop("min_baseline", UNSET)

        notify_channels = cast(list[str], d.pop("notify_channels", UNSET))

        enabled = d.pop("enabled", UNSET)

        is_template = d.pop("is_template", UNSET)

        alert_preview = cls(
            source_id=source_id,
            table=table,
            date_column=date_column,
            value_kind=value_kind,
            denominator=denominator,
            denominator_aggregation=denominator_aggregation,
            group_by_columns=group_by_columns,
            filters=filters,
            min_volume_column=min_volume_column,
            min_volume=min_volume,
            currency_column=currency_column,
            query_params=query_params,
            name=name,
            label=label,
            description=description,
            plugin_id=plugin_id,
            dataset=dataset,
            metric=metric,
            aggregation=aggregation,
            condition_type=condition_type,
            threshold=threshold,
            compare_to=compare_to,
            scope=scope,
            group_by=group_by,
            scope_filters=scope_filters,
            check_frequency=check_frequency,
            check_period=check_period,
            cooldown_hours=cooldown_hours,
            min_baseline=min_baseline,
            notify_channels=notify_channels,
            enabled=enabled,
            is_template=is_template,
        )

        alert_preview.additional_properties = d
        return alert_preview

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
