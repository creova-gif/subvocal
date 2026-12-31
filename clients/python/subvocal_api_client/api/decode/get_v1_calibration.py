import datetime
from http import HTTPStatus
from typing import Any, cast

import httpx2

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.error import Error
from ...models.get_v1_calibration_response_200 import GetV1CalibrationResponse200
from ...models.get_v1_calibration_tag import GetV1CalibrationTag
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    wearer: str,
    tag: GetV1CalibrationTag,
    now: datetime.datetime | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["wearer"] = wearer

    json_tag = tag.value
    params["tag"] = json_tag

    json_now: str | Unset = UNSET
    if not isinstance(now, Unset):
        json_now = now.isoformat()
    params["now"] = json_now

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/v1/calibration",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Any | Error | GetV1CalibrationResponse200 | None:
    if response.status_code == 200:
        response_200 = GetV1CalibrationResponse200.from_dict(response.json())

        return response_200

    if response.status_code == 400:
        response_400 = Error.from_dict(response.json())

        return response_400

    if response.status_code == 401:
        response_401 = Error.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = cast(Any, None)
        return response_403

    if response.status_code == 404:
        response_404 = cast(Any, None)
        return response_404

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx2.Response
) -> Response[Any | Error | GetV1CalibrationResponse200]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    wearer: str,
    tag: GetV1CalibrationTag,
    now: datetime.datetime | Unset = UNSET,
) -> Response[Any | Error | GetV1CalibrationResponse200]:
    """Calibration report (license-gated)

    Args:
        wearer (str):
        tag (GetV1CalibrationTag):
        now (datetime.datetime | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | Error | GetV1CalibrationResponse200]
    """

    kwargs = _get_kwargs(
        wearer=wearer,
        tag=tag,
        now=now,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    wearer: str,
    tag: GetV1CalibrationTag,
    now: datetime.datetime | Unset = UNSET,
) -> Any | Error | GetV1CalibrationResponse200 | None:
    """Calibration report (license-gated)

    Args:
        wearer (str):
        tag (GetV1CalibrationTag):
        now (datetime.datetime | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | Error | GetV1CalibrationResponse200
    """

    return sync_detailed(
        client=client,
        wearer=wearer,
        tag=tag,
        now=now,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    wearer: str,
    tag: GetV1CalibrationTag,
    now: datetime.datetime | Unset = UNSET,
) -> Response[Any | Error | GetV1CalibrationResponse200]:
    """Calibration report (license-gated)

    Args:
        wearer (str):
        tag (GetV1CalibrationTag):
        now (datetime.datetime | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[Any | Error | GetV1CalibrationResponse200]
    """

    kwargs = _get_kwargs(
        wearer=wearer,
        tag=tag,
        now=now,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    wearer: str,
    tag: GetV1CalibrationTag,
    now: datetime.datetime | Unset = UNSET,
) -> Any | Error | GetV1CalibrationResponse200 | None:
    """Calibration report (license-gated)

    Args:
        wearer (str):
        tag (GetV1CalibrationTag):
        now (datetime.datetime | Unset):

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx2.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Any | Error | GetV1CalibrationResponse200
    """

    return (
        await asyncio_detailed(
            client=client,
            wearer=wearer,
            tag=tag,
            now=now,
        )
    ).parsed
