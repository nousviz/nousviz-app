from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.catalog_plugin_summary import CatalogPluginSummary


T = TypeVar("T", bound="CatalogSummaryResponse")


@_attrs_define
class CatalogSummaryResponse:
    """GET /api/catalog — every installed plugin the caller can access.

    Attributes:
        scored_with (str): The SDK version this install scores with.
        plugins (list[CatalogPluginSummary]):
    """

    scored_with: str
    plugins: list[CatalogPluginSummary]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        scored_with = self.scored_with

        plugins = []
        for plugins_item_data in self.plugins:
            plugins_item = plugins_item_data.to_dict()
            plugins.append(plugins_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "scored_with": scored_with,
                "plugins": plugins,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_plugin_summary import CatalogPluginSummary

        d = dict(src_dict)
        scored_with = d.pop("scored_with")

        plugins = []
        _plugins = d.pop("plugins")
        for plugins_item_data in _plugins:
            plugins_item = CatalogPluginSummary.from_dict(plugins_item_data)

            plugins.append(plugins_item)

        catalog_summary_response = cls(
            scored_with=scored_with,
            plugins=plugins,
        )

        catalog_summary_response.additional_properties = d
        return catalog_summary_response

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
