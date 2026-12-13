from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="HealthResponseRuntime")


@_attrs_define
class HealthResponseRuntime:
    """Runtime check blocks. Contains 'sdk' with shape {status, version, import_error?, requires_core?, core_problem?}.
    'requires_core' is the oldest core the installed SDK works with; 'core_problem' is set when this core is older. Also
    'background' with shape {ok} (B350): false when the scheduler or the jobs worker is not running. This endpoint needs
    no sign-in, so the detail is on GET /api/health/background.

    """

    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        health_response_runtime = cls()

        health_response_runtime.additional_properties = d
        return health_response_runtime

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
