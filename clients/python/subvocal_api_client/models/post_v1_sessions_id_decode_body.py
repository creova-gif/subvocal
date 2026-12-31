from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..models.post_v1_sessions_id_decode_body_result_tag import PostV1SessionsIdDecodeBodyResultTag
from ..types import UNSET, Unset

T = TypeVar("T", bound="PostV1SessionsIdDecodeBody")


@_attrs_define
class PostV1SessionsIdDecodeBody:
    """
    Attributes:
        decoder_profile (str):
        model_version (str):
        result_tag (PostV1SessionsIdDecodeBodyResultTag):
        started_at (datetime.datetime):
        finished_at (datetime.datetime | Unset):
    """

    decoder_profile: str
    model_version: str
    result_tag: PostV1SessionsIdDecodeBodyResultTag
    started_at: datetime.datetime
    finished_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        decoder_profile = self.decoder_profile

        model_version = self.model_version

        result_tag = self.result_tag.value

        started_at = self.started_at.isoformat()

        finished_at: str | Unset = UNSET
        if not isinstance(self.finished_at, Unset):
            finished_at = self.finished_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "decoder_profile": decoder_profile,
                "model_version": model_version,
                "result_tag": result_tag,
                "started_at": started_at,
            }
        )
        if finished_at is not UNSET:
            field_dict["finished_at"] = finished_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        decoder_profile = d.pop("decoder_profile")

        model_version = d.pop("model_version")

        result_tag = PostV1SessionsIdDecodeBodyResultTag(d.pop("result_tag"))

        started_at = datetime.datetime.fromisoformat(d.pop("started_at"))

        _finished_at = d.pop("finished_at", UNSET)
        finished_at: datetime.datetime | Unset
        if isinstance(_finished_at, Unset):
            finished_at = UNSET
        else:
            finished_at = datetime.datetime.fromisoformat(_finished_at)

        post_v1_sessions_id_decode_body = cls(
            decoder_profile=decoder_profile,
            model_version=model_version,
            result_tag=result_tag,
            started_at=started_at,
            finished_at=finished_at,
        )

        post_v1_sessions_id_decode_body.additional_properties = d
        return post_v1_sessions_id_decode_body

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
