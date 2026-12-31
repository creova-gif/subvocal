from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

T = TypeVar("T", bound="PostV1CalibrationRoundsBodyHypothesesItem")


@_attrs_define
class PostV1CalibrationRoundsBodyHypothesesItem:
    """
    Attributes:
        window_start_ms (int):
        window_end_ms (int):
        transcript (str):
        confidence (float):
    """

    window_start_ms: int
    window_end_ms: int
    transcript: str
    confidence: float
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        window_start_ms = self.window_start_ms

        window_end_ms = self.window_end_ms

        transcript = self.transcript

        confidence = self.confidence

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "window_start_ms": window_start_ms,
                "window_end_ms": window_end_ms,
                "transcript": transcript,
                "confidence": confidence,
            }
        )

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        d = dict(src_dict)
        window_start_ms = d.pop("window_start_ms")

        window_end_ms = d.pop("window_end_ms")

        transcript = d.pop("transcript")

        confidence = d.pop("confidence")

        post_v1_calibration_rounds_body_hypotheses_item = cls(
            window_start_ms=window_start_ms,
            window_end_ms=window_end_ms,
            transcript=transcript,
            confidence=confidence,
        )

        post_v1_calibration_rounds_body_hypotheses_item.additional_properties = d
        return post_v1_calibration_rounds_body_hypotheses_item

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
