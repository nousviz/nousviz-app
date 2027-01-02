"""
/api/favourites — a user's starred plugins

Personal display preference: starred plugins are listed in the sidebar's
Favourites section and marked with a star. Nothing here grants access, so
every authenticated user may manage their own list (users.read_self, the
permission /api/auth/me uses). Rows belong to the effective user, so while
impersonating, the target's favourites are read and written.

Storage: Postgres `user_favorite_plugins` table (migration 084).
"""

import logging
import re

from fastapi import APIRouter, Depends, HTTPException, Request

from ..db import get_pg_conn
from ..models import ErrorDetail, RBACErrorDetail
from ..models.favourites import FavouritePluginResponse, FavouritePluginsResponse
from ..rbac import register_route, requires
from .auth import get_me

logger = logging.getLogger("nousviz.api.favourites")

router = APIRouter(prefix="/api/favourites", tags=["favourites"])

register_route("GET", "/api/favourites/plugins", "users.read_self")
register_route("PUT", "/api/favourites/plugins/{plugin_id}", "users.read_self")
register_route("DELETE", "/api/favourites/plugins/{plugin_id}", "users.read_self")

# Plugin ids are slugs. Reject anything else so the table only holds ids.
_PLUGIN_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


def _user_id(request: Request) -> str:
    user_id = get_me(request).get("id")
    if not user_id:
        raise HTTPException(401, "Not authenticated")
    return str(user_id)


def _valid_plugin_id(plugin_id: str) -> str:
    if not _PLUGIN_ID_RE.match(plugin_id):
        raise HTTPException(400, "Invalid plugin id")
    return plugin_id


_ERRORS = {
    401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
    403: {"model": RBACErrorDetail, "description": "Caller lacks the users.read_self permission."},
}


@router.get(
    "/plugins",
    operation_id="favourites.plugins.list",
    response_model=FavouritePluginsResponse,
    summary="List the caller's favourite plugins",
    responses=_ERRORS,
)
async def list_favourite_plugins(
    request: Request,
    _: None = Depends(requires("users.read_self")),
):
    user_id = _user_id(request)
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT plugin_id FROM user_favorite_plugins "
            "WHERE user_id = %s ORDER BY created_at, plugin_id",
            (user_id,),
        )
        return {"plugins": [r[0] for r in cur.fetchall()]}


@router.put(
    "/plugins/{plugin_id}",
    operation_id="favourites.plugins.add",
    response_model=FavouritePluginResponse,
    summary="Mark a plugin as a favourite (idempotent)",
    responses=_ERRORS,
)
async def add_favourite_plugin(
    plugin_id: str,
    request: Request,
    _: None = Depends(requires("users.read_self")),
):
    user_id = _user_id(request)
    _valid_plugin_id(plugin_id)
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO user_favorite_plugins (user_id, plugin_id) VALUES (%s, %s) "
            "ON CONFLICT DO NOTHING",
            (user_id, plugin_id),
        )
    return {"plugin_id": plugin_id, "favourite": True}


@router.delete(
    "/plugins/{plugin_id}",
    operation_id="favourites.plugins.remove",
    response_model=FavouritePluginResponse,
    summary="Remove a plugin from favourites (idempotent)",
    responses=_ERRORS,
)
async def remove_favourite_plugin(
    plugin_id: str,
    request: Request,
    _: None = Depends(requires("users.read_self")),
):
    user_id = _user_id(request)
    _valid_plugin_id(plugin_id)
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM user_favorite_plugins WHERE user_id = %s AND plugin_id = %s",
            (user_id, plugin_id),
        )
    return {"plugin_id": plugin_id, "favourite": False}
