from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_lexicons_response_200_lexicons_item import GetV1LexiconsResponse200LexiconsItem


T = TypeVar("T", bound="GetV1LexiconsResponse200")


@_attrs_define
class GetV1LexiconsResponse200:
    """
    Attributes:
        lexicons (list[GetV1LexiconsResponse200LexiconsItem] | Unset):
    """

    lexicons: list[GetV1LexiconsResponse200LexiconsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        lexicons: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.lexicons, Unset):
            lexicons = []
            for lexicons_item_data in self.lexicons:
                lexicons_item = lexicons_item_data.to_dict()
                lexicons.append(lexicons_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if lexicons is not UNSET:
            field_dict["lexicons"] = lexicons

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_lexicons_response_200_lexicons_item import GetV1LexiconsResponse200LexiconsItem  # noqa: PLC0415

        d = dict(src_dict)
        _lexicons = d.pop("lexicons", UNSET)
        lexicons: list[GetV1LexiconsResponse200LexiconsItem] | Unset = UNSET
        if _lexicons is not UNSET:
            lexicons = []
            for lexicons_item_data in _lexicons:
                lexicons_item = GetV1LexiconsResponse200LexiconsItem.from_dict(lexicons_item_data)

                lexicons.append(lexicons_item)

        get_v1_lexicons_response_200 = cls(
            lexicons=lexicons,
        )

        get_v1_lexicons_response_200.additional_properties = d
        return get_v1_lexicons_response_200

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
