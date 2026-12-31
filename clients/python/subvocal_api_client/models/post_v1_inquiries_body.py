from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostV1InquiriesBody")


@_attrs_define
class PostV1InquiriesBody:
    """
    Attributes:
        name (str):
        email (str):
        interest (str):
        organization (str | Unset):
        message (str | Unset):
    """

    name: str
    email: str
    interest: str
    organization: str | Unset = UNSET
    message: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        name = self.name

        email = self.email

        interest = self.interest

        organization = self.organization

        message = self.message

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "name": name,
                "email": email,
                "interest": interest,
            }
        )
        if organization is not UNSET:
            field_dict["organization"] = organization
        if message is not UNSET:
            field_dict["message"] = message

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        name = d.pop("name")

        email = d.pop("email")

        interest = d.pop("interest")

        organization = d.pop("organization", UNSET)

        message = d.pop("message", UNSET)

        post_v1_inquiries_body = cls(
            name=name,
            email=email,
            interest=interest,
            organization=organization,
            message=message,
        )

        post_v1_inquiries_body.additional_properties = d
        return post_v1_inquiries_body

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
