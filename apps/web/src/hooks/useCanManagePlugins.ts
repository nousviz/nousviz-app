/**
 * Whether the signed-in user may install, update, uninstall or trust
 * plugins. The API guards every one of those routes with
 * `plugins.install` (admin and superadmin by default); the UI reads the
 * same permission so it never offers an action the server will refuse.
 */
import { useCurrentUser } from "@/hooks/useCurrentUser";

export const MANAGE_PLUGINS_PERMISSION = "plugins.install";

export const MANAGE_PLUGINS_HINT = "Only an admin can install, update or remove plugins.";

export function useCanManagePlugins(): boolean {
  const { hasPermission } = useCurrentUser();
  return hasPermission(MANAGE_PLUGINS_PERMISSION);
}

/** The message to show for a failed plugin action: the server's own
 *  `detail` when it sent one (a 403 names the missing permission). */
export function pluginActionError(status: number, data: unknown, fallback: string): string {
  const detail = (data as { detail?: unknown } | null)?.detail;
  if (typeof detail === "string" && detail) return detail;
  if (status === 403) return MANAGE_PLUGINS_HINT;
  return fallback;
}
