from http import HTTPStatus
from typing import Any

import httpx

from ... import errors
from ...client import AuthenticatedClient, Client
from ...models.background_ok_response import BackgroundOkResponse
from ...types import Response


def _get_kwargs() -> dict[str, Any]:

    _kwargs: dict[str, Any] = {
        "method": "get",
        "url": "/api/health/background/ok",
    }

    return _kwargs


def _parse_response(*, client: AuthenticatedClient | Client, response: httpx.Response) -> BackgroundOkResponse | None:
    if response.status_code == 200:
        response_200 = BackgroundOkResponse.from_dict(response.json())

        return response_200

    if response.status_code == 503:
        response_503 = BackgroundOkResponse.from_dict(response.json())

        return response_503

    if client.raise_on_unexpected_status:
        raise errors.UnexpectedStatus(response.status_code, response.content)
    else:
        return None


def _build_response(
    *, client: AuthenticatedClient | Client, response: httpx.Response
) -> Response[BackgroundOkResponse]:
    return Response(
        status_code=HTTPStatus(response.status_code),
        content=response.content,
        headers=response.headers,
        parsed=_parse_response(client=client, response=response),
    )


def sync_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[BackgroundOkResponse]:
    r"""Are background jobs running? (for an outside monitor)

     One flag, for an uptime monitor outside the server.

    Needs no sign-in, so it says nothing else: no process names, no
    times and no counts. `{\"ok\": true}` with 200, or `{\"ok\": false}` with
    503 when the scheduler or the jobs worker has stopped reporting.

    A server cannot report its own outage when its alert runner is one of
    the processes that stopped. A monitor pointed here catches that case
    (503) and the case where the whole server is down (no answer).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[BackgroundOkResponse]
    """

    kwargs = _get_kwargs()

    response = client.get_httpx_client().request(
        **kwargs,
    )

    return _build_response(client=client, response=response)


def sync(
    *,
    client: AuthenticatedClient | Client,
) -> BackgroundOkResponse | None:
    r"""Are background jobs running? (for an outside monitor)

     One flag, for an uptime monitor outside the server.

    Needs no sign-in, so it says nothing else: no process names, no
    times and no counts. `{\"ok\": true}` with 200, or `{\"ok\": false}` with
    503 when the scheduler or the jobs worker has stopped reporting.

    A server cannot report its own outage when its alert runner is one of
    the processes that stopped. A monitor pointed here catches that case
    (503) and the case where the whole server is down (no answer).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        BackgroundOkResponse
    """

    return sync_detailed(
        client=client,
    ).parsed


async def asyncio_detailed(
    *,
    client: AuthenticatedClient | Client,
) -> Response[BackgroundOkResponse]:
    r"""Are background jobs running? (for an outside monitor)

     One flag, for an uptime monitor outside the server.

    Needs no sign-in, so it says nothing else: no process names, no
    times and no counts. `{\"ok\": true}` with 200, or `{\"ok\": false}` with
    503 when the scheduler or the jobs worker has stopped reporting.

    A server cannot report its own outage when its alert runner is one of
    the processes that stopped. A monitor pointed here catches that case
    (503) and the case where the whole server is down (no answer).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        Response[BackgroundOkResponse]
    """

    kwargs = _get_kwargs()

    response = await client.get_async_httpx_client().request(**kwargs)

    return _build_response(client=client, response=response)


async def asyncio(
    *,
    client: AuthenticatedClient | Client,
) -> BackgroundOkResponse | None:
    r"""Are background jobs running? (for an outside monitor)

     One flag, for an uptime monitor outside the server.

    Needs no sign-in, so it says nothing else: no process names, no
    times and no counts. `{\"ok\": true}` with 200, or `{\"ok\": false}` with
    503 when the scheduler or the jobs worker has stopped reporting.

    A server cannot report its own outage when its alert runner is one of
    the processes that stopped. A monitor pointed here catches that case
    (503) and the case where the whole server is down (no answer).

    The answer is cached for 30 seconds.

    Raises:
        errors.UnexpectedStatus: If the server returns an undocumented status code and Client.raise_on_unexpected_status is True.
        httpx.TimeoutException: If the request takes longer than Client.timeout.

    Returns:
        BackgroundOkResponse
    """

    return (
        await asyncio_detailed(
            client=client,
        )
    ).parsed
