from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_metrics_response_200_counters import GetV1MetricsResponse200Counters


T = TypeVar("T", bound="GetV1MetricsResponse200")


@_attrs_define
class GetV1MetricsResponse200:
    """
    Attributes:
        uptime_s (float | Unset):
        counters (GetV1MetricsResponse200Counters | Unset):
    """

    uptime_s: float | Unset = UNSET
    counters: GetV1MetricsResponse200Counters | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        uptime_s = self.uptime_s

        counters: dict[str, Any] | Unset = UNSET
        if not isinstance(self.counters, Unset):
            counters = self.counters.to_dict()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if uptime_s is not UNSET:
            field_dict["uptime_s"] = uptime_s
        if counters is not UNSET:
            field_dict["counters"] = counters

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_metrics_response_200_counters import GetV1MetricsResponse200Counters  # noqa: PLC0415

        d = dict(src_dict)
        uptime_s = d.pop("uptime_s", UNSET)

        _counters = d.pop("counters", UNSET)
        counters: GetV1MetricsResponse200Counters | Unset
        if isinstance(_counters, Unset):
            counters = UNSET
        else:
            counters = GetV1MetricsResponse200Counters.from_dict(_counters)

        get_v1_metrics_response_200 = cls(
            uptime_s=uptime_s,
            counters=counters,
        )

        get_v1_metrics_response_200.additional_properties = d
        return get_v1_metrics_response_200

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
