from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.catalog_summary_response import CatalogSummaryResponse
from ...models.error_detail import ErrorDetail
from ...models.rbac_error_detail import RBACErrorDetail
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/catalog",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> CatalogSummaryResponse | ErrorDetail | RBACErrorDetail | None:
    if response.status_code == 200:
        response_200 = CatalogSummaryResponse.from_dict(response.json())

        return response_200

    if response.status_code == 401:
        response_401 = ErrorDetail.from_dict(response.json())

        return response_401

    if response.status_code == 403:
        response_403 = RBACErrorDetail.from_dict(response.json())

        return response_403

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[CatalogSummaryResponse | ErrorDetail | RBACErrorDetail]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[CatalogSummaryResponse | ErrorDetail | RBACErrorDetail]:
    """Semantic score and counts for every installed plugin

     How well each installed plugin explains its data.

    One entry per installed plugin the caller can access: the semantic
    score out of 100 with its areas, and how many tables, described
    columns, metrics and golden questions the plugin has. A plugin with
    none of the description files is listed with a score of 0.

    The score is computed on this install, from the plugin version
    installed here, by the SDK this core ships (`scored_with`). Nothing
    is sent anywhere. Use `/api/catalog/plugins/{plugin_id}` for the
    descriptions, metrics and questions themselves.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CatalogSummaryResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
) -> CatalogSummaryResponse | ErrorDetail | RBACErrorDetail | None:
    """Semantic score and counts for every installed plugin

     How well each installed plugin explains its data.

    One entry per installed plugin the caller can access: the semantic
    score out of 100 with its areas, and how many tables, described
    columns, metrics and golden questions the plugin has. A plugin with
    none of the description files is listed with a score of 0.

    The score is computed on this install, from the plugin version
    installed here, by the SDK this core ships (`scored_with`). Nothing
    is sent anywhere. Use `/api/catalog/plugins/{plugin_id}` for the
    descriptions, metrics and questions themselves.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CatalogSummaryResponse | ErrorDetail | RBACErrorDetail
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[CatalogSummaryResponse | ErrorDetail | RBACErrorDetail]:
    """Semantic score and counts for every installed plugin

     How well each installed plugin explains its data.

    One entry per installed plugin the caller can access: the semantic
    score out of 100 with its areas, and how many tables, described
    columns, metrics and golden questions the plugin has. A plugin with
    none of the description files is listed with a score of 0.

    The score is computed on this install, from the plugin version
    installed here, by the SDK this core ships (`scored_with`). Nothing
    is sent anywhere. Use `/api/catalog/plugins/{plugin_id}` for the
    descriptions, metrics and questions themselves.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[CatalogSummaryResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
) -> CatalogSummaryResponse | ErrorDetail | RBACErrorDetail | None:
    """Semantic score and counts for every installed plugin

     How well each installed plugin explains its data.

    One entry per installed plugin the caller can access: the semantic
    score out of 100 with its areas, and how many tables, described
    columns, metrics and golden questions the plugin has. A plugin with
    none of the description files is listed with a score of 0.

    The score is computed on this install, from the plugin version
    installed here, by the SDK this core ships (`scored_with`). Nothing
    is sent anywhere. Use `/api/catalog/plugins/{plugin_id}` for the
    descriptions, metrics and questions themselves.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        CatalogSummaryResponse | ErrorDetail | RBACErrorDetail
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
