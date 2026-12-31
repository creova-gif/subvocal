from __future__ import annotations

from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, TypeVar

from attrs import define as _attrs_define
from attrs import field as _attrs_field

from ..types import UNSET, Unset

if TYPE_CHECKING:
    from ..models.get_v1_reports_response_200_reports_item import GetV1ReportsResponse200ReportsItem


T = TypeVar("T", bound="GetV1ReportsResponse200")


@_attrs_define
class GetV1ReportsResponse200:
    """
    Attributes:
        reports (list[GetV1ReportsResponse200ReportsItem] | Unset):
    """

    reports: list[GetV1ReportsResponse200ReportsItem] | Unset = UNSET
    additional_properties: dict[str, Any] = _attrs_field(init=False, factory=dict)

    def to_dict(self) -> dict[str, Any]:
        reports: list[dict[str, Any]] | Unset = UNSET
        if not isinstance(self.reports, Unset):
            reports = []
            for reports_item_data in self.reports:
                reports_item = reports_item_data.to_dict()
                reports.append(reports_item)

        field_dict: dict[str, Any] = {}
        field_dict.update(self.additional_properties)
        field_dict.update({})
        if reports is not UNSET:
            field_dict["reports"] = reports

        return field_dict

    @classmethod
    def from_dict(cls: type[T], src_dict: Mapping[str, Any]) -> T:
        from ..models.get_v1_reports_response_200_reports_item import GetV1ReportsResponse200ReportsItem  # noqa: PLC0415

        d = dict(src_dict)
        _reports = d.pop("reports", UNSET)
        reports: list[GetV1ReportsResponse200ReportsItem] | Unset = UNSET
        if _reports is not UNSET:
            reports = []
            for reports_item_data in _reports:
                reports_item = GetV1ReportsResponse200ReportsItem.from_dict(reports_item_data)

                reports.append(reports_item)

        get_v1_reports_response_200 = cls(
            reports=reports,
        )

        get_v1_reports_response_200.additional_properties = d
        return get_v1_reports_response_200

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
