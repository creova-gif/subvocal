from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_audit_response_200_events_item import GetV1AuditResponse200EventsItem


T = TypeVar("T", bound="GetV1AuditResponse200")


@_attrs_define
class GetV1AuditResponse200:
    """
    Attributes:
        events (list[GetV1AuditResponse200EventsItem] | Unset):
        verified (bool | Unset):
        head (None | str | Unset):
    """

    events: list[GetV1AuditResponse200EventsItem] | Unset = UNSET
    verified: bool | Unset = UNSET
    head: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        events: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.events, Unset):
            events = []
            for events_item_data in self.events:
                events_item = events_item_data.to_dict()
                events.append(events_item)

        verified = self.verified

        head: None | str | Unset
        if isinstance(self.head, Unset):
            head = UNSET
        else:
            head = self.head

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if events is not UNSET:
            field_dict["events"] = events
        if verified is not UNSET:
            field_dict["verified"] = verified
        if head is not UNSET:
            field_dict["head"] = head

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_audit_response_200_events_item import GetV1AuditResponse200EventsItem  # noqa: PLC0415

        d = dict(src_dict)
        _events = d.pop("events", UNSET)
        events: list[GetV1AuditResponse200EventsItem] | Unset = UNSET
        if _events is not UNSET:
            events = []
            for events_item_data in _events:
                events_item = GetV1AuditResponse200EventsItem.from_dict(events_item_data)

                events.append(events_item)

        verified = d.pop("verified", UNSET)

        def _parse_head(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        head = _parse_head(d.pop("head", UNSET))

        get_v1_audit_response_200 = cls(
            events=events,
            verified=verified,
            head=head,
        )

        get_v1_audit_response_200.additional_properties = d
        return get_v1_audit_response_200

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
