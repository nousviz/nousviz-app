from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.alert_query_entry_default_condition import AlertQueryEntryDefaultCondition
    from ..models.alert_query_entry_params import AlertQueryEntryParams


T = TypeVar("T", bound="AlertQueryEntry")


@_attrs_define
class AlertQueryEntry:
    """A ready-made alert from a plugin's alerts.yaml.

    Attributes:
        id (str):
        query_id (str):
        plugin_id (str):
        label (str):
        engine (str):
        description (str | Unset):  Default: ''.
        params (AlertQueryEntryParams | Unset):
        default_condition (AlertQueryEntryDefaultCondition | Unset):
        default_period (str | Unset):  Default: 'yesterday'.
        value_label (str | Unset):  Default: ''.
        sql (str | Unset):  Default: ''.
        available (bool | Unset):  Default: True.
        unavailable_reason (None | str | Unset):
        error (None | str | Unset):
    """

    id: str
    query_id: str
    plugin_id: str
    label: str
    engine: str
    description: str | Unset = ""
    params: AlertQueryEntryParams | Unset = UNSET
    default_condition: AlertQueryEntryDefaultCondition | Unset = UNSET
    default_period: str | Unset = "yesterday"
    value_label: str | Unset = ""
    sql: str | Unset = ""
    available: bool | Unset = True
    unavailable_reason: None | str | Unset = UNSET
    error: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        id = self.id

        query_id = self.query_id

        plugin_id = self.plugin_id

        label = self.label

        engine = self.engine

        description = self.description

        params: dict[str, Any] | Unset = UNSET
        if not isinstance(self.params, Unset):
            params = self.params.to_dict()

        default_condition: dict[str, Any] | Unset = UNSET
        if not isinstance(self.default_condition, Unset):
            default_condition = self.default_condition.to_dict()

        default_period = self.default_period

        value_label = self.value_label

        sql = self.sql

        available = self.available

        unavailable_reason: None | str | Unset
        if isinstance(self.unavailable_reason, Unset):
            unavailable_reason = UNSET
        else:
            unavailable_reason = self.unavailable_reason

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "id": id,
                "query_id": query_id,
                "plugin_id": plugin_id,
                "label": label,
                "engine": engine,
            }
        )
        if description is not UNSET:
            field_dict["description"] = description
        if params is not UNSET:
            field_dict["params"] = params
        if default_condition is not UNSET:
            field_dict["default_condition"] = default_condition
        if default_period is not UNSET:
            field_dict["default_period"] = default_period
        if value_label is not UNSET:
            field_dict["value_label"] = value_label
        if sql is not UNSET:
            field_dict["sql"] = sql
        if available is not UNSET:
            field_dict["available"] = available
        if unavailable_reason is not UNSET:
            field_dict["unavailable_reason"] = unavailable_reason
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.alert_query_entry_default_condition import AlertQueryEntryDefaultCondition
        from ..models.alert_query_entry_params import AlertQueryEntryParams

        d = dict(src_dict)
        id = d.pop("id")

        query_id = d.pop("query_id")

        plugin_id = d.pop("plugin_id")

        label = d.pop("label")

        engine = d.pop("engine")

        description = d.pop("description", UNSET)

        _params = d.pop("params", UNSET)
        params: AlertQueryEntryParams | Unset
        if isinstance(_params, Unset):
            params = UNSET
        else:
            params = AlertQueryEntryParams.from_dict(_params)

        _default_condition = d.pop("default_condition", UNSET)
        default_condition: AlertQueryEntryDefaultCondition | Unset
        if isinstance(_default_condition, Unset):
            default_condition = UNSET
        else:
            default_condition = AlertQueryEntryDefaultCondition.from_dict(_default_condition)

        default_period = d.pop("default_period", UNSET)

        value_label = d.pop("value_label", UNSET)

        sql = d.pop("sql", UNSET)

        available = d.pop("available", UNSET)

        def _parse_unavailable_reason(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        unavailable_reason = _parse_unavailable_reason(d.pop("unavailable_reason", UNSET))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        alert_query_entry = cls(
            id=id,
            query_id=query_id,
            plugin_id=plugin_id,
            label=label,
            engine=engine,
            description=description,
            params=params,
            default_condition=default_condition,
            default_period=default_period,
            value_label=value_label,
            sql=sql,
            available=available,
            unavailable_reason=unavailable_reason,
            error=error,
        )

        alert_query_entry.additional_properties = d
        return alert_query_entry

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
