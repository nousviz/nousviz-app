import { createContext } from "react";

/**
 * B351: true while a dashboard is rendered for an anonymous share-link
 * viewer (SharedViewPage). Data widgets use it to show a sign-in message
 * instead of the raw error and the panel's SQL.
 */
export const SharedViewContext = createContext(false);
