from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.post_v1_packs_install_body_pack import PostV1PacksInstallBodyPack


T = TypeVar("T", bound="PostV1PacksInstallBody")


@_attrs_define
class PostV1PacksInstallBody:
    """
    Attributes:
        pack (PostV1PacksInstallBodyPack | Unset):
        license_ (str | Unset):
    """

    pack: PostV1PacksInstallBodyPack | Unset = UNSET
    license_: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        pack: dict[str, Any] | Unset = UNSET
        if not isinstance(self.pack, Unset):
            pack = self.pack.to_dict()

        license_ = self.license_

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if pack is not UNSET:
            field_dict["pack"] = pack
        if license_ is not UNSET:
            field_dict["license"] = license_

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.post_v1_packs_install_body_pack import PostV1PacksInstallBodyPack  # noqa: PLC0415

        d = dict(src_dict)
        _pack = d.pop("pack", UNSET)
        pack: PostV1PacksInstallBodyPack | Unset
        if isinstance(_pack, Unset):
            pack = UNSET
        else:
            pack = PostV1PacksInstallBodyPack.from_dict(_pack)

        license_ = d.pop("license", UNSET)

        post_v1_packs_install_body = cls(
            pack=pack,
            license_=license_,
        )

        post_v1_packs_install_body.additional_properties = d
        return post_v1_packs_install_body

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
