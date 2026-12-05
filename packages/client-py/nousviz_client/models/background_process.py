from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="BackgroundProcess")


@_attrs_define
class BackgroundProcess:
    """One background process, as last reported in process_heartbeats.

    Attributes:
        process (str): 'scheduler' | 'jobs-worker' | 'alerts'.
        alive (bool): True iff it reported within threshold_seconds.
        threshold_seconds (int):
        reported (bool | Unset): False when the process has never written a heartbeat (it runs code from before v1.2.0,
            or has never run). Default: True.
        last_seen_at (None | str | Unset): ISO time of the last report. Null when it has never reported.
        age_seconds (int | None | Unset): Seconds since last_seen_at.
        started_at (None | str | Unset): ISO time the reporting process started.
        instance (None | str | Unset): host:pid of the reporting process. Only for callers with the system.logs
            permission.
    """

    process: str
    alive: bool
    threshold_seconds: int
    reported: bool | Unset = True
    last_seen_at: None | str | Unset = UNSET
    age_seconds: int | None | Unset = UNSET
    started_at: None | str | Unset = UNSET
    instance: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        process = self.process

        alive = self.alive

        threshold_seconds = self.threshold_seconds

        reported = self.reported

        last_seen_at: None | str | Unset
        if isinstance(self.last_seen_at, Unset):
            last_seen_at = UNSET
        else:
            last_seen_at = self.last_seen_at

        age_seconds: int | None | Unset
        if isinstance(self.age_seconds, Unset):
            age_seconds = UNSET
        else:
            age_seconds = self.age_seconds

        started_at: None | str | Unset
        if isinstance(self.started_at, Unset):
            started_at = UNSET
        else:
            started_at = self.started_at

        instance: None | str | Unset
        if isinstance(self.instance, Unset):
            instance = UNSET
        else:
            instance = self.instance

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "process": process,
                "alive": alive,
                "threshold_seconds": threshold_seconds,
            }
        )
        if reported is not UNSET:
            field_dict["reported"] = reported
        if last_seen_at is not UNSET:
            field_dict["last_seen_at"] = last_seen_at
        if age_seconds is not UNSET:
            field_dict["age_seconds"] = age_seconds
        if started_at is not UNSET:
            field_dict["started_at"] = started_at
        if instance is not UNSET:
            field_dict["instance"] = instance

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        process = d.pop("process")

        alive = d.pop("alive")

        threshold_seconds = d.pop("threshold_seconds")

        reported = d.pop("reported", UNSET)

        def _parse_last_seen_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        last_seen_at = _parse_last_seen_at(d.pop("last_seen_at", UNSET))

        def _parse_age_seconds(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        age_seconds = _parse_age_seconds(d.pop("age_seconds", UNSET))

        def _parse_started_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        started_at = _parse_started_at(d.pop("started_at", UNSET))

        def _parse_instance(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        instance = _parse_instance(d.pop("instance", UNSET))

        background_process = cls(
            process=process,
            alive=alive,
            threshold_seconds=threshold_seconds,
            reported=reported,
            last_seen_at=last_seen_at,
            age_seconds=age_seconds,
            started_at=started_at,
            instance=instance,
        )

        background_process.additional_properties = d
        return background_process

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
