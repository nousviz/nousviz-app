from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.background_status_response import BackgroundStatusResponse
from ...models.error_detail import ErrorDetail
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/health/background",
    }

    return _kwargs


def _parse_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> BackgroundStatusResponse | ErrorDetail | None:
    if response.status_code == 200:
        response_200 = BackgroundStatusResponse.from_dict(response.json())

        return response_200

    if response.status_code == 401:
        response_401 = ErrorDetail.from_dict(response.json())

        return response_401

    if response.status_code == 503:
        response_503 = ErrorDetail.from_dict(response.json())

        return response_503

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[BackgroundStatusResponse | ErrorDetail]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[BackgroundStatusResponse | ErrorDetail]:
    """Status of the scheduler, the jobs worker and the alert runner

     Whether the background processes are running, and what is queued.

    Any signed-in user may read it: the app shows every user a banner
    when nothing is syncing, because anyone can be the first to notice.
    `instance` (host:pid) is included only for callers with the
    `system.logs` permission.

    `ok` is false when the scheduler or the jobs worker has not reported
    within its threshold (5 minutes and 90 seconds). The alert runner is
    listed but does not decide `ok`; `alerts_down` says when it has
    stopped (no run for 2 hours).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[BackgroundStatusResponse | ErrorDetail]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
) -> BackgroundStatusResponse | ErrorDetail | None:
    """Status of the scheduler, the jobs worker and the alert runner

     Whether the background processes are running, and what is queued.

    Any signed-in user may read it: the app shows every user a banner
    when nothing is syncing, because anyone can be the first to notice.
    `instance` (host:pid) is included only for callers with the
    `system.logs` permission.

    `ok` is false when the scheduler or the jobs worker has not reported
    within its threshold (5 minutes and 90 seconds). The alert runner is
    listed but does not decide `ok`; `alerts_down` says when it has
    stopped (no run for 2 hours).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        BackgroundStatusResponse | ErrorDetail
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[BackgroundStatusResponse | ErrorDetail]:
    """Status of the scheduler, the jobs worker and the alert runner

     Whether the background processes are running, and what is queued.

    Any signed-in user may read it: the app shows every user a banner
    when nothing is syncing, because anyone can be the first to notice.
    `instance` (host:pid) is included only for callers with the
    `system.logs` permission.

    `ok` is false when the scheduler or the jobs worker has not reported
    within its threshold (5 minutes and 90 seconds). The alert runner is
    listed but does not decide `ok`; `alerts_down` says when it has
    stopped (no run for 2 hours).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[BackgroundStatusResponse | ErrorDetail]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
) -> BackgroundStatusResponse | ErrorDetail | None:
    """Status of the scheduler, the jobs worker and the alert runner

     Whether the background processes are running, and what is queued.

    Any signed-in user may read it: the app shows every user a banner
    when nothing is syncing, because anyone can be the first to notice.
    `instance` (host:pid) is included only for callers with the
    `system.logs` permission.

    `ok` is false when the scheduler or the jobs worker has not reported
    within its threshold (5 minutes and 90 seconds). The alert runner is
    listed but does not decide `ok`; `alerts_down` says when it has
    stopped (no run for 2 hours).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        BackgroundStatusResponse | ErrorDetail
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
