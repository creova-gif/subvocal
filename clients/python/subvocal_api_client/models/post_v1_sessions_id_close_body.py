from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

if TYPE_CHECKING:
    from ..models.post_v1_sessions_id_close_body_signal_refs_item import PostV1SessionsIdCloseBodySignalRefsItem


T = TypeVar("T", bound="PostV1SessionsIdCloseBody")


@_attrs_define
class PostV1SessionsIdCloseBody:
    """
    Attributes:
        closed_at (datetime.datetime):
        signal_refs (list[PostV1SessionsIdCloseBodySignalRefsItem]):
    """

    closed_at: datetime.datetime
    signal_refs: list[PostV1SessionsIdCloseBodySignalRefsItem]
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        closed_at = self.closed_at.isoformat()

        signal_refs = []
        for signal_refs_item_data in self.signal_refs:
            signal_refs_item = signal_refs_item_data.to_dict()
            signal_refs.append(signal_refs_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "closed_at": closed_at,
                "signal_refs": signal_refs,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.post_v1_sessions_id_close_body_signal_refs_item import PostV1SessionsIdCloseBodySignalRefsItem  # noqa: PLC0415

        d = dict(src_dict)
        closed_at = datetime.datetime.fromisoformat(d.pop("closed_at"))

        signal_refs = []
        _signal_refs = d.pop("signal_refs")
        for signal_refs_item_data in _signal_refs:
            signal_refs_item = PostV1SessionsIdCloseBodySignalRefsItem.from_dict(signal_refs_item_data)

            signal_refs.append(signal_refs_item)

        post_v1_sessions_id_close_body = cls(
            closed_at=closed_at,
            signal_refs=signal_refs,
        )

        post_v1_sessions_id_close_body.additional_properties = d
        return post_v1_sessions_id_close_body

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
