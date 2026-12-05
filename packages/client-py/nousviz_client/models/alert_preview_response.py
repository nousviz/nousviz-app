from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.alert_evaluation_row import AlertEvaluationRow


T = TypeVar("T", bound="AlertPreviewResponse")


@_attrs_define
class AlertPreviewResponse:
    """POST /api/alerts/preview — evaluate an unsaved alert. Nothing is sent or recorded.

    Attributes:
        status (str): 'ok' | 'no_data' | 'error'.
        engine (str):
        sql (str | Unset):  Default: ''.
        rows_checked (int | Unset):  Default: 0.
        elapsed_ms (int | Unset):  Default: 0.
        error (None | str | Unset):
        fired (bool | Unset):  Default: False.
        fired_count (int | Unset):  Default: 0.
        rows (list[AlertEvaluationRow] | Unset):
        period (list[str] | None | Unset): [start, end) of the checked period.
    """

    status: str
    engine: str
    sql: str | Unset = ""
    rows_checked: int | Unset = 0
    elapsed_ms: int | Unset = 0
    error: None | str | Unset = UNSET
    fired: bool | Unset = False
    fired_count: int | Unset = 0
    rows: list[AlertEvaluationRow] | Unset = UNSET
    period: list[str] | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        status = self.status

        engine = self.engine

        sql = self.sql

        rows_checked = self.rows_checked

        elapsed_ms = self.elapsed_ms

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        fired = self.fired

        fired_count = self.fired_count

        rows: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.rows, Unset):
            rows = []
            for rows_item_data in self.rows:
                rows_item = rows_item_data.to_dict()
                rows.append(rows_item)

        period: list[str] | None | Unset
        if isinstance(self.period, Unset):
            period = UNSET
        elif isinstance(self.period, list):
            period = self.period

        else:
            period = self.period

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "status": status,
                "engine": engine,
            }
        )
        if sql is not UNSET:
            field_dict["sql"] = sql
        if rows_checked is not UNSET:
            field_dict["rows_checked"] = rows_checked
        if elapsed_ms is not UNSET:
            field_dict["elapsed_ms"] = elapsed_ms
        if error is not UNSET:
            field_dict["error"] = error
        if fired is not UNSET:
            field_dict["fired"] = fired
        if fired_count is not UNSET:
            field_dict["fired_count"] = fired_count
        if rows is not UNSET:
            field_dict["rows"] = rows
        if period is not UNSET:
            field_dict["period"] = period

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.alert_evaluation_row import AlertEvaluationRow

        d = dict(src_dict)
        status = d.pop("status")

        engine = d.pop("engine")

        sql = d.pop("sql", UNSET)

        rows_checked = d.pop("rows_checked", UNSET)

        elapsed_ms = d.pop("elapsed_ms", UNSET)

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        fired = d.pop("fired", UNSET)

        fired_count = d.pop("fired_count", UNSET)

        _rows = d.pop("rows", UNSET)
        rows: list[AlertEvaluationRow] | Unset = UNSET
        if _rows is not UNSET:
            rows = []
            for rows_item_data in _rows:
                rows_item = AlertEvaluationRow.from_dict(rows_item_data)

                rows.append(rows_item)

        def _parse_period(data: object) -> list[str] | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, list):
                    raise TypeError()
                period_type_0 = cast(list[str], data)

                return period_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(list[str] | None | Unset, data)

        period = _parse_period(d.pop("period", UNSET))

        alert_preview_response = cls(
            status=status,
            engine=engine,
            sql=sql,
            rows_checked=rows_checked,
            elapsed_ms=elapsed_ms,
            error=error,
            fired=fired,
            fired_count=fired_count,
            rows=rows,
            period=period,
        )

        alert_preview_response.additional_properties = d
        return alert_preview_response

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
