from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="AlertEvaluationRow")


@_attrs_define
class AlertEvaluationRow:
    """
    Attributes:
        group (str):
        current_value (float):
        baseline (float):
        fired (bool):
        change_pct (float | None | Unset):
    """

    group: str
    current_value: float
    baseline: float
    fired: bool
    change_pct: float | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        group = self.group

        current_value = self.current_value

        baseline = self.baseline

        fired = self.fired

        change_pct: float | None | Unset
        if isinstance(self.change_pct, Unset):
            change_pct = UNSET
        else:
            change_pct = self.change_pct

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "group": group,
                "current_value": current_value,
                "baseline": baseline,
                "fired": fired,
            }
        )
        if change_pct is not UNSET:
            field_dict["change_pct"] = change_pct

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        group = d.pop("group")

        current_value = d.pop("current_value")

        baseline = d.pop("baseline")

        fired = d.pop("fired")

        def _parse_change_pct(data: object) -> float | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(float | None | Unset, data)

        change_pct = _parse_change_pct(d.pop("change_pct", UNSET))

        alert_evaluation_row = cls(
            group=group,
            current_value=current_value,
            baseline=baseline,
            fired=fired,
            change_pct=change_pct,
        )

        alert_evaluation_row.additional_properties = d
        return alert_evaluation_row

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
