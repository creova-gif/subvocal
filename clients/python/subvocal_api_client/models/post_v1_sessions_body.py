from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PostV1SessionsBody")


@_attrs_define
class PostV1SessionsBody:
    """
    Attributes:
        tenant_id (str):
        device_id (str):
        wearer_id (str):
        lexicon_id (str):
        opened_at (datetime.datetime):
    """

    tenant_id: str
    device_id: str
    wearer_id: str
    lexicon_id: str
    opened_at: datetime.datetime
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        tenant_id = self.tenant_id

        device_id = self.device_id

        wearer_id = self.wearer_id

        lexicon_id = self.lexicon_id

        opened_at = self.opened_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "tenant_id": tenant_id,
                "device_id": device_id,
                "wearer_id": wearer_id,
                "lexicon_id": lexicon_id,
                "opened_at": opened_at,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        tenant_id = d.pop("tenant_id")

        device_id = d.pop("device_id")

        wearer_id = d.pop("wearer_id")

        lexicon_id = d.pop("lexicon_id")

        opened_at = datetime.datetime.fromisoformat(d.pop("opened_at"))

        post_v1_sessions_body = cls(
            tenant_id=tenant_id,
            device_id=device_id,
            wearer_id=wearer_id,
            lexicon_id=lexicon_id,
            opened_at=opened_at,
        )

        post_v1_sessions_body.additional_properties = d
        return post_v1_sessions_body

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
