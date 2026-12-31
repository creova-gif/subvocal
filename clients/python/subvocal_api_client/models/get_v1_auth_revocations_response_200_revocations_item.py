from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

T = TypeVar("T", bound="GetV1AuthRevocationsResponse200RevocationsItem")


@_attrs_define
class GetV1AuthRevocationsResponse200RevocationsItem:
    """
    Attributes:
        token_sha256 (str | Unset):
        actor (str | Unset):
        revoked_at (str | Unset):
        revoked_by (str | Unset):
        reason (None | str | Unset):
    """

    token_sha256: str | Unset = UNSET
    actor: str | Unset = UNSET
    revoked_at: str | Unset = UNSET
    revoked_by: str | Unset = UNSET
    reason: None | str | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        token_sha256 = self.token_sha256

        actor = self.actor

        revoked_at = self.revoked_at

        revoked_by = self.revoked_by

        reason: None | str | Unset
        if isinstance(self.reason, Unset):
            reason = UNSET
        else:
            reason = self.reason

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if token_sha256 is not UNSET:
            field_dict["token_sha256"] = token_sha256
        if actor is not UNSET:
            field_dict["actor"] = actor
        if revoked_at is not UNSET:
            field_dict["revoked_at"] = revoked_at
        if revoked_by is not UNSET:
            field_dict["revoked_by"] = revoked_by
        if reason is not UNSET:
            field_dict["reason"] = reason

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        token_sha256 = d.pop("token_sha256", UNSET)

        actor = d.pop("actor", UNSET)

        revoked_at = d.pop("revoked_at", UNSET)

        revoked_by = d.pop("revoked_by", UNSET)

        def _parse_reason(data: object) -> None | str | Unset:
            if data is None:
                return data
            if isinstance(data, Unset):
                return data
            return cast(None | str | Unset, data)

        reason = _parse_reason(d.pop("reason", UNSET))

        get_v1_auth_revocations_response_200_revocations_item = cls(
            token_sha256=token_sha256,
            actor=actor,
            revoked_at=revoked_at,
            revoked_by=revoked_by,
            reason=reason,
        )

        get_v1_auth_revocations_response_200_revocations_item.additional_properties = d
        return get_v1_auth_revocations_response_200_revocations_item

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
