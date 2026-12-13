from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.background_process import BackgroundProcess


T = TypeVar("T", bound="BackgroundStatusResponse")


@_attrs_define
class BackgroundStatusResponse:
    """GET /api/health/background — are the scheduler, the jobs worker and
    the alert runner running, and is anything waiting for them?

        Attributes:
            ok (bool): False when the scheduler or the jobs worker has stopped reporting: nothing syncs.
            known (bool): False when this database has no process_heartbeats table yet. Treat every flag as unknown and show
                no warning.
            scheduler_alive (bool):
            worker_alive (bool):
            alerts_alive (bool):
            queued (int): Runs waiting in the queue.
            processes (list[BackgroundProcess]):
            checked_at (str): When this answer was computed. It is cached for 30 seconds.
            alerts_down (bool | Unset): True when the alert runner reported once and has not run for 2 hours: no alert is
                sent. Does not change `ok`. Default: False.
            alerts_stopped_at (None | str | Unset): ISO time the alert runner last ran, when alerts_down.
            alerts_stopped_for_seconds (int | None | Unset):
            down (list[str] | Unset): Required processes that reported once and have stopped.
            not_reporting (list[str] | Unset): Required processes that have never reported. Not counted in `ok`: restart
                them so they run this version.
            stopped_at (None | str | Unset): ISO time the processes in `down` were last seen. Null when ok, or when one of
                them has never reported.
            stopped_for_seconds (int | None | Unset):
            oldest_queued_seconds (int | None | Unset): How long the oldest queued run has waited. Null when none is queued.
    """

    ok: bool
    known: bool
    scheduler_alive: bool
    worker_alive: bool
    alerts_alive: bool
    queued: int
    processes: list[BackgroundProcess]
    checked_at: str
    alerts_down: bool | Unset = False
    alerts_stopped_at: None | str | Unset = UNSET
    alerts_stopped_for_seconds: int | None | Unset = UNSET
    down: list[str] | Unset = UNSET
    not_reporting: list[str] | Unset = UNSET
    stopped_at: None | str | Unset = UNSET
    stopped_for_seconds: int | None | Unset = UNSET
    oldest_queued_seconds: int | None | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ok = self.ok

        known = self.known

        scheduler_alive = self.scheduler_alive

        worker_alive = self.worker_alive

        alerts_alive = self.alerts_alive

        queued = self.queued

        processes = []
        for processes_item_data in self.processes:
            processes_item = processes_item_data.to_dict()
            processes.append(processes_item)

        checked_at = self.checked_at

        alerts_down = self.alerts_down

        alerts_stopped_at: None | str | Unset
        if isinstance(self.alerts_stopped_at, Unset):
            alerts_stopped_at = UNSET
        else:
            alerts_stopped_at = self.alerts_stopped_at

        alerts_stopped_for_seconds: int | None | Unset
        if isinstance(self.alerts_stopped_for_seconds, Unset):
            alerts_stopped_for_seconds = UNSET
        else:
            alerts_stopped_for_seconds = self.alerts_stopped_for_seconds

        down: list[str] | Unset = UNSET
        if not isinstance(self.down, Unset):
            down = self.down

        not_reporting: list[str] | Unset = UNSET
        if not isinstance(self.not_reporting, Unset):
            not_reporting = self.not_reporting

        stopped_at: None | str | Unset
        if isinstance(self.stopped_at, Unset):
            stopped_at = UNSET
        else:
            stopped_at = self.stopped_at

        stopped_for_seconds: int | None | Unset
        if isinstance(self.stopped_for_seconds, Unset):
            stopped_for_seconds = UNSET
        else:
            stopped_for_seconds = self.stopped_for_seconds

        oldest_queued_seconds: int | None | Unset
        if isinstance(self.oldest_queued_seconds, Unset):
            oldest_queued_seconds = UNSET
        else:
            oldest_queued_seconds = self.oldest_queued_seconds

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ok": ok,
                "known": known,
                "scheduler_alive": scheduler_alive,
                "worker_alive": worker_alive,
                "alerts_alive": alerts_alive,
                "queued": queued,
                "processes": processes,
                "checked_at": checked_at,
            }
        )
        if alerts_down is not UNSET:
            field_dict["alerts_down"] = alerts_down
        if alerts_stopped_at is not UNSET:
            field_dict["alerts_stopped_at"] = alerts_stopped_at
        if alerts_stopped_for_seconds is not UNSET:
            field_dict["alerts_stopped_for_seconds"] = alerts_stopped_for_seconds
        if down is not UNSET:
            field_dict["down"] = down
        if not_reporting is not UNSET:
            field_dict["not_reporting"] = not_reporting
        if stopped_at is not UNSET:
            field_dict["stopped_at"] = stopped_at
        if stopped_for_seconds is not UNSET:
            field_dict["stopped_for_seconds"] = stopped_for_seconds
        if oldest_queued_seconds is not UNSET:
            field_dict["oldest_queued_seconds"] = oldest_queued_seconds

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.background_process import BackgroundProcess

        d = dict(src_dict)
        ok = d.pop("ok")

        known = d.pop("known")

        scheduler_alive = d.pop("scheduler_alive")

        worker_alive = d.pop("worker_alive")

        alerts_alive = d.pop("alerts_alive")

        queued = d.pop("queued")

        processes = []
        _processes = d.pop("processes")
        for processes_item_data in _processes:
            processes_item = BackgroundProcess.from_dict(processes_item_data)

            processes.append(processes_item)

        checked_at = d.pop("checked_at")

        alerts_down = d.pop("alerts_down", UNSET)

        def _parse_alerts_stopped_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        alerts_stopped_at = _parse_alerts_stopped_at(d.pop("alerts_stopped_at", UNSET))

        def _parse_alerts_stopped_for_seconds(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        alerts_stopped_for_seconds = _parse_alerts_stopped_for_seconds(d.pop("alerts_stopped_for_seconds", UNSET))

        down = cast(list[str], d.pop("down", UNSET))

        not_reporting = cast(list[str], d.pop("not_reporting", UNSET))

        def _parse_stopped_at(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        stopped_at = _parse_stopped_at(d.pop("stopped_at", UNSET))

        def _parse_stopped_for_seconds(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        stopped_for_seconds = _parse_stopped_for_seconds(d.pop("stopped_for_seconds", UNSET))

        def _parse_oldest_queued_seconds(data: object) -> int | None | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(int | None | Unset, data)

        oldest_queued_seconds = _parse_oldest_queued_seconds(d.pop("oldest_queued_seconds", UNSET))

        background_status_response = cls(
            ok=ok,
            known=known,
            scheduler_alive=scheduler_alive,
            worker_alive=worker_alive,
            alerts_alive=alerts_alive,
            queued=queued,
            processes=processes,
            checked_at=checked_at,
            alerts_down=alerts_down,
            alerts_stopped_at=alerts_stopped_at,
            alerts_stopped_for_seconds=alerts_stopped_for_seconds,
            down=down,
            not_reporting=not_reporting,
            stopped_at=stopped_at,
            stopped_for_seconds=stopped_for_seconds,
            oldest_queued_seconds=oldest_queued_seconds,
        )

        background_status_response.additional_properties = d
        return background_status_response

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
