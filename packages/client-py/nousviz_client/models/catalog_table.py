from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_column import CatalogColumn
    from ..models.catalog_table_freshness_type_0 import CatalogTableFreshnessType0


T = TypeVar("T", bound="CatalogTable")


@_attrs_define
class CatalogTable:
    """A single discovered table — output of `catalog.Table.to_dict()`.

    Attributes:
        name (str):
        plugin_id (str):
        table_type (None | str | Unset): 'BASE TABLE' | 'VIEW'.
        row_count_estimate (int | None | Unset):
        label (None | str | Unset): Display name, from the plugin's files (P233).
        description (None | str | Unset): What the table holds and how to read it.
        grain (None | str | Unset): What one row is.
        semantic_type (None | str | Unset): `fact`, `dimension`, …
        freshness (CatalogTableFreshnessType0 | None | Unset): `updates`, `lag`, `partial_latest`.
        freshness_note (None | str | Unset): The freshness in words.
        columns (list[CatalogColumn] | Unset): Column metadata from information_schema, ordered by ordinal_position.
    """

    name: str
    plugin_id: str
    table_type: None | str | Unset = UNSET
    row_count_estimate: int | None | Unset = UNSET
    label: None | str | Unset = UNSET
    description: None | str | Unset = UNSET
    grain: None | str | Unset = UNSET
    semantic_type: None | str | Unset = UNSET
    freshness: CatalogTableFreshnessType0 | None | Unset = UNSET
    freshness_note: None | str | Unset = UNSET
    columns: list[CatalogColumn] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        from ..models.catalog_table_freshness_type_0 import CatalogTableFreshnessType0

        name = self.name

        plugin_id = self.plugin_id

        table_type: None | str | Unset
        if isinstance(self.table_type, Unset):
            table_type = UNSET
        else:
            table_type = self.table_type

        row_count_estimate: int | None | Unset
        if isinstance(self.row_count_estimate, Unset):
            row_count_estimate = UNSET
        else:
            row_count_estimate = self.row_count_estimate

        label: None | str | Unset
        if isinstance(self.label, Unset):
            label = UNSET
        else:
            label = self.label

        description: None | str | Unset
        if isinstance(self.description, Unset):
            description = UNSET
        else:
            description = self.description

        grain: None | str | Unset
        if isinstance(self.grain, Unset):
            grain = UNSET
        else:
            grain = self.grain

        semantic_type: None | str | Unset
        if isinstance(self.semantic_type, Unset):
            semantic_type = UNSET
        else:
            semantic_type = self.semantic_type

        freshness: dict[str, Any] | None | Unset
        if isinstance(self.freshness, Unset):
            freshness = UNSET
        elif isinstance(self.freshness, CatalogTableFreshnessType0):
            freshness = self.freshness.to_dict()
        else:
            freshness = self.freshness

        freshness_note: None | str | Unset
        if isinstance(self.freshness_note, Unset):
            freshness_note = UNSET
        else:
            freshness_note = self.freshness_note

        columns: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.columns, Unset):
            columns = []
            for columns_item_data in self.columns:
                columns_item = columns_item_data.to_dict()
                columns.append(columns_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "plugin_id": plugin_id,
            }
        )
        if table_type is not UNSET:
            field_dict["table_type"] = table_type
        if row_count_estimate is not UNSET:
            field_dict["row_count_estimate"] = row_count_estimate
        if label is not UNSET:
            field_dict["label"] = label
        if description is not UNSET:
            field_dict["description"] = description
        if grain is not UNSET:
            field_dict["grain"] = grain
        if semantic_type is not UNSET:
            field_dict["semantic_type"] = semantic_type
        if freshness is not UNSET:
            field_dict["freshness"] = freshness
        if freshness_note is not UNSET:
            field_dict["freshness_note"] = freshness_note
        if columns is not UNSET:
            field_dict["columns"] = columns

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_column import CatalogColumn
        from ..models.catalog_table_freshness_type_0 import CatalogTableFreshnessType0

        d = dict(src_dict)
        name = d.pop("name")

        plugin_id = d.pop("plugin_id")

        def _parse_table_type(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        table_type = _parse_table_type(d.pop("table_type", UNSET))

        def _parse_row_count_estimate(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        row_count_estimate = _parse_row_count_estimate(d.pop("row_count_estimate", UNSET))

        def _parse_label(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        label = _parse_label(d.pop("label", UNSET))

        def _parse_description(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        description = _parse_description(d.pop("description", UNSET))

        def _parse_grain(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        grain = _parse_grain(d.pop("grain", UNSET))

        def _parse_semantic_type(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        semantic_type = _parse_semantic_type(d.pop("semantic_type", UNSET))

        def _parse_freshness(data: object) -> CatalogTableFreshnessType0 | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            try:
                if not isinstance(data, dict):
                    raise TypeError()
                freshness_type_0 = CatalogTableFreshnessType0.from_dict(data)

                return freshness_type_0
            except (TypeError, ValueError, AttributeError, KeyError):
                pass
            return cast(CatalogTableFreshnessType0 | None | Unset, data)

        freshness = _parse_freshness(d.pop("freshness", UNSET))

        def _parse_freshness_note(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        freshness_note = _parse_freshness_note(d.pop("freshness_note", UNSET))

        _columns = d.pop("columns", UNSET)
        columns: list[CatalogColumn] | Unset = UNSET
        if _columns is not UNSET:
            columns = []
            for columns_item_data in _columns:
                columns_item = CatalogColumn.from_dict(columns_item_data)

                columns.append(columns_item)

        catalog_table = cls(
            name=name,
            plugin_id=plugin_id,
            table_type=table_type,
            row_count_estimate=row_count_estimate,
            label=label,
            description=description,
            grain=grain,
            semantic_type=semantic_type,
            freshness=freshness,
            freshness_note=freshness_note,
            columns=columns,
        )

        catalog_table.additional_properties = d
        return catalog_table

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
