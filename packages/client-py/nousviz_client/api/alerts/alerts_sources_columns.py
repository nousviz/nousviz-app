from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alert_source_columns_response import AlertSourceColumnsResponse
from ...models.error_detail import ErrorDetail
from ...models.rbac_error_detail import RBACErrorDetail
from ...types import UNSET, Response, Unset


def _get_kwargs(
    *,
    source_id: str,
    table: None | str | Unset = UNSET,
) -> dict[str, Any]:

    params: dict[str, Any] = {}

    params["source_id"] = source_id

    json_table: None | str | Unset
    if isinstance(table, Unset):
        json_table = UNSET
    else:
        json_table = table
    params["table"] = json_table

    params = {k: v for k, v in params.items() if v is not UNSET and v is not None}

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/alerts/sources/columns",
        "params": params,
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail | None:
    if response.status_code == 200:
        response_200 = AlertSourceColumnsResponse.from_dict(response.json())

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
) -> Response[AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail]:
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
    table: None | str | Unset = UNSET,
) -> Response[AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail]:
    """Real columns of an alert source table, with their kinds

     List a source table's columns (name, engine type, kind) so the user can map them.

    Args:
        source_id (str): A source id from /api/alerts/sources.
        table (None | str | Unset): For conn: sources — a table on that connection.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs(
        source_id=source_id,
        table=table,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
    table: None | str | Unset = UNSET,
) -> AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail | None:
    """Real columns of an alert source table, with their kinds

     List a source table's columns (name, engine type, kind) so the user can map them.

    Args:
        source_id (str): A source id from /api/alerts/sources.
        table (None | str | Unset): For conn: sources — a table on that connection.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail
    """

    return sync_detailed(
        client=client,
        source_id=source_id,
        table=table,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
    table: None | str | Unset = UNSET,
) -> Response[AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail]:
    """Real columns of an alert source table, with their kinds

     List a source table's columns (name, engine type, kind) so the user can map them.

    Args:
        source_id (str): A source id from /api/alerts/sources.
        table (None | str | Unset): For conn: sources — a table on that connection.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs(
        source_id=source_id,
        table=table,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    source_id: str,
    table: None | str | Unset = UNSET,
) -> AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail | None:
    """Real columns of an alert source table, with their kinds

     List a source table's columns (name, engine type, kind) so the user can map them.

    Args:
        source_id (str): A source id from /api/alerts/sources.
        table (None | str | Unset): For conn: sources — a table on that connection.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AlertSourceColumnsResponse | ErrorDetail | RBACErrorDetail
    """

    return (
        await asyncio_detailed(
            client=client,
            source_id=source_id,
            table=table,
        )
    ).parsed
