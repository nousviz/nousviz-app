from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alert_source_tables_response import AlertSourceTablesResponse
from ...models.error_detail import ErrorDetail
from ...models.rbac_error_detail import RBACErrorDetail
from ...types import UNSET, Response


def _get_kwargs(
    *,
    source_id: str,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["source_id"] = source_id

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/alerts/sources/tables",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail | None:
    if response.status_code == 200:
        response_200 = AlertSourceTablesResponse.from_dict(response.json())

        return response_200

    if response.status_code == 401:
        response_401 = ErrorDetail.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = RBACErrorDetail.from_dict(response.json())

        return response_403

    if response.status_code == 422:
        response_422 = ErrorDetail.from_dict(response.json())

        return response_422

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
) -> Response[AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail]:
    """Tables on a registered connection

     List the tables an alert can read on a registered connection.

    Args:
        source_id (str): A conn:<uuid> source id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs(
        source_id=source_id,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
) -> AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail | None:
    """Tables on a registered connection

     List the tables an alert can read on a registered connection.

    Args:
        source_id (str): A conn:<uuid> source id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail
    """

    return sync_detailed(
        client=client,
        source_id=source_id,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
) -> Response[AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail]:
    """Tables on a registered connection

     List the tables an alert can read on a registered connection.

    Args:
        source_id (str): A conn:<uuid> source id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs(
        source_id=source_id,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
) -> AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail | None:
    """Tables on a registered connection

     List the tables an alert can read on a registered connection.

    Args:
        source_id (str): A conn:<uuid> source id.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AlertSourceTablesResponse | ErrorDetail | RBACErrorDetail
    """

    return (
        await asyncio_detailed(
            client=client,
            source_id=source_id,
        )
    ).parsed
