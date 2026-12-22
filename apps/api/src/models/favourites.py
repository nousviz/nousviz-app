"""Typed responses for /api/favourites/* routes."""

from __future__ import annotations

from pydantic import BaseModel, Field


class FavouritePluginsResponse(BaseModel):
    """GET /api/favourites/plugins — the caller's starred plugin ids, oldest first."""
    plugins: list[str] = Field(description="Plugin ids the caller has starred.")


class FavouritePluginResponse(BaseModel):
    """PUT/DELETE /api/favourites/plugins/{plugin_id}."""
    plugin_id: str
    favourite: bool = Field(description="True after PUT, false after DELETE.")
