import { createContext } from "react";

/**
 * B351: true on pages that anyone can open without signing in: a share
 * link (SharedViewPage) and the legacy /embed/ pages (EmbedLayout). Data
 * widgets use it to show a sign-in message instead of the raw error and
 * the panel's SQL.
 */
export const PublicViewContext = createContext(false);
