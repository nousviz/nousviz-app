"""AI integrations (B358): who may connect AI apps over MCP, what those apps
may see, and how they sign in.

* policy  — AI access per person (users.ai_access / ai_plugins /
            ai_connections), the optional ``ai:`` block in plugin.yaml,
            connection grants.
* tokens  — sign-in grants and tokens, and personal API keys used as bearer
            tokens.
* oauth   — NousViz as its own OAuth 2.1 server for AI apps (PKCE, CIMD, DCR).

Everything here is keyed by plugin slug and read from plugin.yaml, so a
plugin installed later needs no code: AI can't use it until a superadmin
picks it for someone (or picked "all, including new ones").
"""
