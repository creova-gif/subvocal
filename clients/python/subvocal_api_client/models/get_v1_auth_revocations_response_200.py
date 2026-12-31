from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_auth_revocations_response_200_revocations_item import (
        GetV1AuthRevocationsResponse200RevocationsItem,
    )


T = TypeVar("T", bound="GetV1AuthRevocationsResponse200")


@_attrs_define
class GetV1AuthRevocationsResponse200:
    """
    Attributes:
        revocations (list[GetV1AuthRevocationsResponse200RevocationsItem] | Unset):
    """

    revocations: list[GetV1AuthRevocationsResponse200RevocationsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        revocations: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.revocations, Unset):
            revocations = []
            for revocations_item_data in self.revocations:
                revocations_item = revocations_item_data.to_dict()
                revocations.append(revocations_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if revocations is not UNSET:
            field_dict["revocations"] = revocations

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_auth_revocations_response_200_revocations_item import (
            GetV1AuthRevocationsResponse200RevocationsItem,  # noqa: PLC0415
        )

        d = dict(src_dict)
        _revocations = d.pop("revocations", UNSET)
        revocations: list[GetV1AuthRevocationsResponse200RevocationsItem] | Unset = UNSET
        if _revocations is not UNSET:
            revocations = []
            for revocations_item_data in _revocations:
                revocations_item = GetV1AuthRevocationsResponse200RevocationsItem.from_dict(revocations_item_data)

                revocations.append(revocations_item)

        get_v1_auth_revocations_response_200 = cls(
            revocations=revocations,
        )

        get_v1_auth_revocations_response_200.additional_properties = d
        return get_v1_auth_revocations_response_200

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
