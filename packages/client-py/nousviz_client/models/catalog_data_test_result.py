from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="CatalogDataTestResult")


@_attrs_define
class CatalogDataTestResult:
    """
    Attributes:
        table (str):
        test (str):
        db (None | str | Unset):
        passed (bool | None | Unset): Null when the test could not run.
        failing_rows (int | None | Unset):
        error (None | str | Unset):
    """

    table: str
    test: str
    db: None | str | Unset = UNSET
    passed: bool | None | Unset = UNSET
    failing_rows: int | None | Unset = UNSET
    error: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        table = self.table

        test = self.test

        db: None | str | Unset
        if isinstance(self.db, Unset):
            db = UNSET
        else:
            db = self.db

        passed: bool | None | Unset
        if isinstance(self.passed, Unset):
            passed = UNSET
        else:
            passed = self.passed

        failing_rows: int | None | Unset
        if isinstance(self.failing_rows, Unset):
            failing_rows = UNSET
        else:
            failing_rows = self.failing_rows

        error: None | str | Unset
        if isinstance(self.error, Unset):
            error = UNSET
        else:
            error = self.error

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "table": table,
                "test": test,
            }
        )
        if db is not UNSET:
            field_dict["db"] = db
        if passed is not UNSET:
            field_dict["passed"] = passed
        if failing_rows is not UNSET:
            field_dict["failing_rows"] = failing_rows
        if error is not UNSET:
            field_dict["error"] = error

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        table = d.pop("table")

        test = d.pop("test")

        def _parse_db(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        db = _parse_db(d.pop("db", UNSET))

        def _parse_passed(data: object) -> bool | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(bool | None | Unset, data)

        passed = _parse_passed(d.pop("passed", UNSET))

        def _parse_failing_rows(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        failing_rows = _parse_failing_rows(d.pop("failing_rows", UNSET))

        def _parse_error(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        error = _parse_error(d.pop("error", UNSET))

        catalog_data_test_result = cls(
            table=table,
            test=test,
            db=db,
            passed=passed,
            failing_rows=failing_rows,
            error=error,
        )

        catalog_data_test_result.additional_properties = d
        return catalog_data_test_result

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
