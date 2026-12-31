from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="PostV1AuthRevocationsResponse201")


@_attrs_define
class PostV1AuthRevocationsResponse201:
    """
    Attributes:
        token_sha256 (str | Unset):
        actor (str | Unset):
        revoked_at (str | Unset):
    """

    token_sha256: str | Unset = UNSET
    actor: str | Unset = UNSET
    revoked_at: str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        token_sha256 = self.token_sha256

        actor = self.actor

        revoked_at = self.revoked_at

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if token_sha256 is not UNSET:
            field_dict["token_sha256"] = token_sha256
        if actor is not UNSET:
            field_dict["actor"] = actor
        if revoked_at is not UNSET:
            field_dict["revoked_at"] = revoked_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        token_sha256 = d.pop("token_sha256", UNSET)

        actor = d.pop("actor", UNSET)

        revoked_at = d.pop("revoked_at", UNSET)

        post_v1_auth_revocations_response_201 = cls(
            token_sha256=token_sha256,
            actor=actor,
            revoked_at=revoked_at,
        )

        post_v1_auth_revocations_response_201.additional_properties = d
        return post_v1_auth_revocations_response_201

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
