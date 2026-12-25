"""
User Dashboards — user-created dashboard views.
Layer 3 of the dashboard architecture:
  1. Plugin dashboards (YAML, read-only)
  2. Fusions (cross-plugin data composition)
  3. User dashboards (presentation layer — this module)

CRUD for dashboard configs. Widget data is fetched client-side via POST /api/query.
"""
import json
import re
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from ..db import get_pg_conn
from ..rbac import requires, requires_resource, register_route
from ..models import ErrorDetail, RBACErrorDetail
from ..models.dashboards import (
    DashboardDeleteResponse,
    DashboardDetail,
    DashboardsListResponse,
)

logger = logging.getLogger("nousviz.dashboards")

router = APIRouter(prefix="/api/dashboards", tags=["dashboards"])


def _serialize(row: dict) -> dict:
    d = dict(row)
    for k, v in d.items():
        if hasattr(v, "isoformat"):
            d[k] = v.isoformat()
    return d


def _slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _unique_slug(cur, base_slug: str) -> str:
    """Ensure slug uniqueness by appending -1, -2, etc. if needed."""
    slug = base_slug
    suffix = 0
    while True:
        cur.execute("SELECT 1 FROM user_dashboards WHERE slug = %s", (slug,))
        if not cur.fetchone():
            return slug
        suffix += 1
        slug = f"{base_slug}-{suffix}"


COLS = [
    "id", "name", "slug", "description", "widgets", "layout",
    "sources", "created_by", "created_at", "updated_at",
]


# ── List all dashboards ──────────────────────────────────────────────

# B228: previously silent-leak (no _require_*). Now requires dashboards.read.
register_route("GET", "/api/dashboards/", "dashboards.read")


@router.get(
    "/",
    operation_id="dashboards.list",
    response_model=DashboardsListResponse,
    response_model_exclude_none=True,
    summary="List user-created dashboards (no widgets blob)",
    responses={
        401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
        403: {"model": RBACErrorDetail, "description": "Caller lacks the dashboards.read permission."},
    },
)
def list_dashboards(request: Request = None, _: None = Depends(requires("dashboards.read"))):
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("""
            SELECT id, name, slug, description, sources, created_by,
                   created_at, updated_at,
                   jsonb_array_length(widgets) AS widget_count,
                   layout::jsonb -> 'ai' ->> 'app' AS made_by_ai
            FROM user_dashboards
            ORDER BY updated_at DESC
        """)
        cols = [d[0] for d in cur.description]
        dashboards = [_serialize(dict(zip(cols, row))) for row in cur.fetchall()]

    # B357: list only dashboards the user may open (the same per-dashboard
    # ACL GET /api/dashboards/{slug} applies). Before, every dashboard's
    # name, description and sources were listed to every viewer.
    user = _current_user(request)
    if user is not None:
        from ..rbac.permissions import role_has_permission
        from ..rbac.resource_acls import check_resource_access, get_default_policy
        # While dashboards are open by default, the role's dashboards.read
        # opens every one (check_resource_access's own rule): skip the
        # per-dashboard lookups, several queries each.
        open_to_role = (role_has_permission(user.get("role") or "", "dashboards.read")
                        and get_default_policy("dashboard") == "allow")
        if not open_to_role:
            dashboards = [d for d in dashboards
                          if check_resource_access(user, "dashboards.read", "dashboard", d["slug"])]
    return {"dashboards": dashboards}


def _current_user(request: Optional[Request]) -> Optional[dict]:
    """The signed-in user, or None (no session: AUTH_REQUIRED off in development)."""
    if request is None:
        return None
    from .auth import get_me
    try:
        return get_me(request)
    except HTTPException:
        return None


# ── Get a single dashboard ───────────────────────────────────────────

# B227 dual-check: registry says dashboards.read, inline says (none — currently public).
# After B229's default-deny flip, this will require viewer+ to access.
register_route("GET", "/api/dashboards/{slug}", "dashboards.read")


@router.get(
    "/{slug}",
    operation_id="dashboards.detail",
    response_model=DashboardDetail,
    response_model_exclude_none=True,
    summary="Get a user dashboard with widgets + layout",
    responses={
        401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
        403: {"model": RBACErrorDetail, "description": "Caller lacks the dashboards.read permission."},
        404: {"model": ErrorDetail, "description": "Dashboard not found."},
    },
)
def get_dashboard(
    slug: str,
    # B248: per-resource ACL check on dashboard with given slug.
    # The check internally handles role-permission fallback + default
    # policy, so we don't need a separate `Depends(requires(...))`.
    _: None = Depends(requires_resource("dashboard", "dashboards.read")),
):
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute(
            "SELECT " + ", ".join(COLS) + " FROM user_dashboards WHERE slug = %s",
            (slug,),
        )
        row = cur.fetchone()
    if not row:
        raise HTTPException(404, "Dashboard not found")
    return _serialize(dict(zip(COLS, row)))


# ── Create dashboard ─────────────────────────────────────────────────

class DashboardCreate(BaseModel):
    name: str
    description: Optional[str] = None
    widgets: list = []
    layout: Optional[dict] = None
    sources: list = []
    base_updated_at: Optional[str] = Field(
        default=None,
        description="On update: the updated_at the editor loaded. If the dashboard was saved since "
                    "(by someone else or an AI app), the update is refused with 409.",
    )


register_route("POST", "/api/dashboards/", "dashboards.write")


@router.post(
    "/",
    operation_id="dashboards.create",
    response_model=DashboardDetail,
    response_model_exclude_none=True,
    summary="Create a user dashboard",
    responses={
        401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
        403: {"model": RBACErrorDetail, "description": "Caller lacks the dashboards.write permission."},
    },
)
def create_dashboard(
    req: DashboardCreate,
    request: Request,
    _: None = Depends(requires("dashboards.write")),
):
    # B357: record the creator so the owner rule of the dashboard ACL
    # applies. request.state.user_id was never set, so created_by was
    # always NULL.
    user_id = getattr(request.state, "user_id", None)
    if user_id is None:
        user = _current_user(request)
        user_id = user.get("id") if user else None
    with get_pg_conn() as conn:
        cur = conn.cursor()
        slug = _unique_slug(cur, _slugify(req.name))
        cur.execute("""
            INSERT INTO user_dashboards (name, slug, description, widgets, layout, sources, created_by)
            VALUES (%s, %s, %s, %s::jsonb, %s::jsonb, %s::jsonb, %s)
            RETURNING """ + ", ".join(COLS),
            (req.name, slug, req.description,
             json.dumps(req.widgets), json.dumps(req.layout or {}),
             json.dumps(req.sources), user_id),
        )
        row = cur.fetchone()
    return _serialize(dict(zip(COLS, row)))


# ── Update dashboard ─────────────────────────────────────────────────

register_route("PUT", "/api/dashboards/{slug}", "dashboards.write")


@router.put(
    "/{slug}",
    operation_id="dashboards.update",
    response_model=DashboardDetail,
    response_model_exclude_none=True,
    summary="Replace a user dashboard's name/description/widgets/layout/sources",
    responses={
        401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
        403: {"model": RBACErrorDetail, "description": "Caller lacks the dashboards.write permission."},
        404: {"model": ErrorDetail, "description": "Dashboard not found."},
        409: {"model": ErrorDetail, "description": "Saved by someone else since base_updated_at."},
    },
)
def update_dashboard(
    slug: str,
    req: DashboardCreate,
    request: Request,
    # B248: per-resource ACL check (role permission honoured internally).
    _: None = Depends(requires_resource("dashboard", "dashboards.write")),
):
    with get_pg_conn() as conn:
        cur = conn.cursor()
        # The builder sends no layout. What it doesn't edit stays: the AI
        # mark ("made by <app>"), the date filter and the engine, unless the
        # request brings its own value for one of them.
        cur.execute("""
            UPDATE user_dashboards
            SET name = %s, description = %s, widgets = %s::jsonb,
                layout = COALESCE((SELECT jsonb_object_agg(k, v) FROM jsonb_each(layout::jsonb) AS kept(k, v)
                                   WHERE k IN ('ai', 'date_filter', 'db_engine')), '{}'::jsonb)
                         || %s::jsonb,
                sources = %s::jsonb, updated_at = now()
            WHERE slug = %s
              AND (%s::timestamptz IS NULL OR updated_at = %s::timestamptz)
            RETURNING """ + ", ".join(COLS),
            (req.name, req.description, json.dumps(req.widgets), json.dumps(req.layout or {}),
             json.dumps(req.sources), slug, req.base_updated_at, req.base_updated_at),
        )
        row = cur.fetchone()
        if not row and req.base_updated_at:
            cur.execute("SELECT 1 FROM user_dashboards WHERE slug = %s", (slug,))
            if cur.fetchone():
                raise HTTPException(409, "This dashboard was saved by someone else, or an AI app, since you "
                                         "opened it. Reload to see their changes, or save anyway to replace them.")
    if not row:
        raise HTTPException(404, "Dashboard not found")
    return _serialize(dict(zip(COLS, row)))


# ── Delete dashboard ─────────────────────────────────────────────────

register_route("DELETE", "/api/dashboards/{slug}", "dashboards.write")


@router.delete(
    "/{slug}",
    operation_id="dashboards.delete",
    response_model=DashboardDeleteResponse,
    summary="Delete a user dashboard",
    responses={
        401: {"model": ErrorDetail, "description": "Missing or invalid session token."},
        403: {"model": RBACErrorDetail, "description": "Caller lacks the dashboards.write permission."},
        404: {"model": ErrorDetail, "description": "Dashboard not found."},
    },
)
def delete_dashboard(
    slug: str,
    request: Request,
    # B248: per-resource ACL check (role permission honoured internally).
    _: None = Depends(requires_resource("dashboard", "dashboards.write")),
):
    with get_pg_conn() as conn:
        cur = conn.cursor()
        cur.execute("DELETE FROM user_dashboards WHERE slug = %s RETURNING slug", (slug,))
        if not cur.fetchone():
            raise HTTPException(404, "Dashboard not found")
        # Grants are keyed by slug: a later dashboard given the same slug
        # must not inherit them.
        cur.execute("DELETE FROM resource_acls WHERE resource_type = 'dashboard' AND resource_id = %s", (slug,))
    return {"deleted": True}
