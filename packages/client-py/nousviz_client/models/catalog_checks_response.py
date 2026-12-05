from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.catalog_checks_response_drift import CatalogChecksResponseDrift
    from ..models.catalog_checks_response_engines import CatalogChecksResponseEngines
    from ..models.catalog_data_test_result import CatalogDataTestResult


T = TypeVar("T", bound="CatalogChecksResponse")


@_attrs_define
class CatalogChecksResponse:
    """POST /api/catalog/plugins/{plugin_id}/test — "Test now".

    Attributes:
        plugin_id (str):
        ran_at (str):
        tests (list[CatalogDataTestResult]):
        passed (int):
        failed (int):
        not_run (int):
        engines (CatalogChecksResponseEngines | Unset): `ok`, or why an engine could not be reached.
        drift (CatalogChecksResponseDrift | Unset): `undescribed`, `missing_in_database` (as table.column) and
            `missing_tables`.
        not_checked (list[str] | Unset): Tables on an engine that could not be reached.
    """

    plugin_id: str
    ran_at: str
    tests: list[CatalogDataTestResult]
    passed: int
    failed: int
    not_run: int
    engines: CatalogChecksResponseEngines | Unset = UNSET
    drift: CatalogChecksResponseDrift | Unset = UNSET
    not_checked: list[str] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        plugin_id = self.plugin_id

        ran_at = self.ran_at

        tests = []
        for tests_item_data in self.tests:
            tests_item = tests_item_data.to_dict()
            tests.append(tests_item)

        passed = self.passed

        failed = self.failed

        not_run = self.not_run

        engines: dict[str, Any] | Unset = UNSET
        if not isinstance(self.engines, Unset):
            engines = self.engines.to_dict()

        drift: dict[str, Any] | Unset = UNSET
        if not isinstance(self.drift, Unset):
            drift = self.drift.to_dict()

        not_checked: list[str] | Unset = UNSET
        if not isinstance(self.not_checked, Unset):
            not_checked = self.not_checked

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "plugin_id": plugin_id,
                "ran_at": ran_at,
                "tests": tests,
                "passed": passed,
                "failed": failed,
                "not_run": not_run,
            }
        )
        if engines is not UNSET:
            field_dict["engines"] = engines
        if drift is not UNSET:
            field_dict["drift"] = drift
        if not_checked is not UNSET:
            field_dict["not_checked"] = not_checked

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.catalog_checks_response_drift import CatalogChecksResponseDrift
        from ..models.catalog_checks_response_engines import CatalogChecksResponseEngines
        from ..models.catalog_data_test_result import CatalogDataTestResult

        d = dict(src_dict)
        plugin_id = d.pop("plugin_id")

        ran_at = d.pop("ran_at")

        tests = []
        _tests = d.pop("tests")
        for tests_item_data in _tests:
            tests_item = CatalogDataTestResult.from_dict(tests_item_data)

            tests.append(tests_item)

        passed = d.pop("passed")

        failed = d.pop("failed")

        not_run = d.pop("not_run")

        _engines = d.pop("engines", UNSET)
        engines: CatalogChecksResponseEngines | Unset
        if isinstance(_engines, Unset):
            engines = UNSET
        else:
            engines = CatalogChecksResponseEngines.from_dict(_engines)

        _drift = d.pop("drift", UNSET)
        drift: CatalogChecksResponseDrift | Unset
        if isinstance(_drift, Unset):
            drift = UNSET
        else:
            drift = CatalogChecksResponseDrift.from_dict(_drift)

        not_checked = cast(list[str], d.pop("not_checked", UNSET))

        catalog_checks_response = cls(
            plugin_id=plugin_id,
            ran_at=ran_at,
            tests=tests,
            passed=passed,
            failed=failed,
            not_run=not_run,
            engines=engines,
            drift=drift,
            not_checked=not_checked,
        )

        catalog_checks_response.additional_properties = d
        return catalog_checks_response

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
