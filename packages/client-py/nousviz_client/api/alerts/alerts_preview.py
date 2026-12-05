from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.alert_preview import AlertPreview
from ...models.alert_preview_response import AlertPreviewResponse
from ...models.error_detail import ErrorDetail
from ...models.rbac_error_detail import RBACErrorDetail
from ...types import Response


def _get_kwargs(
    *,
    body: AlertPreview,
) -> dict[str, Any]:
    headers: dict[str, Any] = {}

    _kwargs: dict[str, Any] = {
        "method": "post",
        "url": "/api/alerts/preview",
    }

    _kwargs["json"] = body.to_dict()

    headers["Content-Type"] = "application/json"

    _kwargs["headers"] = headers
    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> AlertPreviewResponse | ErrorDetail | RBACErrorDetail | None:
    if response.status_code == 200:
        response_200 = AlertPreviewResponse.from_dict(response.json())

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
) -> Response[AlertPreviewResponse | ErrorDetail | RBACErrorDetail]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: AlertPreview,
) -> Response[AlertPreviewResponse | ErrorDetail | RBACErrorDetail]:
    """Evaluate an unsaved alert (nothing is sent or recorded)

     Run an alert as it is in the builder and show which groups would fire, and the SQL.

    Args:
        body (AlertPreview): An unsaved alert, for POST /api/alerts/preview.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AlertPreviewResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
    body: AlertPreview,
) -> AlertPreviewResponse | ErrorDetail | RBACErrorDetail | None:
    """Evaluate an unsaved alert (nothing is sent or recorded)

     Run an alert as it is in the builder and show which groups would fire, and the SQL.

    Args:
        body (AlertPreview): An unsaved alert, for POST /api/alerts/preview.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AlertPreviewResponse | ErrorDetail | RBACErrorDetail
    """

    return sync_detailed(
        client=client,
        body=body,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
    body: AlertPreview,
) -> Response[AlertPreviewResponse | ErrorDetail | RBACErrorDetail]:
    """Evaluate an unsaved alert (nothing is sent or recorded)

     Run an alert as it is in the builder and show which groups would fire, and the SQL.

    Args:
        body (AlertPreview): An unsaved alert, for POST /api/alerts/preview.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[AlertPreviewResponse | ErrorDetail | RBACErrorDetail]
    """

    kwargs = _get_kwargs(
        body=body,
    )

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
    body: AlertPreview,
) -> AlertPreviewResponse | ErrorDetail | RBACErrorDetail | None:
    """Evaluate an unsaved alert (nothing is sent or recorded)

     Run an alert as it is in the builder and show which groups would fire, and the SQL.

    Args:
        body (AlertPreview): An unsaved alert, for POST /api/alerts/preview.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        AlertPreviewResponse | ErrorDetail | RBACErrorDetail
    """

    return (
        await asyncio_detailed(
            client=client,
            body=body,
        )
    ).parsed
