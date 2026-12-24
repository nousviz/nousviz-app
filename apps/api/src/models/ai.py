"""Response models for AI access (B358)."""
from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class AiPluginRef(BaseModel):
    id: str
    name: str


class AiConnectionRef(BaseModel):
    id: str
    name: str
    engine: str


class AiReachability(BaseModel):
    https: bool
    host_kind: str                 # localhost | private | public
    cloud_apps: bool               # claude.ai / ChatGPT can reach it (public https)
    oauth: bool                    # sign-in works (https, or this machine)


class AiConnectResponse(BaseModel):
    mcp_url: str
    base_url: str
    reachability: AiReachability
    mcp_enabled: bool
    ai_access: bool
    can_manage: bool
    plugins: list[AiPluginRef]
    connections: list[AiConnectionRef]
    api_keys: int                  # the caller's own API keys (Settings → Security)
    server_version: str


class AiApp(BaseModel):
    id: str
    name: str
    client_kind: str               # cimd | dcr
    verified_host: Optional[str] = None
    scopes: list[str]
    created_at: str
    last_used_at: Optional[str] = None


class AiAppsResponse(BaseModel):
    apps: list[AiApp]


class AiRevokeResponse(BaseModel):
    revoked: bool


class AiConsentResponse(BaseModel):
    client: dict
    redirect_host: str
    scopes: list[str]
    user: dict
    ai_access: bool
    plugins: list[AiPluginRef]
    connections: list[AiConnectionRef]
    # B362: the app asked for the dashboards scope and the person's role may
    # write dashboards, so it will be able to create them.
    dashboards: bool = False


class AiConsentRequest(BaseModel):
    params: dict
    decision: str                  # allow | deny


class AiConsentResult(BaseModel):
    redirect_to: str


class AiPick(BaseModel):
    """Which plugins / connections a person's AI may use."""
    all: bool                      # all of them, including ones added later
    ids: list[str] = []


class AiChoice(BaseModel):
    id: str
    name: str
    engine: Optional[str] = None   # connections only
    picked: bool
    note: Optional[str] = None     # why AI can't use it, when it can't


class AiUserSettings(BaseModel):
    user_id: str
    name: Optional[str] = None
    email: str
    role: str
    is_active: bool
    ai_access: bool                # turned on for this person
    by_role: bool                  # their role always has AI access
    plugins: AiPick
    connections: AiPick
    plugin_choices: list[AiChoice]
    connection_choices: list[AiChoice]
    apps: list[AiApp]
    api_keys: int


class AiUserSettingsRequest(BaseModel):
    ai_access: bool
    plugins: AiPick
    connections: AiPick


class ConnectionGrant(BaseModel):
    principal_type: str            # user | role
    principal: str
    label: Optional[str] = None


class ConnectionGrantsResponse(BaseModel):
    connection_id: str
    engine: str
    grants: list[ConnectionGrant]


class ConnectionGrantsRequest(BaseModel):
    grants: list[ConnectionGrant]


class AiChartResponse(BaseModel):
    """A chart an AI app showed this person (nousviz_show_chart): what to
    draw. The SQL runs again, as the viewer, when the page opens."""
    id: str
    title: str
    type: str
    sql: str
    connection_id: Optional[str] = None
    db_engine: Optional[str] = None
    x: Optional[str] = None
    y: Optional[list[str]] = None
    format: Optional[str] = None
    client_name: Optional[str] = None
    created_at: Optional[str] = None
