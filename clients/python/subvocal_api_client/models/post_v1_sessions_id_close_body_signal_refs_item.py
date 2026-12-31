from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PostV1SessionsIdCloseBodySignalRefsItem")


@_attrs_define
class PostV1SessionsIdCloseBodySignalRefsItem:
    """
    Attributes:
        ordinal (int):
        sha256 (str):
        window_start_ms (int):
        window_end_ms (int):
    """

    ordinal: int
    sha256: str
    window_start_ms: int
    window_end_ms: int
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        ordinal = self.ordinal

        sha256 = self.sha256

        window_start_ms = self.window_start_ms

        window_end_ms = self.window_end_ms

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "ordinal": ordinal,
                "sha256": sha256,
                "window_start_ms": window_start_ms,
                "window_end_ms": window_end_ms,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        ordinal = d.pop("ordinal")

        sha256 = d.pop("sha256")

        window_start_ms = d.pop("window_start_ms")

        window_end_ms = d.pop("window_end_ms")

        post_v1_sessions_id_close_body_signal_refs_item = cls(
            ordinal=ordinal,
            sha256=sha256,
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
        )

        post_v1_sessions_id_close_body_signal_refs_item.additional_properties = d
        return post_v1_sessions_id_close_body_signal_refs_item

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
