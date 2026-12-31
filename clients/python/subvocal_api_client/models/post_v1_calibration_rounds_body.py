from __future__ import annotations

import datetime
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar, cast

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.post_v1_calibration_rounds_body_hypotheses_item import PostV1CalibrationRoundsBodyHypothesesItem


T = TypeVar("T", bound="PostV1CalibrationRoundsBody")


@_attrs_define
class PostV1CalibrationRoundsBody:
    """
    Attributes:
        session_id (str):
        ordinal (int):
        hypotheses (list[PostV1CalibrationRoundsBodyHypothesesItem]):
        expected (list[None | str]):
        license_ (str | Unset):
        recorded_at (datetime.datetime | Unset):
    """

    session_id: str
    ordinal: int
    hypotheses: list[PostV1CalibrationRoundsBodyHypothesesItem]
    expected: list[None | str]
    license_: str | Unset = UNSET
    recorded_at: datetime.datetime | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        session_id = self.session_id

        ordinal = self.ordinal

        hypotheses = []
        for hypotheses_item_data in self.hypotheses:
            hypotheses_item = hypotheses_item_data.to_dict()
            hypotheses.append(hypotheses_item)

        expected = []
        for expected_item_data in self.expected:
            expected_item: None | str
            expected_item = expected_item_data
            expected.append(expected_item)

        license_ = self.license_

        recorded_at: str | Unset = UNSET
        if not isinstance(self.recorded_at, Unset):
            recorded_at = self.recorded_at.isoformat()

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update(
            {
                "session_id": session_id,
                "ordinal": ordinal,
                "hypotheses": hypotheses,
                "expected": expected,
            }
        )
        if license_ is not UNSET:
            field_dict["license"] = license_
        if recorded_at is not UNSET:
            field_dict["recorded_at"] = recorded_at

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.post_v1_calibration_rounds_body_hypotheses_item import PostV1CalibrationRoundsBodyHypothesesItem  # noqa: PLC0415

        d = dict(src_dict)
        session_id = d.pop("session_id")

        ordinal = d.pop("ordinal")

        hypotheses = []
        _hypotheses = d.pop("hypotheses")
        for hypotheses_item_data in _hypotheses:
            hypotheses_item = PostV1CalibrationRoundsBodyHypothesesItem.from_dict(hypotheses_item_data)

            hypotheses.append(hypotheses_item)

        expected = []
        _expected = d.pop("expected")
        for expected_item_data in _expected:

            def _parse_expected_item(data: object) -> None | str:
                if data is None:
                    return data
                return cast(None | str, data)

            expected_item = _parse_expected_item(expected_item_data)

            expected.append(expected_item)

        license_ = d.pop("license", UNSET)

        _recorded_at = d.pop("recorded_at", UNSET)
        recorded_at: datetime.datetime | Unset
        if isinstance(_recorded_at, Unset):
            recorded_at = UNSET
        else:
            recorded_at = datetime.datetime.fromisoformat(_recorded_at)

        post_v1_calibration_rounds_body = cls(
            session_id=session_id,
            ordinal=ordinal,
            hypotheses=hypotheses,
            expected=expected,
            license_=license_,
            recorded_at=recorded_at,
        )

        post_v1_calibration_rounds_body.additional_properties = d
        return post_v1_calibration_rounds_body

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
