from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.alert_source_column import AlertSourceColumn


T = TypeVar("T", bound="AlertSourceColumnsResponse")


@_attrs_define
class AlertSourceColumnsResponse:
    """GET /api/alerts/sources/columns — the real columns of a source table.

    Attributes:
        source_id (str):
        engine (str):
        table (str):
        columns (list[AlertSourceColumn]):
        database (None | str | Unset):
        table_engine (None | str | Unset): e.g. ReplacingMergeTree (read with FINAL).
        suggested_date_column (None | str | Unset):
        suggested_currency_column (None | str | Unset):
    """

    source_id: str
    engine: str
    table: str
    columns: list[AlertSourceColumn]
    database: None | str | Unset = UNSET
    table_engine: None | str | Unset = UNSET
    suggested_date_column: None | str | Unset = UNSET
    suggested_currency_column: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        source_id = self.source_id

        engine = self.engine

        table = self.table

        columns = []
        for columns_item_data in self.columns:
            columns_item = columns_item_data.to_dict()
            columns.append(columns_item)

        database: None | str | Unset
        if isinstance(self.database, Unset):
            database = UNSET
        else:
            database = self.database

        table_engine: None | str | Unset
        if isinstance(self.table_engine, Unset):
            table_engine = UNSET
        else:
            table_engine = self.table_engine

        suggested_date_column: None | str | Unset
        if isinstance(self.suggested_date_column, Unset):
            suggested_date_column = UNSET
        else:
            suggested_date_column = self.suggested_date_column

        suggested_currency_column: None | str | Unset
        if isinstance(self.suggested_currency_column, Unset):
            suggested_currency_column = UNSET
        else:
            suggested_currency_column = self.suggested_currency_column

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "source_id": source_id,
                "engine": engine,
                "table": table,
                "columns": columns,
            }
        )
        if database is not UNSET:
            field_dict["database"] = database
        if table_engine is not UNSET:
            field_dict["table_engine"] = table_engine
        if suggested_date_column is not UNSET:
            field_dict["suggested_date_column"] = suggested_date_column
        if suggested_currency_column is not UNSET:
            field_dict["suggested_currency_column"] = suggested_currency_column

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.alert_source_column import AlertSourceColumn

        d = dict(src_dict)
        source_id = d.pop("source_id")

        engine = d.pop("engine")

        table = d.pop("table")

        columns = []
        _columns = d.pop("columns")
        for columns_item_data in _columns:
            columns_item = AlertSourceColumn.from_dict(columns_item_data)

            columns.append(columns_item)

        def _parse_database(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        database = _parse_database(d.pop("database", UNSET))

        def _parse_table_engine(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        table_engine = _parse_table_engine(d.pop("table_engine", UNSET))

        def _parse_suggested_date_column(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        suggested_date_column = _parse_suggested_date_column(d.pop("suggested_date_column", UNSET))

        def _parse_suggested_currency_column(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        suggested_currency_column = _parse_suggested_currency_column(d.pop("suggested_currency_column", UNSET))

        alert_source_columns_response = cls(
            source_id=source_id,
            engine=engine,
            table=table,
            columns=columns,
            database=database,
            table_engine=table_engine,
            suggested_date_column=suggested_date_column,
            suggested_currency_column=suggested_currency_column,
        )

        alert_source_columns_response.additional_properties = d
        return alert_source_columns_response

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
