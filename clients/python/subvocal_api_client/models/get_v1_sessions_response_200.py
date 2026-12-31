from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_sessions_response_200_sessions_item import GetV1SessionsResponse200SessionsItem


T = TypeVar("T", bound="GetV1SessionsResponse200")


@_attrs_define
class GetV1SessionsResponse200:
    """
    Attributes:
        sessions (list[GetV1SessionsResponse200SessionsItem] | Unset):
    """

    sessions: list[GetV1SessionsResponse200SessionsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        sessions: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.sessions, Unset):
            sessions = []
            for sessions_item_data in self.sessions:
                sessions_item = sessions_item_data.to_dict()
                sessions.append(sessions_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if sessions is not UNSET:
            field_dict["sessions"] = sessions

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_sessions_response_200_sessions_item import GetV1SessionsResponse200SessionsItem  # noqa: PLC0415

        d = dict(src_dict)
        _sessions = d.pop("sessions", UNSET)
        sessions: list[GetV1SessionsResponse200SessionsItem] | Unset = UNSET
        if _sessions is not UNSET:
            sessions = []
            for sessions_item_data in _sessions:
                sessions_item = GetV1SessionsResponse200SessionsItem.from_dict(sessions_item_data)

                sessions.append(sessions_item)

        get_v1_sessions_response_200 = cls(
            sessions=sessions,
        )

        get_v1_sessions_response_200.additional_properties = d
        return get_v1_sessions_response_200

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
