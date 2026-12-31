from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_inquiries_response_200_inquiries_item import GetV1InquiriesResponse200InquiriesItem


T = TypeVar("T", bound="GetV1InquiriesResponse200")


@_attrs_define
class GetV1InquiriesResponse200:
    """
    Attributes:
        inquiries (list[GetV1InquiriesResponse200InquiriesItem] | Unset):
    """

    inquiries: list[GetV1InquiriesResponse200InquiriesItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        inquiries: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.inquiries, Unset):
            inquiries = []
            for inquiries_item_data in self.inquiries:
                inquiries_item = inquiries_item_data.to_dict()
                inquiries.append(inquiries_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if inquiries is not UNSET:
            field_dict["inquiries"] = inquiries

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_inquiries_response_200_inquiries_item import GetV1InquiriesResponse200InquiriesItem  # noqa: PLC0415

        d = dict(src_dict)
        _inquiries = d.pop("inquiries", UNSET)
        inquiries: list[GetV1InquiriesResponse200InquiriesItem] | Unset = UNSET
        if _inquiries is not UNSET:
            inquiries = []
            for inquiries_item_data in _inquiries:
                inquiries_item = GetV1InquiriesResponse200InquiriesItem.from_dict(inquiries_item_data)

                inquiries.append(inquiries_item)

        get_v1_inquiries_response_200 = cls(
            inquiries=inquiries,
        )

        get_v1_inquiries_response_200.additional_properties = d
        return get_v1_inquiries_response_200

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
